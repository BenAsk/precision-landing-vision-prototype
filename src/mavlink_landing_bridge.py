"""PX4/MAVLink landing bridge.

Two modes:

* **dry-run** (default): replays a landing telemetry CSV and prints the command
  rows. No connection, no dependencies beyond the standard library. This is the
  original stub behaviour and is handy for inspecting a run.

* **offboard** (``--offboard``): connects to PX4 SITL, takes off, and replays
  the CSV's landing commands as real **offboard velocity setpoints**, moving the
  simulated x500. Requires ``pymavlink`` and a running SITL (see
  ``docs/px4_sitl_setup.md``). On ``LANDING_READY`` (or when the CSV ends) it
  commands an autonomous land and disarms.

SCOPE: simulation only. The camera-frame -> body-frame mapping is an assumed,
configurable convention, not a validated extrinsic calibration. See
``precision_landing/mavlink_offboard.py`` for the safety notes.

Examples::

    # inspect a run, no vehicle:
    python src/mavlink_landing_bridge.py --csv data/runs/run_X.csv

    # fly the run in SITL:
    python src/mavlink_landing_bridge.py --offboard --csv data/runs/run_X.csv \
        --connection udp:127.0.0.1:14540
"""

from __future__ import annotations

import argparse
import csv
import sys
import time
from pathlib import Path

# Make the precision_landing package importable when run as a script.
sys.path.insert(0, str(Path(__file__).resolve().parent))


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="PX4/MAVLink landing bridge.")
    parser.add_argument("--csv", type=Path, default=None, help="Landing telemetry CSV to replay.")
    parser.add_argument(
        "--connection",
        default="udp:127.0.0.1:14540",
        help="PX4/MAVLink connection string (offboard mode). Default: udp:127.0.0.1:14540",
    )
    parser.add_argument("--rate-hz", type=float, default=5.0, help="CSV replay rate.")
    parser.add_argument(
        "--offboard",
        action="store_true",
        help="Send real offboard velocity setpoints to PX4 SITL (requires pymavlink).",
    )
    parser.add_argument("--takeoff-alt", type=float, default=3.0, help="Takeoff/hover altitude (m).")
    parser.add_argument("--gain-lateral", type=float, default=0.01, help="m/s per cm of lateral error.")
    parser.add_argument("--gain-vertical", type=float, default=0.02, help="m/s per cm of vertical command.")
    parser.add_argument("--max-speed", type=float, default=1.0, help="Max lateral speed (m/s).")
    parser.add_argument("--no-takeoff", action="store_true", help="Skip auto takeoff (assume already flying).")
    parser.add_argument("--invert-forward", action="store_true", help="Flip the image-y -> body-x sign.")
    parser.add_argument("--invert-right", action="store_true", help="Flip the image-x -> body-y sign.")
    # Live mode (real-time webcam perception -> offboard, no CSV). Implies offboard.
    parser.add_argument("--live", action="store_true", help="Drive setpoints from the live webcam detector (run on Windows).")
    parser.add_argument("--camera-index", type=int, default=0, help="Live mode: OpenCV camera index.")
    parser.add_argument("--marker-id", type=int, default=23, help="Live mode: ArUco marker ID to track.")
    parser.add_argument("--marker-length-m", type=float, default=0.15, help="Live mode: printed marker side length (m).")
    parser.add_argument("--no-window", action="store_true", help="Live mode: do not open the OpenCV preview window.")
    parser.add_argument("--log", action="store_true", help="Live mode: also record a telemetry CSV to data/runs/.")
    parser.add_argument("--abort-timeout", type=float, default=5.0, help="Live mode: land after this many seconds with no usable target.")
    parser.add_argument("--preview", action="store_true", help="Show the camera + intended-motion arrow only. No MAVLink, no flight (use to set --invert flags).")
    return parser.parse_args()


def _f(value: str | None) -> float:
    """Parse a CSV cell to float, treating blanks/None as 0.0."""
    if value is None or value == "":
        return 0.0
    try:
        return float(value)
    except ValueError:
        return 0.0


