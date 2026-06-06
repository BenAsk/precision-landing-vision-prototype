from __future__ import annotations

import time
from dataclasses import dataclass


@dataclass
class FpsCounter:
    alpha: float = 0.12
    fps: float = 0.0
    _last_time: float | None = None

    def tick(self) -> float:
        now = time.perf_counter()
        if self._last_time is None:
            self._last_time = now
            return self.fps

        dt = now - self._last_time
        self._last_time = now
        if dt <= 0:
            return self.fps

        instant = 1.0 / dt
        self.fps = instant if self.fps == 0 else self.alpha * instant + (1 - self.alpha) * self.fps
        return self.fps


def open_camera(camera_index: int, width: int | None = None, height: int | None = None):
    import cv2

    cap = cv2.VideoCapture(camera_index, cv2.CAP_DSHOW)
    if width:
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, width)
    if height:
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, height)

    if not cap.isOpened():
        raise RuntimeError(
            f"Could not open camera index {camera_index}. Check that the Logitech webcam is connected "
            "and that no other app is using it."
        )
    return cap

