from __future__ import annotations

import argparse
from pathlib import Path

from precision_landing.camera import FpsCounter, open_camera
from precision_landing.visualization import put_lines


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Capture chessboard images for camera calibration.")
    parser.add_argument("--camera-index", type=int, default=0, help="OpenCV camera index.")
    parser.add_argument("--output-dir", type=Path, default=Path("calibration/images"), help="Directory for captured images.")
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
    args.output_dir.mkdir(parents=True, exist_ok=True)
    try:
        cap = open_camera(args.camera_index, args.width, args.height)
    except RuntimeError as exc:
        print(f"ERROR: {exc}")
        return 1

    fps_counter = FpsCounter()
    saved_count = len(list(args.output_dir.glob("calibration_*.png")))
    print("Press space to save a calibration frame; press q to quit.")
    while True:
        ok, frame = cap.read()
        if not ok:
            print("ERROR: Camera read failed.")
            break
        fps = fps_counter.tick()
        put_lines(frame, [f"Saved images: {saved_count}", "Space: save frame", "q: quit", f"FPS: {fps:.1f}"])
        cv2.imshow("Calibration capture", frame)
        key = cv2.waitKey(1) & 0xFF
        if key == ord("q"):
            break
        if key == ord(" "):
            saved_count += 1
            output_path = args.output_dir / f"calibration_{saved_count:03d}.png"
            cv2.imwrite(str(output_path), frame)
            print(f"Saved {output_path}")

    cap.release()
    cv2.destroyAllWindows()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