def run_dry(csv_path: Path | None, rate_hz: float) -> int:
    """Original stub behaviour: print replayed command rows, send nothing."""
    print("PX4/MAVLink bridge - dry run (no commands sent)")
    if csv_path is None:
        print("Provide --csv data/runs/<run>.csv to replay landing command rows.")
        return 0
    if not csv_path.exists():
        print(f"ERROR: CSV not found: {csv_path}")
        return 1

    delay = 1.0 / max(rate_hz, 0.1)
    with csv_path.open(newline="", encoding="utf-8") as file:
        for row in csv.DictReader(file):
            print(
                "sim command "
                f"state={row.get('state')} "
                f"x={row.get('command_x_cm')}cm "
                f"y={row.get('command_y_cm')}cm "
                f"z={row.get('command_z_cm')}cm"
            )
            time.sleep(delay)
    return 0


def run_offboard(args: argparse.Namespace) -> int:
    """Connect to SITL and fly the CSV as offboard velocity setpoints."""
    if args.csv is None or not args.csv.exists():
        print(f"ERROR: --offboard needs a valid --csv (got: {args.csv})")
        return 1

    from precision_landing.mavlink_offboard import (
        OffboardBridge,
        OffboardConfig,
        body_velocity_from_command,
    )

    cfg = OffboardConfig(
        gain_lateral=args.gain_lateral,
        gain_vertical=args.gain_vertical,
        max_lateral_speed=args.max_speed,
        takeoff_altitude_m=args.takeoff_alt,
        right_sign=-1.0 if args.invert_right else 1.0,
        forward_sign=1.0 if args.invert_forward else -1.0,
    )

    bridge = OffboardBridge(args.connection, cfg=cfg)
    delay = 1.0 / max(args.rate_hz, 0.1)
    try:
        bridge.connect()
        bridge.set_body_velocity(0.0, 0.0, 0.0)
        bridge.start()
        time.sleep(1.0)  # prime the setpoint stream before switching mode
        bridge.engage_offboard()
        if not args.no_takeoff:
            bridge.takeoff()

        print("Replaying landing commands as offboard setpoints. Ctrl-C to abort+land.")
        with args.csv.open(newline="", encoding="utf-8") as file:
            for row in csv.DictReader(file):
                state = (row.get("state") or "").strip()
                if state == "LANDING_READY":
                    print("LANDING_READY -> commanding land.")
                    break

                cx = _f(row.get("command_x_cm"))
                cy = _f(row.get("command_y_cm"))
                cz = _f(row.get("command_z_cm"))
                vx, vy, vz = body_velocity_from_command(cx, cy, cz, cfg)
                bridge.set_body_velocity(vx, vy, vz)
                print(
                    f"state={state:<14} cmd=({cx:+6.1f},{cy:+6.1f},{cz:+6.1f})cm "
                    f"-> vel=({vx:+5.2f},{vy:+5.2f},{vz:+5.2f})m/s alt={bridge.altitude_m()}"
                )
                time.sleep(delay)

        bridge.land()
        time.sleep(5.0)  # let PX4 begin the descent before we stop streaming
        return 0
    except KeyboardInterrupt:
        print("\nInterrupted - commanding land.")
        try:
            bridge.land()
            time.sleep(3.0)
        except Exception:
            pass
        return 130
    except Exception as exc:
        print(f"ERROR: {exc}")
        try:
            bridge.land()
        except Exception:
            pass
        return 1
    finally:
        bridge.close()


