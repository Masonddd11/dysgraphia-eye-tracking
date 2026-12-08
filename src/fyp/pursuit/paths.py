"""Pure target trajectories for the oculomotor pursuit trial.

Coordinates are screen pixels; the target is confined to a margin so it never
touches the bezel. Everything here is numpy-free and testable offline; the
Gazepoint I/O and drawing live in ``app.py`` / ``ui.py``.

Clinical paths (the OT's pen movements, digitised):
- horizontal: left-right sinusoid
- vertical: up-down sinusoid
- diagonal: in-phase x/y sinusoid
- hpattern: three horizontal sweeps joined at alternating ends
- circle: clockwise circle

Speeds are fixed defaults in ``Protocol``; the trial exposes them only through
one ``--speed`` multiplier so the therapist sees a repeatable task.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from enum import Enum


class Path(str, Enum):
    HORIZONTAL = "horizontal"
    VERTICAL = "vertical"
    DIAGONAL = "diagonal"
    HPATTERN = "hpattern"
    CIRCLE = "circle"


PATHS: tuple[Path, ...] = (
    Path.HORIZONTAL,
    Path.VERTICAL,
    Path.DIAGONAL,
    Path.HPATTERN,
    Path.CIRCLE,
)

LABELS: dict[Path, str] = {
    Path.HORIZONTAL: "Horizontal",
    Path.VERTICAL: "Vertical",
    Path.DIAGONAL: "Diagonal",
    Path.HPATTERN: "H-pattern",
    Path.CIRCLE: "Circle",
}

HINTS: dict[Path, str] = {
    Path.HORIZONTAL: "left and right",
    Path.VERTICAL: "up and down",
    Path.DIAGONAL: "one diagonal line",
    Path.HPATTERN: "three horizontal sweeps",
    Path.CIRCLE: "one clockwise circle",
}


@dataclass(frozen=True)
class Protocol:
    """Target geometry and speed. Defaults are the trial values."""

    margin: float = 0.12  # fraction of each screen edge kept clear
    horizontal_hz: float = 0.25
    vertical_hz: float = 0.25
    diagonal_hz: float = 0.22
    circle_hz: float = 0.20
    h_sweep_speed: float = 0.36  # usable widths per second along the H path

    def scaled(self, factor: float) -> Protocol:
        """Same geometry with every speed multiplied by ``factor``."""
        factor = max(float(factor), 0.05)
        return Protocol(
            margin=self.margin,
            horizontal_hz=self.horizontal_hz * factor,
            vertical_hz=self.vertical_hz * factor,
            diagonal_hz=self.diagonal_hz * factor,
            circle_hz=self.circle_hz * factor,
            h_sweep_speed=self.h_sweep_speed * factor,
        )


def usable_rect(width_px: float, height_px: float, protocol: Protocol) -> tuple[float, float, float, float]:
    """(x0, y0, x1, y1) of the rectangle the target may use."""
    m = min(max(protocol.margin, 0.0), 0.45)
    return (m * width_px, m * height_px, (1.0 - m) * width_px, (1.0 - m) * height_px)


# H path in normalised usable-rect coordinates: three horizontal sweeps at the
# top, middle and bottom, joined at alternating ends.
_H_NODES: tuple[tuple[float, float], ...] = (
    (0.0, 0.0),
    (1.0, 0.0),
    (1.0, 0.5),
    (0.0, 0.5),
    (0.0, 1.0),
    (1.0, 1.0),
)
# Forward, then the reverse (a there-and-back loop, continuous at the turn).
_H_SEQ: tuple[tuple[float, float], ...] = _H_NODES + _H_NODES[-2::-1]


def _h_polyline(width_px: float, height_px: float, protocol: Protocol) -> list[tuple[float, float]]:
    x0, y0, x1, y1 = usable_rect(width_px, height_px, protocol)
    return [(x0 + nx * (x1 - x0), y0 + ny * (y1 - y0)) for nx, ny in _H_SEQ]


def _h_position(t_s: float, width_px: float, height_px: float, protocol: Protocol) -> tuple[float, float]:
    pts = _h_polyline(width_px, height_px, protocol)
    lengths = [math.dist(a, b) for a, b in zip(pts, pts[1:])]
    total = sum(lengths)
    if total <= 0.0:
        return pts[0]
    speed = max(protocol.h_sweep_speed, 0.01) * max(width_px * (1.0 - 2 * protocol.margin), 1.0)
    distance = (speed * t_s) % total
    for (a, b), length in zip(zip(pts, pts[1:]), lengths):
        if distance <= length or length == 0.0:
            f = distance / length if length else 0.0
            return (a[0] + f * (b[0] - a[0]), a[1] + f * (b[1] - a[1]))
        distance -= length
    return pts[-1]


def target_at(
    path: Path,
    t_s: float,
    width_px: float,
    height_px: float,
    protocol: Protocol | None = None,
) -> tuple[float, float]:
    """Target centre in pixels at ``t_s`` seconds into the path."""
    protocol = protocol or Protocol()
    x0, y0, x1, y1 = usable_rect(width_px, height_px, protocol)
    cx, cy = (x0 + x1) / 2.0, (y0 + y1) / 2.0
    ax, ay = (x1 - x0) / 2.0, (y1 - y0) / 2.0
    t = max(t_s, 0.0)

    if path is Path.HORIZONTAL:
        return cx + ax * math.sin(2 * math.pi * protocol.horizontal_hz * t), cy
    if path is Path.VERTICAL:
        return cx, cy + ay * math.sin(2 * math.pi * protocol.vertical_hz * t)
    if path is Path.DIAGONAL:
        s = math.sin(2 * math.pi * protocol.diagonal_hz * t)
        return cx + ax * s, cy + ay * s
    if path is Path.CIRCLE:
        r = min(ax, ay)
        a = 2 * math.pi * protocol.circle_hz * t
        return cx + r * math.cos(a), cy + r * math.sin(a)
    if path is Path.HPATTERN:
        return _h_position(t, width_px, height_px, protocol)
    raise ValueError(f"unknown path: {path!r}")
