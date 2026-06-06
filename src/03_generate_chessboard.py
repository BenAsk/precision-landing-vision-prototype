from __future__ import annotations

import argparse
from pathlib import Path

from precision_landing.calibration import generate_chessboard_image

METERS_PER_INCH = 0.0254


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate a printable camera-calibration chessboard image.")
    parser.add_argument("--columns", type=int, default=9, help="Internal chessboard corner columns (must match 06_calibrate_camera.py).")
    parser.add_argument("--rows", type=int, default=6, help="Internal chessboard corner rows (must match 06_calibrate_camera.py).")
    parser.add_argument("--square-size-m", type=float, default=0.024, help="Printed square size in meters (must match 06_calibrate_camera.py).")
    parser.add_argument("--dpi", type=int, default=300, help="Print resolution used to size the squares in pixels.")
    parser.add_argument("--output", type=Path, default=Path("calibration/chessboard_9x6_24mm.png"), help="Output PNG path.")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    try:
        import cv2
    except ModuleNotFoundError:
        print("ERROR: OpenCV is not installed. Run: pip install -r requirements.txt")
        return 1
    square_pixels = round(args.square_size_m / METERS_PER_INCH * args.dpi)
    border_pixels = square_pixels
    args.output.parent.mkdir(parents=True, exist_ok=True)
    try:
        image = generate_chessboard_image(args.columns, args.rows, square_pixels, border_pixels)
    except ValueError as exc:
        print(f"ERROR: Could not generate chessboard: {exc}")
        return 1
    cv2.imwrite(str(args.output), image)
    width_m = (args.columns + 1) * args.square_size_m
    height_m = (args.rows + 1) * args.square_size_m
    print(f"Wrote {args.output}. Print it at 100% scale (no 'fit to page') on a flat, rigid sheet.")
    print(f"Board is {args.columns + 1}x{args.rows + 1} squares ({args.columns}x{args.rows} internal corners), about {width_m * 100:.1f} x {height_m * 100:.1f} cm at {args.dpi} DPI.")
    print(f"Measure a printed square; pass its real size to 06_calibrate_camera.py via --square-size-m if it differs from {args.square_size_m} m.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