def run_live(args: argparse.Namespace) -> int:
    """Real-time loop: webcam detector -> offboard velocity setpoints.

    Run this on native Windows (the webcam is a Windows USB device). With WSL2
    mirrored networking, PX4 SITL is reachable at udp:127.0.0.1:14540.
    """
    from precision_landing.live_perception import LandingPerception, PerceptionConfig
    from precision_landing.mavlink_offboard import (
        OffboardBridge,
        OffboardConfig,
        body_velocity_from_command,
    )

    cfg = OffboardConfig(
        gain_lateral=args.gain_lateral,
        gain_vertical=args.gain_vertical,
        max_lateral_speed=args.max_speed,
        takeoff_altitude_m=args.takeoff_alt,
        right_sign=-1.0 if args.invert_right else 1.0,
        forward_sign=1.0 if args.invert_forward else -1.0,
    )
    pcfg = PerceptionConfig(
        camera_index=args.camera_index,
        marker_id=args.marker_id,
        marker_length_m=args.marker_length_m,
    )

    show = not args.no_window
    cv2 = None
    if show:
        try:
            import cv2  # noqa: F401
        except ImportError:
            show = False

    logger = None
    if args.log:
        from precision_landing.logging_utils import (
            CsvTelemetryLogger,
            TelemetryRow,
            timestamp_for_filename,
            utc_timestamp_iso,
        )
        log_path = Path("data/runs") / f"live_{timestamp_for_filename()}.csv"
        logger = CsvTelemetryLogger(log_path)
        print(f"Recording live telemetry to {log_path}")

    try:
        perception = LandingPerception(pcfg)
    except RuntimeError as exc:
        print(f"ERROR: {exc}")
        return 1

    bridge = OffboardBridge(args.connection, cfg=cfg)
    last_good = time.monotonic()
    try:
        bridge.connect()
        bridge.set_body_velocity(0.0, 0.0, 0.0)
        bridge.start()
        time.sleep(1.0)
        bridge.engage_offboard()

        # Unified loop: the camera window is live the WHOLE time, including the
        # climb, so you can aim the webcam at the marker while it flies. We climb
        # inside the loop instead of with a blocking takeoff(), and we never
        # auto-land until the marker has been acquired at least once -- so a slow
        # line-up can't trigger a premature landing.
        phase = "TRACK" if args.no_takeoff else "CLIMB"
        acquired = False
        last_good = time.monotonic()
        climb_deadline = time.monotonic() + 30.0
        print("Live mode: window is open now. Aim the camera at the marker. q (window) or Ctrl-C to land.")
        while True:
            lf = perception.read()
            if lf is None:
                print("Camera read failed - landing.")
                bridge.land()
                break

            if lf.should_land:
                print("LANDING_READY -> commanding land.")
                bridge.land()
                break

            if phase == "CLIMB":
                alt = bridge.altitude_m()
                if (alt is not None and alt >= cfg.takeoff_altitude_m - 0.2) or time.monotonic() > climb_deadline:
                    phase = "TRACK"
                    last_good = time.monotonic()
                    vx = vy = vz = 0.0
                else:
                    vx, vy, vz = 0.0, 0.0, -cfg.max_climb_speed  # climb; marker is shown but not corrected yet
            elif lf.has_pose:
                vx, vy, vz = body_velocity_from_command(
                    lf.command_x_cm, lf.command_y_cm, lf.command_z_cm, cfg
                )
                acquired = True
                last_good = time.monotonic()
            else:
                vx = vy = vz = 0.0  # hover; only count toward abort once acquired
                if acquired and time.monotonic() - last_good > args.abort_timeout:
                    print(f"Target lost for {args.abort_timeout:.0f}s -> landing.")
                    bridge.land()
                    break
            bridge.set_body_velocity(vx, vy, vz)

            if logger is not None:
                logger.write(
                    TelemetryRow(
                        timestamp_iso=utc_timestamp_iso(), elapsed_s=lf.elapsed_s,
                        frame_idx=perception.frame_idx, marker_detected=lf.marker_detected,
                        marker_id=args.marker_id, x_error_cm=lf.x_cm, y_error_cm=lf.y_cm,
                        z_cm=lf.z_cm, yaw_deg=lf.yaw_deg, raw_x_error_cm=None, raw_y_error_cm=None,
                        state=lf.state, command_x_cm=lf.command_x_cm, command_y_cm=lf.command_y_cm,
                        command_z_cm=lf.command_z_cm, fps=lf.fps, notes=lf.notes,
                    )
                )

            if show:
                import cv2
                status = "waiting for marker" if not acquired else "tracking"
                perception.draw_overlay(lf, extra=[
                    f"phase: {phase} ({status})",
                    f"vel m/s: {vx:+.2f},{vy:+.2f},{vz:+.2f}",
                    f"alt: {bridge.altitude_m()}",
                ])
                cv2.imshow("Live landing bridge", lf.frame)
                if cv2.waitKey(1) & 0xFF == ord("q"):
                    print("q pressed -> landing.")
                    bridge.land()
                    break

        time.sleep(5.0)  # let the descent begin before we stop streaming
        return 0
    except KeyboardInterrupt:
        print("\nInterrupted - commanding land.")
        try:
            bridge.land()
            time.sleep(3.0)
        except Exception:
            pass
        return 130
    except Exception as exc:
        print(f"ERROR: {exc}")
        try:
            bridge.land()
        except Exception:
            pass
        return 1
    finally:
        perception.close()
        bridge.close()
        if logger is not None:
            logger.close()
        if show:
            try:
                import cv2
                cv2.destroyAllWindows()
            except Exception:
                pass


