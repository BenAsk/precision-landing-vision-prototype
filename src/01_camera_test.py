from __future__ import annotations

import argparse

from precision_landing.camera import FpsCounter, open_camera
from precision_landing.visualization import put_lines


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Open the webcam and display a live FPS overlay.")
    parser.add_argument("--camera-index", type=int, default=0, help="OpenCV camera index. Default: 0.")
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
    except RuntimeError as exc:
        print(f"ERROR: {exc}")
        return 1

    fps_counter = FpsCounter()
    print("Camera opened. Press q to quit.")
    while True:
        ok, frame = cap.read()
        if not ok:
            print("ERROR: Camera read failed.")
            break
        fps = fps_counter.tick()
        put_lines(frame, [f"Camera index: {args.camera_index}", f"FPS: {fps:.1f}", "Press q to quit"])
        cv2.imshow("Camera test", frame)
        if cv2.waitKey(1) & 0xFF == ord("q"):
            break

    cap.release()
    cv2.destroyAllWindows()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
