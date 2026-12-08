"""Offline tests for the pursuit trial: trajectories, plan timing, CSV rows."""

from __future__ import annotations

import csv

import pytest

from fyp.pursuit import paths as P
from fyp.pursuit.log import FIELDS, CsvLogger, Row
from fyp.pursuit.plan import Timing, build_plan, locate, path_segments, total_duration

W, H = 1920, 1080
PROTO = P.Protocol()


def _bounds(path, protocol=PROTO):
    x0, y0, x1, y1 = P.usable_rect(W, H, protocol)
    return x0, y0, x1, y1


def test_targets_stay_inside_the_margin():
    for path in P.PATHS:
        x0, y0, x1, y1 = _bounds(path)
        for i in range(240):
            x, y = P.target_at(path, i * 0.05, W, H, PROTO)
            assert x0 - 1e-6 <= x <= x1 + 1e-6
            assert y0 - 1e-6 <= y <= y1 + 1e-6


def test_horizontal_peaks_at_quarter_periods():
    cx = W / 2
    ax = (W * (1 - 2 * PROTO.margin)) / 2
    period = 1.0 / PROTO.horizontal_hz
    x_max, y = P.target_at(P.Path.HORIZONTAL, period / 4, W, H, PROTO)
    assert x_max == pytest.approx(cx + ax)
    assert y == pytest.approx(H / 2)
    x_min, _ = P.target_at(P.Path.HORIZONTAL, 3 * period / 4, W, H, PROTO)
    assert x_min == pytest.approx(cx - ax)


def test_vertical_uses_the_height_axis():
    cy = H / 2
    ay = (H * (1 - 2 * PROTO.margin)) / 2
    t = 1.0 / (4 * PROTO.vertical_hz)
    x, y = P.target_at(P.Path.VERTICAL, t, W, H, PROTO)
    assert x == pytest.approx(W / 2)
    assert y == pytest.approx(cy + ay)


def test_diagonal_runs_corner_to_corner():
    cx, cy = W / 2, H / 2
    ax = (W * (1 - 2 * PROTO.margin)) / 2
    ay = (H * (1 - 2 * PROTO.margin)) / 2
    t = 1.0 / (4 * PROTO.diagonal_hz)
    x, y = P.target_at(P.Path.DIAGONAL, t, W, H, PROTO)
    assert x == pytest.approx(cx + ax)
    assert y == pytest.approx(cy + ay)


def test_circle_keeps_a_constant_radius():
    cx, cy = W / 2, H / 2
    r = min((W * (1 - 2 * PROTO.margin)) / 2, (H * (1 - 2 * PROTO.margin)) / 2)
    for i in range(40):
        x, y = P.target_at(P.Path.CIRCLE, i * 0.1, W, H, PROTO)
        assert ((x - cx) ** 2 + (y - cy) ** 2) ** 0.5 == pytest.approx(r)


def test_hpattern_sweeps_three_rows():
    ys = [P.target_at(P.Path.HPATTERN, i * 0.05, W, H, PROTO)[1] for i in range(1200)]
    x0, y0, x1, y1 = _bounds(P.Path.HPATTERN)
    assert min(ys) == pytest.approx(y0, abs=2.0)
    assert max(ys) == pytest.approx(y1, abs=2.0)
    mid = (y0 + y1) / 2
    assert any(abs(y - mid) < 2.0 for y in ys)


def test_speed_multiplier_changes_position():
    slow = P.Protocol().scaled(0.5)
    fast = P.Protocol().scaled(2.0)
    x_slow, _ = P.target_at(P.Path.HORIZONTAL, 0.4, W, H, slow)
    x_fast, _ = P.target_at(P.Path.HORIZONTAL, 0.4, W, H, fast)
    assert x_slow != pytest.approx(x_fast)


def test_plan_orders_paths_with_rests_between():
    plan = build_plan([P.Path.HORIZONTAL, P.Path.CIRCLE], Timing(countdown_s=2, path_s=5, rest_s=1))
    assert [s.kind for s in plan] == ["countdown", "path", "rest", "path", "done"]
    assert [s.path for s in path_segments(plan)] == [P.Path.HORIZONTAL, P.Path.CIRCLE]
    assert total_duration(plan) == pytest.approx(13.0)


def test_locate_boundaries():
    plan = build_plan([P.Path.HORIZONTAL, P.Path.VERTICAL], Timing(countdown_s=2, path_s=5, rest_s=1))
    index, seg, into = locate(plan, 0.5)
    assert (index, seg.kind, into) == (0, "countdown", 0.5)
    index, seg, into = locate(plan, 2.0)
    assert (seg.kind, seg.path, into) == ("path", P.Path.HORIZONTAL, 0.0)
    index, seg, into = locate(plan, 6.9)
    assert seg.kind == "path"
    assert into == pytest.approx(4.9)
    index, seg, into = locate(plan, 7.0)
    assert (seg.kind, into) == ("rest", 0.0)
    index, seg, into = locate(plan, 8.0)
    assert (seg.kind, seg.path, into) == ("path", P.Path.VERTICAL, 0.0)
    index, seg, _ = locate(plan, 13.0)
    assert seg.kind == "done"


def test_empty_plan_rejected():
    with pytest.raises(ValueError):
        build_plan([])


def test_logger_round_trip(tmp_path):
    logger = CsvLogger(tmp_path / "session.csv")
    logger.write(Row(0.5, "path", "horizontal", 100.0, 200.0, 101.5, 199.0, True, 3.1))
    logger.write(Row(0.6, "path", "horizontal", 110.0, 200.0, float("nan"), float("nan"), False, float("nan")))
    logger.close()

    with (tmp_path / "session.csv").open(newline="", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    assert list(rows[0]) == list(FIELDS)
    assert rows[0]["valid"] == "1"
    assert float(rows[0]["t_s"]) == pytest.approx(0.5)
    assert rows[1]["valid"] == "0"
    assert rows[1]["gaze_x_px"] == ""
    assert logger.valid_fraction == 0.5


def test_session_ingest_logs_target_at_sample_time(tmp_path):
    from fyp.pursuit.app import SessionRun

    plan = build_plan([P.Path.HORIZONTAL], Timing(countdown_s=0, path_s=10, rest_s=0))
    logger = CsvLogger(tmp_path / "run.csv")
    t0 = 100.0
    run = SessionRun(plan, PROTO, W, H, logger, t0)
    run.ingest(t0 + 0.5, 10.0, 20.0, True, 3.0)
    run.ingest(t0 + 1.0, 11.0, 21.0, True, 3.1)
    logger.close()

    with (tmp_path / "run.csv").open(newline="", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    assert len(rows) == 2
    expected_x, expected_y = P.target_at(P.Path.HORIZONTAL, 0.5, W, H, PROTO)
    assert float(rows[0]["t_s"]) == pytest.approx(0.5)
    assert float(rows[0]["target_x_px"]) == pytest.approx(expected_x, abs=0.01)
    assert float(rows[0]["target_y_px"]) == pytest.approx(expected_y, abs=0.01)
    assert rows[0]["path"] == "horizontal"