def run_preview(args: argparse.Namespace) -> int:
    """Camera + intended-motion overlay, no MAVLink and no flight.

    Hold the marker in view: a red arrow from image center shows which way the
    drone WOULD move. Correctly configured, the arrow points TOWARD the marker.
    If it points away, add --invert-right and/or --invert-forward and re-run.
    """
    try:
        import cv2
    except ImportError:
        print("ERROR: OpenCV is required for --preview. pip install -r requirements.txt")
        return 1

    from precision_landing.live_perception import (
        LandingPerception,
        PerceptionConfig,
        describe_motion,
    )
    from precision_landing.mavlink_offboard import OffboardConfig, body_velocity_from_command

    cfg = OffboardConfig(
        gain_lateral=args.gain_lateral,
        gain_vertical=args.gain_vertical,
        max_lateral_speed=args.max_speed,
        right_sign=-1.0 if args.invert_right else 1.0,
        forward_sign=1.0 if args.invert_forward else -1.0,
    )
    pcfg = PerceptionConfig(
        camera_index=args.camera_index,
        marker_id=args.marker_id,
        marker_length_m=args.marker_length_m,
    )
    # Tolerate missing calibration so the camera always shows (no cm offsets then).
    perception = LandingPerception(pcfg, require_calibration=False)
    if perception.calibration is None:
        print("WARNING: no calibration -> showing detection only, no motion arrow.")
    print("Preview: no flight. Hold the marker in view. Arrow should point AT it. Press q to quit.")

    try:
        while True:
            lf = perception.read()
            if lf is None:
                print("Camera read failed.")
                break
            if lf.has_pose:
                vx, vy, vz = body_velocity_from_command(lf.command_x_cm, lf.command_y_cm, lf.command_z_cm, cfg)
            else:
                vx = vy = vz = 0.0
            perception.draw_overlay(
                lf,
                extra=[
                    "PREVIEW - no flight",
                    f"would move: {describe_motion(vx, vy, vz)}",
                    "arrow points AT marker = correct;",
                    "else use --invert-right / --invert-forward",
                ],
            )
            h, w = lf.frame.shape[:2]
            cx, cy = w // 2, h // 2
            scale = 250.0
            ex = int(cx + vy * scale)   # body +y (right) -> screen right
            ey = int(cy - vx * scale)   # body +x (fwd)   -> screen up
            cv2.circle(lf.frame, (cx, cy), 5, (0, 255, 255), -1)
            if (vx, vy) != (0.0, 0.0):
                cv2.arrowedLine(lf.frame, (cx, cy), (ex, ey), (0, 0, 255), 3, tipLength=0.3)
            cv2.imshow("Live bridge PREVIEW (no flight)", lf.frame)
            if cv2.waitKey(1) & 0xFF == ord("q"):
                break
        return 0
    finally:
        perception.close()
        try:
            cv2.destroyAllWindows()
        except Exception:
            pass


def main() -> int:
    args = parse_args()
    if args.preview:
        return run_preview(args)
    if args.live:
        return run_live(args)
    if args.offboard:
        return run_offboard(args)
    print(f"Connection target (offboard mode only): {args.connection}")
    return run_dry(args.csv, args.rate_hz)


if __name__ == "__main__":
    raise SystemExit(main())
