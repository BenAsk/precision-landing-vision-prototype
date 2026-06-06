from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Iterable


@dataclass(frozen=True)
class MarkerPose:
    marker_id: int
    x_cm: float
    y_cm: float
    z_cm: float
    yaw_deg: float
    rvec: object
    tvec: object


def meters_to_cm(value_m):
    return value_m * 100.0


def yaw_from_rvec(rvec) -> float:
    import cv2

    rotation_matrix, _ = cv2.Rodrigues(rvec.reshape(3, 1))
    yaw_rad = math.atan2(rotation_matrix[1, 0], rotation_matrix[0, 0])
    return math.degrees(yaw_rad)


def estimate_marker_pose(corners, marker_id: int, marker_length_m: float, camera_matrix, dist_coeffs) -> MarkerPose:
    import cv2

    rvecs, tvecs, _ = cv2.aruco.estimatePoseSingleMarkers([corners], marker_length_m, camera_matrix, dist_coeffs)
    rvec = rvecs[0][0]
    tvec = tvecs[0][0]
    x_cm, y_cm, z_cm = meters_to_cm(tvec)
    return MarkerPose(
        marker_id=marker_id,
        x_cm=float(x_cm),
        y_cm=float(y_cm),
        z_cm=float(z_cm),
        yaw_deg=float(yaw_from_rvec(rvec)),
        rvec=rvec,
        tvec=tvec,
    )


def command_from_camera_error(x_error_cm: float, y_error_cm: float, z_cm: float, descent_step_cm: float = -5.0) -> tuple[float, float, float]:
    """Return camera-frame correction command in centimeters.

    Positive x means the target appears right of the camera center, so the simple
    demo command is positive x. Positive y follows the image/camera frame. This
    is not a drone body-frame command without camera-to-body extrinsics.
    """

    return (float(x_error_cm), float(y_error_cm), float(descent_step_cm if z_cm > 0 else 0.0))


class OffsetSmoother:
    def __init__(self, alpha: float = 0.35):
        if not 0 < alpha <= 1:
            raise ValueError("alpha must be in the range (0, 1].")
        self.alpha = alpha
        self._value: tuple[float, ...] | None = None

    def update(self, sample: Iterable[float]) -> tuple[float, ...]:
        sample_values = tuple(float(value) for value in sample)
        if self._value is None:
            self._value = sample_values
        else:
            self._value = tuple(
                self.alpha * new_value + (1 - self.alpha) * old_value
                for new_value, old_value in zip(sample_values, self._value, strict=True)
            )
        return self._value

    def reset(self) -> None:
        self._value = None
