from __future__ import annotations

import argparse

from precision_landing.aruco import DEFAULT_DICTIONARY_NAME, DEFAULT_MARKER_ID, create_detector, detect_markers, draw_detections
from precision_landing.camera import FpsCounter, open_camera
from precision_landing.visualization import put_lines


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Detect an ArUco marker from a webcam stream.")
    parser.add_argument("--camera-index", type=int, default=0, help="OpenCV camera index.")
    parser.add_argument("--dictionary", default=DEFAULT_DICTIONARY_NAME, help="OpenCV ArUco dictionary name.")
    parser.add_argument("--marker-id", type=int, default=DEFAULT_MARKER_ID, help="Marker ID expected in the scene.")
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
    try:
        cap = open_camera(args.camera_index, args.width, args.height)
        detector = create_detector(args.dictionary)
    except (RuntimeError, ValueError) as exc:
        print(f"ERROR: {exc}")
        return 1

    fps_counter = FpsCounter()
    print("Detecting markers. Press q to quit.")
    while True:
        ok, frame = cap.read()
        if not ok:
            print("ERROR: Camera read failed.")
            break
        result = detect_markers(frame, detector)
        draw_detections(frame, result.corners, result.ids)
        ids = [] if result.ids is None else [int(v) for v in result.ids.flatten()]
        fps = fps_counter.tick()
        put_lines(frame, [f"Expected ID: {args.marker_id}", f"Detected IDs: {ids}", f"FPS: {fps:.1f}", "Press q to quit"])
        cv2.imshow("ArUco detection", frame)
        if cv2.waitKey(1) & 0xFF == ord("q"):
            break

    cap.release()
    cv2.destroyAllWindows()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
