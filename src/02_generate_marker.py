from __future__ import annotations

import argparse
from pathlib import Path

from precision_landing.aruco import DEFAULT_DICTIONARY_NAME, DEFAULT_MARKER_ID, generate_marker_image


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate a printable OpenCV ArUco marker image.")
    parser.add_argument("--marker-id", type=int, default=DEFAULT_MARKER_ID, help="Marker ID to generate.")
    parser.add_argument("--dictionary", default=DEFAULT_DICTIONARY_NAME, help="OpenCV ArUco dictionary name.")
    parser.add_argument("--pixels", type=int, default=1000, help="Marker side length in pixels.")
    parser.add_argument("--output", type=Path, default=Path("markers/aruco_6x6_250_id23.png"), help="Output PNG path.")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    try:
        import cv2
    except ModuleNotFoundError:
        print("ERROR: OpenCV is not installed. Run: pip install -r requirements.txt")
        return 1
    args.output.parent.mkdir(parents=True, exist_ok=True)
    try:
        image = generate_marker_image(args.marker_id, args.pixels, args.dictionary)
    except (AttributeError, ValueError) as exc:
        print(f"ERROR: Could not generate marker: {exc}")
        return 1
    cv2.imwrite(str(args.output), image)
    print(f"Wrote {args.output}. Print it square; default physical side length used by demos is 0.15 m.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
