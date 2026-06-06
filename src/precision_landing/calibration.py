from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path


DEFAULT_CAMERA_MATRIX_PATH = Path("calibration/output/camera_matrix.npy")
DEFAULT_DIST_COEFFS_PATH = Path("calibration/output/dist_coeffs.npy")
DEFAULT_REPORT_PATH = Path("calibration/output/calibration_report.json")


@dataclass(frozen=True)
class CalibrationData:
    camera_matrix: object
    dist_coeffs: object
    reprojection_error: float | None = None


def calibration_available(camera_matrix_path: Path = DEFAULT_CAMERA_MATRIX_PATH, dist_coeffs_path: Path = DEFAULT_DIST_COEFFS_PATH) -> bool:
    return camera_matrix_path.exists() and dist_coeffs_path.exists()


def load_calibration(
    camera_matrix_path: Path = DEFAULT_CAMERA_MATRIX_PATH,
    dist_coeffs_path: Path = DEFAULT_DIST_COEFFS_PATH,
) -> CalibrationData | None:
    import numpy as np

    if not calibration_available(camera_matrix_path, dist_coeffs_path):
        return None
    return CalibrationData(
        camera_matrix=np.load(camera_matrix_path),
        dist_coeffs=np.load(dist_coeffs_path),
    )


def save_calibration(
    calibration: CalibrationData,
    image_size: tuple[int, int],
    chessboard_size: tuple[int, int],
    square_size_m: float,
    camera_matrix_path: Path = DEFAULT_CAMERA_MATRIX_PATH,
    dist_coeffs_path: Path = DEFAULT_DIST_COEFFS_PATH,
    report_path: Path = DEFAULT_REPORT_PATH,
) -> None:
    import numpy as np

    camera_matrix_path.parent.mkdir(parents=True, exist_ok=True)
    np.save(camera_matrix_path, calibration.camera_matrix)
    np.save(dist_coeffs_path, calibration.dist_coeffs)
    report = {
        "image_width": image_size[0],
        "image_height": image_size[1],
        "chessboard_columns": chessboard_size[0],
        "chessboard_rows": chessboard_size[1],
        "square_size_m": square_size_m,
        "reprojection_error": calibration.reprojection_error,
    }
    report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")


def generate_chessboard_image(
    columns: int,
    rows: int,
    square_pixels: int,
    border_pixels: int,
):
    """Render a printable calibration chessboard.

    ``columns`` and ``rows`` are internal-corner counts (matching the
    ``--columns``/``--rows`` flags used by calibration). A board with those
    internal corners needs ``columns + 1`` by ``rows + 1`` squares. A white
    quiet-zone border is added so OpenCV can detect the outer corners.
    """
    import numpy as np

    if columns < 2 or rows < 2:
        raise ValueError("columns and rows (internal corners) must each be at least 2.")
    if square_pixels < 1:
        raise ValueError("square_pixels must be positive.")

    square_columns = columns + 1
    square_rows = rows + 1
    inner_height = square_rows * square_pixels
    inner_width = square_columns * square_pixels
    height = inner_height + 2 * border_pixels
    width = inner_width + 2 * border_pixels

    image = np.full((height, width), 255, np.uint8)
    for row in range(square_rows):
        for column in range(square_columns):
            if (row + column) % 2 == 0:
                y0 = border_pixels + row * square_pixels
                x0 = border_pixels + column * square_pixels
                image[y0 : y0 + square_pixels, x0 : x0 + square_pixels] = 0
    return image


def calibrate_from_chessboard_images(
    image_paths: list[Path],
    chessboard_size: tuple[int, int],
    square_size_m: float,
) -> tuple[CalibrationData, tuple[int, int], int]:
    import cv2
    import numpy as np

    if not image_paths:
        raise ValueError("No calibration images found.")

    object_points_template = np.zeros((chessboard_size[0] * chessboard_size[1], 3), np.float32)
    object_points_template[:, :2] = np.mgrid[0 : chessboard_size[0], 0 : chessboard_size[1]].T.reshape(-1, 2)
    object_points_template *= square_size_m

    object_points = []
    image_points = []
    image_size: tuple[int, int] | None = None

    for path in image_paths:
        image = cv2.imread(str(path))
        if image is None:
            continue
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        image_size = (gray.shape[1], gray.shape[0])
        found, corners = cv2.findChessboardCorners(gray, chessboard_size, None)
        if not found:
            continue

        criteria = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 30, 0.001)
        refined = cv2.cornerSubPix(gray, corners, (11, 11), (-1, -1), criteria)
        object_points.append(object_points_template)
        image_points.append(refined)

    if image_size is None:
        raise RuntimeError("Could not read any calibration images.")
    if len(object_points) < 5:
        raise RuntimeError(f"Only found chessboard corners in {len(object_points)} images. Capture at least 10 good views.")

    rms, camera_matrix, dist_coeffs, _, _ = cv2.calibrateCamera(object_points, image_points, image_size, None, None)
    return CalibrationData(camera_matrix=camera_matrix, dist_coeffs=dist_coeffs, reprojection_error=float(rms)), image_size, len(object_points)
