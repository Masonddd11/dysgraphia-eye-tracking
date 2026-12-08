"""CSV capture for pursuit sessions: one row per gaze sample.

The target position is computed at the timestamp of the gaze sample, so a row
is already synchronized: ``(t, target, gaze)``. ``valid`` is the tracker's
BPOGV flag; coordinates are still written when it is False so the trial can
show drop-outs.
"""

from __future__ import annotations

import csv
import math
from dataclasses import dataclass
from pathlib import Path

FIELDS = (
    "t_s",
    "phase",
    "path",
    "target_x_px",
    "target_y_px",
    "gaze_x_px",
    "gaze_y_px",
    "valid",
    "pupil_px",
)


@dataclass(frozen=True)
class Row:
    t_s: float
    phase: str
    path: str
    target_x: float
    target_y: float
    gaze_x: float
    gaze_y: float
    valid: bool
    pupil: float


class CsvLogger:
    def __init__(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        self.path = path
        self._fh = path.open("w", newline="", encoding="utf-8")
        self._writer = csv.writer(self._fh)
        self._writer.writerow(FIELDS)
        self.rows = 0
        self.valid_rows = 0

    def write(self, row: Row) -> None:
        self._writer.writerow(
            (
                f"{row.t_s:.4f}",
                row.phase,
                row.path,
                f"{row.target_x:.2f}",
                f"{row.target_y:.2f}",
                "" if math.isnan(row.gaze_x) else f"{row.gaze_x:.2f}",
                "" if math.isnan(row.gaze_y) else f"{row.gaze_y:.2f}",
                1 if row.valid else 0,
                "" if math.isnan(row.pupil) else f"{row.pupil:.3f}",
            )
        )
        self.rows += 1
        if row.valid:
            self.valid_rows += 1

    def close(self) -> None:
        self._fh.close()

    @property
    def valid_fraction(self) -> float:
        return self.valid_rows / self.rows if self.rows else 0.0
