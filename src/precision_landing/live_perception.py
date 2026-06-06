"""Live perception source for the precision-landing bridge.

Wraps the existing webcam -> ArUco -> pose -> landing-state pipeline (the same
one in ``08_landing_offset_demo.py``) into a small iterator that yields a
``LandingFrame`` per camera frame. The offboard bridge consumes these frames in
real time instead of replaying a recorded CSV, closing the perception ->
autopilot loop.

OpenCV is imported lazily (inside methods), so this module can be imported on a
machine without ``cv2`` installed; only ``LandingPerception`` needs a camera.

Because the webcam is a native-Windows USB device, **live mode runs on native
Windows**, where the camera is reachable and (with WSL2 mirrored networking)
PX4 SITL is reachable at ``udp:127.0.0.1:14540``.
"""

from __future__ import annotations

import time
from dataclasses import dataclass

from precision_landing.aruco import (
    DEFAULT_DICTIONARY_NAME,
    DEFAULT_MARKER_ID,
    DEFAULT_MARKER_LENGTH_M,
    create_detector,
    detect_markers,
    draw_detections,
    first_matching_marker,
)
from precision_landing.calibration import load_calibration
from precision_landing.camera import FpsCounter, open_camera
from precision_landing.landing_logic import LandingController, LandingState
from precision_landing.pose import OffsetSmoother, estimate_marker_pose
from precision_landing.visualization import draw_axis, put_lines


@dataclass
class PerceptionConfig:
    camera_index: int = 0
    dictionary: str = DEFAULT_DICTIONARY_NAME
    marker_id: int = DEFAULT_MARKER_ID
    marker_length_m: float = DEFAULT_MARKER_LENGTH_M
    width: int = 1280
    height: int = 720
    smoothing_alpha: float | None = 0.35  # None disables smoothing


@dataclass
class LandingFrame:
    """One frame's worth of perception + landing decision."""

    state: str
    command_x_cm: float
    command_y_cm: float
    command_z_cm: float
    x_cm: float | None
    y_cm: float | None
    z_cm: float | None
    yaw_deg: float | None
    marker_detected: bool
    stable_frames: int
    fps: float
    elapsed_s: float
    notes: str
    frame: object | None = None  # cv2 image (for overlay/imshow)

    @property
    def should_land(self) -> bool:
        return self.state == LandingState.LANDING_READY.value

    @property
    def has_pose(self) -> bool:
        return self.x_cm is not None and self.y_cm is not None and self.z_cm is not None


def describe_motion(vx: float, vy: float, vz: float, eps: float = 1e-3) -> str:
    """Human-readable body-frame motion for the preview HUD.

    vx fwd(+)/back(-), vy right(+)/left(-), vz down(+)/up(-).
    """

    def part(v: float, pos: str, neg: str) -> str | None:
        if v > eps:
            return f"{pos} {v:.2f}"
        if v < -eps:
            return f"{neg} {abs(v):.2f}"
        return None

    parts = [
        part(vy, "RIGHT", "LEFT"),
        part(vx, "FWD", "BACK"),
        part(vz, "DOWN", "UP"),
    ]
    active = [p for p in parts if p]
    return "  ".join(active) + " m/s" if active else "HOLD"


class LandingPerception:
    """Opens the camera and produces ``LandingFrame``s.

    Raises if calibration is missing, because centimeter offsets (and therefore
    meaningful setpoints) require it. Use as a context manager or call
    ``close()`` when done.
    """

    def __init__(self, cfg: PerceptionConfig | None = None, require_calibration: bool = True):
        self.cfg = cfg or PerceptionConfig()
        self.calibration = load_calibration()
        if self.calibration is None and require_calibration:
            raise RuntimeError(
                "Camera calibration not found. Run src/06_calibrate_camera.py first; "
                "offboard flight needs cm-accurate offsets."
            )
        self.cap = open_camera(self.cfg.camera_index, self.cfg.width, self.cfg.height)
        self.detector = create_detector(self.cfg.dictionary)
        self.controller = LandingController()
        self.smoother = (
            OffsetSmoother(alpha=self.cfg.smoothing_alpha)
            if self.cfg.smoothing_alpha is not None
            else None
        )
        self.fps = FpsCounter()
        self._start = time.perf_counter()
        self.frame_idx = 0

    def read(self) -> LandingFrame | None:
        """Grab and process one frame. Returns None when the camera fails."""
        ok, frame = self.cap.read()
        if not ok:
            return None
        self.frame_idx += 1
        elapsed = time.perf_counter() - self._start
        fps = self.fps.tick()

        result = detect_markers(frame, self.detector)
        draw_detections(frame, result.corners, result.ids)
        corner, marker_id = first_matching_marker(result.corners, result.ids, self.cfg.marker_id)

        x_cm = y_cm = z_cm = yaw_deg = None
        notes = ""
        if corner is not None and self.calibration is None:
            notes = "marker detected (no calibration -> no cm offset)"
        elif corner is not None:
            pose = estimate_marker_pose(
                corner, marker_id, self.cfg.marker_length_m,
                self.calibration.camera_matrix, self.calibration.dist_coeffs,
            )
            draw_axis(frame, self.calibration.camera_matrix, self.calibration.dist_coeffs, pose.rvec, pose.tvec)
            if self.smoother:
                x_cm, y_cm, z_cm = self.smoother.update((pose.x_cm, pose.y_cm, pose.z_cm))
            else:
                x_cm, y_cm, z_cm = pose.x_cm, pose.y_cm, pose.z_cm
            yaw_deg = pose.yaw_deg
        else:
            notes = "marker not detected"

        output = self.controller.update(corner is not None, x_cm, y_cm, z_cm, elapsed)
        if output.notes:
            notes = output.notes

        return LandingFrame(
            state=output.state.value,
            command_x_cm=output.command_x_cm,
            command_y_cm=output.command_y_cm,
            command_z_cm=output.command_z_cm,
            x_cm=x_cm, y_cm=y_cm, z_cm=z_cm, yaw_deg=yaw_deg,
            marker_detected=corner is not None,
            stable_frames=output.stable_frames,
            fps=fps, elapsed_s=elapsed, notes=notes, frame=frame,
        )

    def draw_overlay(self, lf: LandingFrame, extra: list[str] | None = None):
        """Draw the HUD onto ``lf.frame`` and return it."""
        lines = [
            f"State: {lf.state}",
            f"Command cm: x {lf.command_x_cm:.1f}, y {lf.command_y_cm:.1f}, z {lf.command_z_cm:.1f}",
            f"FPS: {lf.fps:.1f}",
        ]
        if lf.has_pose:
            lines.append(f"Offset cm: x {lf.x_cm:.1f}, y {lf.y_cm:.1f}, z {lf.z_cm:.1f}")
            lines.append(f"Stable frames: {lf.stable_frames}")
        else:
            lines.append(lf.notes)
        if extra:
            lines.extend(extra)
        put_lines(lf.frame, lines)
        return lf.frame

    def close(self) -> None:
        try:
            self.cap.release()
        except Exception:
            pass

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        self.close()
