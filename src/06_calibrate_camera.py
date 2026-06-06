from __future__ import annotations

import argparse
from pathlib import Path

from precision_landing.calibration import calibrate_from_chessboard_images, save_calibration


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Calibrate the camera from chessboard images.")
    parser.add_argument("--images-dir", type=Path, default=Path("calibration/images"), help="Directory containing calibration images.")
    parser.add_argument("--columns", type=int, default=9, help="Internal chessboard corner columns.")
    parser.add_argument("--rows", type=int, default=6, help="Internal chessboard corner rows.")
    parser.add_argument("--square-size-m", type=float, default=0.024, help="Chessboard square size in meters.")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    image_paths = sorted([*args.images_dir.glob("*.png"), *args.images_dir.glob("*.jpg"), *args.images_dir.glob("*.jpeg")])
    try:
        calibration, image_size, used_count = calibrate_from_chessboard_images(
            image_paths=image_paths,
            chessboard_size=(args.columns, args.rows),
            square_size_m=args.square_size_m,
        )
        save_calibration(calibration, image_size, (args.columns, args.rows), args.square_size_m)
    except (RuntimeError, ValueError) as exc:
        print(f"ERROR: {exc}")
        return 1

    print(f"Calibration complete using {used_count} images.")
    print(f"Image size: {image_size[0]}x{image_size[1]}")
    print(f"RMS reprojection error: {calibration.reprojection_error:.4f}")
    print("Wrote calibration/output/camera_matrix.npy, dist_coeffs.npy, and calibration_report.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

