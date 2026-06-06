from __future__ import annotations

import argparse
import time
from pathlib import Path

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
from precision_landing.landing_logic import LandingController
from precision_landing.logging_utils import CsvTelemetryLogger, TelemetryRow, timestamp_for_filename, utc_timestamp_iso
from precision_landing.pose import OffsetSmoother, estimate_marker_pose
from precision_landing.visualization import draw_axis, put_lines


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run marker pose, landing state, command overlay, and CSV logging.")
    parser.add_argument("--camera-index", type=int, default=0, help="OpenCV camera index.")
    parser.add_argument("--dictionary", default=DEFAULT_DICTIONARY_NAME, help="OpenCV ArUco dictionary name.")
    parser.add_argument("--marker-id", type=int, default=DEFAULT_MARKER_ID, help="Marker ID to track.")
    parser.add_argument("--marker-length-m", type=float, default=DEFAULT_MARKER_LENGTH_M, help="Printed marker side length in meters.")
    parser.add_argument("--width", type=int, default=1280, help="Requested capture width.")
    parser.add_argument("--height", type=int, default=720, help="Requested capture height.")
    parser.add_argument("--log-path", type=Path, default=None, help="CSV output path. Default: data/runs/run_TIMESTAMP.csv.")
    parser.add_argument("--no-smoothing", action="store_true", help="Disable offset smoothing.")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    try:
        import cv2
    except ModuleNotFoundError:
        print("ERROR: OpenCV is not installed. Run: pip install -r requirements.txt")
        return 1
    calibration = load_calibration()
    if calibration is None:
        print("WARNING: Calibration files are missing. Landing demo will detect markers but cannot estimate cm offsets.")

    try:
        cap = open_camera(args.camera_index, args.width, args.height)
        detector = create_detector(args.dictionary)
    except (RuntimeError, ValueError) as exc:
        print(f"ERROR: {exc}")
        return 1

    log_path = args.log_path or Path("data/runs") / f"run_{timestamp_for_filename()}.csv"
    controller = LandingController()
    smoother = None if args.no_smoothing else OffsetSmoother(alpha=0.35)
    fps_counter = FpsCounter()
    start = time.perf_counter()
    frame_idx = 0
    print(f"Logging telemetry to {log_path}. Press q to quit.")

    with CsvTelemetryLogger(log_path) as logger:
        while True:
            ok, frame = cap.read()
            if not ok:
                print("ERROR: Camera read failed.")
                break
            frame_idx += 1
            elapsed = time.perf_counter() - start
            fps = fps_counter.tick()
            result = detect_markers(frame, detector)
            draw_detections(frame, result.corners, result.ids)
            corner, marker_id = first_matching_marker(result.corners, result.ids, args.marker_id)

            x_cm = y_cm = z_cm = yaw_deg = raw_x = raw_y = None
            notes = ""
            if corner is not None and calibration is not None:
                pose = estimate_marker_pose(corner, marker_id, args.marker_length_m, calibration.camera_matrix, calibration.dist_coeffs)
                draw_axis(frame, calibration.camera_matrix, calibration.dist_coeffs, pose.rvec, pose.tvec)
                raw_x, raw_y = pose.x_cm, pose.y_cm
                if smoother:
                    x_cm, y_cm, z_cm = smoother.update((pose.x_cm, pose.y_cm, pose.z_cm))
                else:
                    x_cm, y_cm, z_cm = pose.x_cm, pose.y_cm, pose.z_cm
                yaw_deg = pose.yaw_deg
            elif corner is not None:
                notes = "marker detected without calibration"
            else:
                notes = "marker not detected"

            output = controller.update(corner is not None and calibration is not None, x_cm, y_cm, z_cm, elapsed)
            if output.notes:
                notes = output.notes

            logger.write(
                TelemetryRow(
                    timestamp_iso=utc_timestamp_iso(),
                    elapsed_s=elapsed,
                    frame_idx=frame_idx,
                    marker_detected=corner is not None,
                    marker_id=marker_id,
                    x_error_cm=x_cm,
                    y_error_cm=y_cm,
                    z_cm=z_cm,
                    yaw_deg=yaw_deg,
                    raw_x_error_cm=raw_x,
                    raw_y_error_cm=raw_y,
                    state=output.state.value,
                    command_x_cm=output.command_x_cm,
                    command_y_cm=output.command_y_cm,
                    command_z_cm=output.command_z_cm,
                    fps=fps,
                    notes=notes,
                )
            )

            lines = [
                f"Calibration: {'OK' if calibration else 'MISSING'}",
                f"State: {output.state.value}",
                f"Command cm: x {output.command_x_cm:.1f}, y {output.command_y_cm:.1f}, z {output.command_z_cm:.1f}",
                f"FPS: {fps:.1f}",
            ]
            if x_cm is not None:
                lines.extend([f"Offset cm: x {x_cm:.1f}, y {y_cm:.1f}, z {z_cm:.1f}", f"Yaw deg: {yaw_deg:.1f}", f"Stable frames: {output.stable_frames}"])
            else:
                lines.append(notes)
            put_lines(frame, lines)
            cv2.imshow("Landing offset demo", frame)
            if cv2.waitKey(1) & 0xFF == ord("q"):
                break

    cap.release()
    cv2.destroyAllWindows()
    print(f"Wrote {log_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
