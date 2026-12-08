"""Display facts and frame pacing (no window required)."""

from __future__ import annotations

import sys

import pytest

from fyp.pursuit import display


def test_clamp_hz_bounds():
    assert display.clamp_hz(5) == display.MIN_HZ
    assert display.clamp_hz(10_000) == display.MAX_HZ
    assert display.clamp_hz(60) == 60


def test_pacer_period_and_schedule():
    pacer = display.Pacer(60)
    assert pacer.period == pytest.approx(1 / 60)
    pacer.start(now=100.0)
    assert pacer.next_frame == pytest.approx(100.0 + 1 / 60)
    left = pacer.remaining(100.0)
    assert left == pytest.approx(1 / 60)
    assert pacer.next_frame == pytest.approx(100.0 + 2 / 60)


def test_pacer_skips_when_late_and_resyncs():
    pacer = display.Pacer(60)
    pacer.start(now=0.0)
    left = pacer.remaining(10.0)  # ten seconds behind: never sleep
    assert left == 0.0
    assert pacer.next_frame == pytest.approx(10.0 + 1 / 60)


def test_hz_is_clamped_to_sane_range():
    assert display.Pacer(1).period == pytest.approx(1 / display.MIN_HZ)
    assert display.Pacer(1000).period == pytest.approx(1 / display.MAX_HZ)


def test_refresh_falls_back_sanely():
    hz = display.refresh_hz()
    assert display.MIN_HZ <= hz <= display.MAX_HZ


def test_screen_size_is_positive_or_unknown():
    size = display.screen_size()
    if sys.platform == "win32":
        assert size is not None
        assert size[0] > 0 and size[1] > 0
    else:
        assert size is None or (size[0] > 0 and size[1] > 0)
