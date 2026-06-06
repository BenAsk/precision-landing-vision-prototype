from __future__ import annotations

import csv
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path


TELEMETRY_FIELDS = [
    "timestamp_iso",
    "elapsed_s",
    "frame_idx",
    "marker_detected",
    "marker_id",
    "x_error_cm",
    "y_error_cm",
    "z_cm",
    "yaw_deg",
    "raw_x_error_cm",
    "raw_y_error_cm",
    "state",
    "command_x_cm",
    "command_y_cm",
    "command_z_cm",
    "fps",
    "notes",
]


@dataclass
class TelemetryRow:
    timestamp_iso: str
    elapsed_s: float
    frame_idx: int
    marker_detected: bool
    marker_id: int | None
    x_error_cm: float | None
    y_error_cm: float | None
    z_cm: float | None
    yaw_deg: float | None
    raw_x_error_cm: float | None
    raw_y_error_cm: float | None
    state: str
    command_x_cm: float
    command_y_cm: float
    command_z_cm: float
    fps: float
    notes: str = ""


def timestamp_for_filename() -> str:
    return datetime.now().strftime("%Y%m%d_%H%M%S")


def utc_timestamp_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class CsvTelemetryLogger:
    def __init__(self, output_path: Path):
        output_path.parent.mkdir(parents=True, exist_ok=True)
        self.output_path = output_path
        self._file = output_path.open("w", newline="", encoding="utf-8")
        self._writer = csv.DictWriter(self._file, fieldnames=TELEMETRY_FIELDS)
        self._writer.writeheader()

    def write(self, row: TelemetryRow) -> None:
        self._writer.writerow(asdict(row))
        self._file.flush()

    def close(self) -> None:
        self._file.close()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        self.close()

