from __future__ import annotations

import math
from dataclasses import dataclass
from enum import Enum

from precision_landing.pose import command_from_camera_error


CENTERING_THRESHOLD_CM = 10.0
LANDING_READY_THRESHOLD_CM = 2.5
MAX_TARGET_LOST_SECONDS = 1.0
MIN_STABLE_FRAMES = 10
DESCENT_HEIGHT_CM = 100.0
FINAL_HEIGHT_CM = 20.0


class LandingState(str, Enum):
    SEARCHING = "SEARCHING"
    TARGET_ACQUIRED = "TARGET_ACQUIRED"
    CENTERING = "CENTERING"
    DESCENDING = "DESCENDING"
    LANDING_READY = "LANDING_READY"
    ABORT_OR_RETRY = "ABORT_OR_RETRY"


@dataclass(frozen=True)
class LandingOutput:
    state: LandingState
    command_x_cm: float = 0.0
    command_y_cm: float = 0.0
    command_z_cm: float = 0.0
    lateral_error_cm: float = 0.0
    stable_frames: int = 0
    notes: str = ""


@dataclass
class LandingController:
    centering_threshold_cm: float = CENTERING_THRESHOLD_CM
    landing_ready_threshold_cm: float = LANDING_READY_THRESHOLD_CM
    max_target_lost_seconds: float = MAX_TARGET_LOST_SECONDS
    min_stable_frames: int = MIN_STABLE_FRAMES
    descent_height_cm: float = DESCENT_HEIGHT_CM
    final_height_cm: float = FINAL_HEIGHT_CM

    _last_seen_s: float | None = None
    _stable_frames: int = 0

    def reset(self) -> None:
        self._last_seen_s = None
        self._stable_frames = 0

    def update(
        self,
        marker_detected: bool,
        x_error_cm: float | None,
        y_error_cm: float | None,
        z_cm: float | None,
        elapsed_s: float,
    ) -> LandingOutput:
        if not marker_detected:
            self._stable_frames = 0
            if self._last_seen_s is not None and elapsed_s - self._last_seen_s > self.max_target_lost_seconds:
                return LandingOutput(LandingState.ABORT_OR_RETRY, notes="target lost longer than threshold")
            return LandingOutput(LandingState.SEARCHING, notes="no marker detected")

        if x_error_cm is None or y_error_cm is None or z_cm is None:
            self._stable_frames = 0
            return LandingOutput(LandingState.TARGET_ACQUIRED, notes="marker detected without pose")

        self._last_seen_s = elapsed_s
        lateral_error = math.hypot(x_error_cm, y_error_cm)
        command_x, command_y, command_z = command_from_camera_error(x_error_cm, y_error_cm, z_cm)

        if lateral_error > self.centering_threshold_cm:
            self._stable_frames = 0
            return LandingOutput(
                LandingState.CENTERING,
                command_x,
                command_y,
                0.0,
                lateral_error,
                self._stable_frames,
                "lateral error above centering threshold",
            )

        if lateral_error <= self.landing_ready_threshold_cm:
            self._stable_frames += 1
        else:
            self._stable_frames = 0

        if lateral_error <= self.landing_ready_threshold_cm and self._stable_frames >= self.min_stable_frames and z_cm <= self.descent_height_cm:
            return LandingOutput(
                LandingState.LANDING_READY,
                0.0,
                0.0,
                0.0,
                lateral_error,
                self._stable_frames,
                "stable within final threshold",
            )

        return LandingOutput(
            LandingState.DESCENDING,
            command_x,
            command_y,
            command_z,
            lateral_error,
            self._stable_frames,
            "within centering threshold",
        )

