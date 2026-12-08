"""Session timing: countdown, per-path runs and rests, as a flat segment list.

Pure (no numpy, no hardware). ``locate`` maps a session time to the active
segment so the runner and the tests agree on boundaries.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence

from fyp.pursuit.paths import LABELS, Path


@dataclass(frozen=True)
class Timing:
    countdown_s: float = 3.0
    path_s: float = 15.0
    rest_s: float = 5.0


@dataclass(frozen=True)
class Segment:
    kind: str  # "countdown" | "path" | "rest" | "done"
    label: str
    duration_s: float
    path: Path | None = None


def build_plan(paths: Sequence[Path], timing: Timing | None = None) -> tuple[Segment, ...]:
    """Countdown, then each path with a rest between them (not after the last)."""
    timing = timing or Timing()
    if not paths:
        raise ValueError("a session needs at least one path")
    segments: list[Segment] = [
        Segment("countdown", "Get ready", max(timing.countdown_s, 0.0))
    ]
    for index, path in enumerate(paths):
        segments.append(Segment("path", LABELS[path], max(timing.path_s, 0.1), path))
        if index < len(paths) - 1:
            segments.append(Segment("rest", "Rest", max(timing.rest_s, 0.0)))
    segments.append(Segment("done", "Finished", 0.0))
    return tuple(segments)


def total_duration(plan: Sequence[Segment]) -> float:
    return sum(seg.duration_s for seg in plan)


def locate(plan: Sequence[Segment], t_s: float) -> tuple[int, Segment, float]:
    """(index, segment, seconds into segment) at session time ``t_s``."""
    if t_s <= 0.0:
        return 0, plan[0], 0.0
    elapsed = 0.0
    for index, seg in enumerate(plan):
        if seg.kind == "done":
            return index, seg, 0.0
        if t_s < elapsed + seg.duration_s:
            return index, seg, t_s - elapsed
        elapsed += seg.duration_s
    return len(plan) - 1, plan[-1], 0.0


def path_segments(plan: Sequence[Segment]) -> tuple[Segment, ...]:
    return tuple(seg for seg in plan if seg.kind == "path")
