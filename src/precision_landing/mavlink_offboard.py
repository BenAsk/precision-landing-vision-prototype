"""Offboard MAVLink control for the precision-landing prototype.

This module turns the prototype's camera-frame landing commands into PX4
**offboard** velocity setpoints over MAVLink, so a recorded run (or, later, a
live perception stream) can actually move the simulated x500 in PX4 SITL.

Two layers, deliberately separated so the math is testable without a vehicle:

* ``body_velocity_from_command`` - a pure function: camera-frame command in
  centimeters -> clamped body-frame velocity in m/s. No MAVLink, no I/O.
* ``OffboardBridge`` - the live layer. It imports ``pymavlink`` lazily, streams
  setpoints on a background thread (PX4 requires >2 Hz), and exposes
  arm / offboard / takeoff / land helpers.

SAFETY / SCOPE: this is a **simulation** tool. The camera-frame -> body-frame
axis mapping here is an assumed, configurable convention (downward-facing
camera, image-right -> body-right), NOT a validated camera-to-body extrinsic
calibration. Velocities are aggressively clamped. Do not point this at real
hardware without a proper extrinsic, estimator integration, and failsafes.
"""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass


# PX4 custom main mode index for OFFBOARD (used with MAV_CMD_DO_SET_MODE).
PX4_CUSTOM_MAIN_MODE_OFFBOARD = 6


@dataclass
class OffboardConfig:
    """Gains, limits, and the camera->body axis convention.

    Gains are m/s of commanded velocity per centimeter of error/command, so a
    50 cm lateral error with the default gain produces 0.5 m/s.
    """

    gain_lateral: float = 0.01      # (m/s) per cm of lateral error
    gain_vertical: float = 0.02     # (m/s) per cm of vertical command
    max_lateral_speed: float = 1.0  # m/s, clamp on |vx| and |vy|
    max_descent_speed: float = 0.4  # m/s, clamp on downward vz (+down)
    max_climb_speed: float = 0.6    # m/s, clamp on upward vz (-up)

    # Axis mapping for a downward-facing camera, body frame is +x fwd, +y right,
    # +z down (MAV_FRAME_BODY_NED). Signs are configurable because the true
    # mapping depends on the physical camera mount (see module docstring).
    right_sign: float = 1.0         # camera +x (target to the right) -> body +y
    forward_sign: float = -1.0      # camera +y (image-down)         -> body -x

    takeoff_altitude_m: float = 3.0
    setpoint_rate_hz: float = 20.0  # streaming rate (PX4 needs > 2 Hz)


def _clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def body_velocity_from_command(
    command_x_cm: float,
    command_y_cm: float,
    command_z_cm: float,
    cfg: OffboardConfig,
) -> tuple[float, float, float]:
    """Map a camera-frame command (cm) to a clamped body-NED velocity (m/s).

    Returns ``(vx, vy, vz)`` where vx is forward, vy is right, vz is **down**
    (PX4 BODY_NED convention). ``command_z_cm`` is negative to descend, which
    yields a positive (downward) vz.
    """

    vy = _clamp(
        cfg.right_sign * cfg.gain_lateral * command_x_cm,
        -cfg.max_lateral_speed,
        cfg.max_lateral_speed,
    )
    vx = _clamp(
        cfg.forward_sign * cfg.gain_lateral * command_y_cm,
        -cfg.max_lateral_speed,
        cfg.max_lateral_speed,
    )
    # command_z_cm < 0 means "descend". Body +z is down, so a descent command
    # must produce a positive vz. Clamp between max climb (up, negative) and
    # max descent (down, positive).
    vz = _clamp(
        -cfg.gain_vertical * command_z_cm,
        -cfg.max_climb_speed,
        cfg.max_descent_speed,
    )
    return (vx, vy, vz)


