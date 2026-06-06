from __future__ import annotations

import argparse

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
from precision_landing.pose import estimate_marker_pose
from precision_landing.visualization import draw_axis, put_lines


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Estimate calibrated ArUco marker pose in centimeters.")
    parser.add_argument("--camera-index", type=int, default=0, help="OpenCV camera index.")
    parser.add_argument("--dictionary", default=DEFAULT_DICTIONARY_NAME, help="OpenCV ArUco dictionary name.")
    parser.add_argument("--marker-id", type=int, default=DEFAULT_MARKER_ID, help="Marker ID to estimate.")
    parser.add_argument("--marker-length-m", type=float, default=DEFAULT_MARKER_LENGTH_M, help="Printed marker side length in meters.")
    parser.add_argument("--width", type=int, default=1280, help="Requested capture width.")
    parser.add_argument("--height", type=int, default=720, help="Requested capture height.")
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
        print("WARNING: Calibration files are missing. Detection will run, but centimeter pose estimation is disabled.")
        print("Run src/05_capture_calibration_images.py and src/06_calibrate_camera.py first.")

    try:
        cap = open_camera(args.camera_index, args.width, args.height)
        detector = create_detector(args.dictionary)
    except (RuntimeError, ValueError) as exc:
        print(f"ERROR: {exc}")
        return 1

    fps_counter = FpsCounter()
    while True:
        ok, frame = cap.read()
        if not ok:
            print("ERROR: Camera read failed.")
            break
        result = detect_markers(frame, detector)
        draw_detections(frame, result.corners, result.ids)
        corner, marker_id = first_matching_marker(result.corners, result.ids, args.marker_id)
        fps = fps_counter.tick()
        lines = [f"Calibration: {'OK' if calibration else 'MISSING'}", f"FPS: {fps:.1f}", "Press q to quit"]
        if corner is not None and calibration is not None:
            pose = estimate_marker_pose(corner, marker_id, args.marker_length_m, calibration.camera_matrix, calibration.dist_coeffs)
            draw_axis(frame, calibration.camera_matrix, calibration.dist_coeffs, pose.rvec, pose.tvec)
            lines.extend([f"Marker ID: {pose.marker_id}", f"x/y/z cm: {pose.x_cm:.1f}, {pose.y_cm:.1f}, {pose.z_cm:.1f}", f"yaw deg: {pose.yaw_deg:.1f}"])
        elif corner is not None:
            lines.append(f"Marker ID: {marker_id} detected; calibrate for pose")
        else:
            lines.append(f"Marker ID {args.marker_id}: not detected")
        put_lines(frame, lines)
        cv2.imshow("Pose estimation", frame)
        if cv2.waitKey(1) & 0xFF == ord("q"):
            break

    cap.release()
    cv2.destroyAllWindows()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