class OffboardBridge:
    """Live PX4 offboard control over MAVLink (requires ``pymavlink``).

    Typical use::

        bridge = OffboardBridge("udp:127.0.0.1:14540")
        bridge.connect()
        bridge.start()             # begins streaming zero setpoints
        bridge.engage_offboard()   # offboard mode + arm
        bridge.takeoff()
        bridge.set_body_velocity(vx, vy, vz)
        ...
        bridge.land()
        bridge.close()
    """

    def __init__(self, connection_string: str, cfg: OffboardConfig | None = None, log=print):
        try:
            from pymavlink import mavutil
        except ImportError as exc:  # pragma: no cover - exercised only without dep
            raise ImportError(
                "pymavlink is required for offboard control. Install it with "
                "`pip install pymavlink` (also added to requirements.txt)."
            ) from exc

        self._mavutil = mavutil
        self._mav = mavutil.mavlink
        self.cfg = cfg or OffboardConfig()
        self.log = log
        self.connection_string = connection_string

        self.master = mavutil.mavlink_connection(
            connection_string, source_system=1, source_component=90
        )
        self.target_system = 1
        self.target_component = 1

        self._setpoint = (0.0, 0.0, 0.0)  # vx, vy, vz (body NED)
        self._sp_lock = threading.Lock()
        self._current_z: float | None = None  # NED down, from LOCAL_POSITION_NED
        self._z_lock = threading.Lock()

        self._running = False
        self._thread: threading.Thread | None = None
        self._boot = time.monotonic()

        # Precompute the velocity-only type mask once.
        m = self._mav
        self._vel_type_mask = (
            m.POSITION_TARGET_TYPEMASK_X_IGNORE
            | m.POSITION_TARGET_TYPEMASK_Y_IGNORE
            | m.POSITION_TARGET_TYPEMASK_Z_IGNORE
            | m.POSITION_TARGET_TYPEMASK_AX_IGNORE
            | m.POSITION_TARGET_TYPEMASK_AY_IGNORE
            | m.POSITION_TARGET_TYPEMASK_AZ_IGNORE
            | m.POSITION_TARGET_TYPEMASK_YAW_IGNORE
            | m.POSITION_TARGET_TYPEMASK_YAW_RATE_IGNORE
        )

    # -- connection ---------------------------------------------------------
    def connect(self, timeout: float = 30.0) -> None:
        self.log(f"Waiting for MAVLink heartbeat on {self.connection_string} ...")
        hb = self.master.wait_heartbeat(timeout=timeout)
        if hb is None:
            raise TimeoutError(
                f"No heartbeat within {timeout:.0f}s. Is PX4 SITL running and "
                f"reachable on {self.connection_string}?"
            )
        self.target_system = self.master.target_system
        self.target_component = self.master.target_component
        self.log(
            f"Connected: system {self.target_system}, component {self.target_component}"
        )

    def _now_ms(self) -> int:
        return int((time.monotonic() - self._boot) * 1000) & 0xFFFFFFFF

    # -- setpoint streaming -------------------------------------------------
    def set_body_velocity(self, vx: float, vy: float, vz: float) -> None:
        with self._sp_lock:
            self._setpoint = (float(vx), float(vy), float(vz))

    def _send_velocity(self, vx: float, vy: float, vz: float) -> None:
        self.master.mav.set_position_target_local_ned_send(
            self._now_ms(),
            self.target_system,
            self.target_component,
            self._mav.MAV_FRAME_BODY_NED,
            self._vel_type_mask,
            0.0, 0.0, 0.0,   # position (ignored)
            vx, vy, vz,      # velocity
            0.0, 0.0, 0.0,   # acceleration (ignored)
            0.0, 0.0,        # yaw, yaw_rate (ignored)
        )

    def _worker(self) -> None:
        period = 1.0 / max(self.cfg.setpoint_rate_hz, 1.0)
        last_hb = 0.0
        while self._running:
            start = time.monotonic()
            if start - last_hb > 1.0:
                self.master.mav.heartbeat_send(
                    self._mav.MAV_TYPE_GCS, self._mav.MAV_AUTOPILOT_INVALID, 0, 0, 0
                )
                last_hb = start
            with self._sp_lock:
                vx, vy, vz = self._setpoint
            try:
                self._send_velocity(vx, vy, vz)
            except Exception as exc:  # keep the stream alive on transient errors
                self.log(f"[warn] setpoint send failed: {exc}")
            # Drain inbound messages for altitude feedback.
            while True:
                msg = self.master.recv_match(blocking=False)
                if msg is None:
                    break
                if msg.get_type() == "LOCAL_POSITION_NED":
                    with self._z_lock:
                        self._current_z = msg.z
            time.sleep(max(0.0, period - (time.monotonic() - start)))

    def start(self) -> None:
        if self._running:
            return
        self._running = True
        self._thread = threading.Thread(target=self._worker, name="offboard-stream", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._running = False
        if self._thread is not None:
            self._thread.join(timeout=2.0)
            self._thread = None

    # -- altitude feedback --------------------------------------------------
    def altitude_m(self) -> float | None:
        """Height above the EKF origin in meters (None until first message)."""
        with self._z_lock:
            return None if self._current_z is None else -self._current_z

    # -- commands -----------------------------------------------------------
    def engage_offboard(self) -> None:
        """Switch to OFFBOARD and arm. Streaming must already be running so PX4
        sees a setpoint stream before the mode switch (it rejects OFFBOARD
        otherwise)."""
        self.master.mav.command_long_send(
            self.target_system, self.target_component,
            self._mav.MAV_CMD_DO_SET_MODE, 0,
            self._mav.MAV_MODE_FLAG_CUSTOM_MODE_ENABLED,
            PX4_CUSTOM_MAIN_MODE_OFFBOARD, 0, 0, 0, 0, 0,
        )
        time.sleep(0.5)
        self.arm()

    def arm(self) -> None:
        self.master.mav.command_long_send(
            self.target_system, self.target_component,
            self._mav.MAV_CMD_COMPONENT_ARM_DISARM, 0,
            1, 0, 0, 0, 0, 0, 0,
        )

    def disarm(self) -> None:
        self.master.mav.command_long_send(
            self.target_system, self.target_component,
            self._mav.MAV_CMD_COMPONENT_ARM_DISARM, 0,
            0, 0, 0, 0, 0, 0, 0,
        )

    def takeoff(self, altitude_m: float | None = None, timeout: float = 30.0) -> None:
        """Climb to ``altitude_m`` using velocity setpoints, then hold."""
        target = self.cfg.takeoff_altitude_m if altitude_m is None else altitude_m
        self.log(f"Climbing to {target:.1f} m ...")
        deadline = time.monotonic() + timeout
        self.set_body_velocity(0.0, 0.0, -self.cfg.max_climb_speed)
        while time.monotonic() < deadline:
            alt = self.altitude_m()
            if alt is not None and alt >= target - 0.2:
                break
            time.sleep(0.1)
        self.set_body_velocity(0.0, 0.0, 0.0)
        self.log(f"Reached ~{self.altitude_m()} m, holding.")

    def land(self) -> None:
        """Command an autonomous land and stop streaming offboard setpoints."""
        self.log("Commanding LAND.")
        self.set_body_velocity(0.0, 0.0, 0.0)
        self.master.mav.command_long_send(
            self.target_system, self.target_component,
            self._mav.MAV_CMD_NAV_LAND, 0,
            0, 0, 0, 0, 0, 0, 0,
        )

    def close(self) -> None:
        self.stop()
        try:
            self.master.close()
        except Exception:
            pass
