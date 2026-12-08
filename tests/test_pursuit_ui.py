"""Live painters: incremental frames for the screens that move."""

from __future__ import annotations

import time

from fyp.pursuit import paths as P
from fyp.pursuit import ui
from fyp.pursuit.plan import Timing


def test_column_keeps_design_width_on_wide_screens():
    # 16:9: the panel scales with the window exactly as before.
    assert ui._column(1920, 1080, 0.405) == int(1920 * 0.405)
    # 21:9: capped at the width the same height would have in 16:9.
    assert ui._column(3440, 1440, 0.405) == int(1440 * 0.405 * 16 / 9)


def test_session_view_renders_and_moves_the_target():
    w, h = 480, 270
    view = ui.SessionView(w, h, "Horizontal", 1, 5)
    frame = view.render(1.0, 15.0, 1.0, 103.0, (100.0, 135.0), None, False)
    assert frame.shape == (h, w, 3)
    a = frame.copy()
    frame = view.render(1.1, 15.0, 1.1, 103.0, (300.0, 135.0), None, False)
    assert frame.shape == (h, w, 3)
    assert not (a == frame).all()


def test_session_view_restores_previous_target():
    w, h = 480, 270
    view = ui.SessionView(w, h, "Horizontal", 1, 5)
    with_target = view.render(1.0, 15.0, 1.0, 103.0, (100.0, 135.0), None, False).copy()
    without = view.render(1.0, 15.0, 1.0, 103.0, None, None, False).copy()
    assert not (with_target == without).all()
    # A second pass without a target has erased the sprite from the frame.
    again = view.render(1.0, 15.0, 1.0, 103.0, None, None, False).copy()
    assert (again == without).all()


def test_gaze_view_renders_bubble_and_readout():
    w, h = 480, 270
    view = ui.GazeTestView(w, h, "Gazepoint  480x270")
    now = time.perf_counter()
    trail = [(now - 0.3, 120.0, 120.0), (now - 0.1, 200.0, 140.0)]
    frame = view.render((200.0, 140.0), trail, 0.97, 143.0, now)
    assert frame.shape == (h, w, 3)
    assert frame.mean() > 0
    # No gaze: the readout switches to the connection hint without failing.
    frame = view.render(None, trail, 0.0, 0.0, now)
    assert frame.shape == (h, w, 3)


def test_run_ui_state_machine_drives_every_screen(monkeypatch, tmp_path):
    """Run the real loop with a fake OpenCV window: menu -> session -> summary."""
    import fyp.pursuit.app as app

    shapes: list[tuple[int, ...]] = []
    keys = {"value": -1}

    def poll():
        return 27 if len(shapes) > 45 else -1  # Esc a few frames into the summary

    monkeypatch.setattr(app.cv2, "namedWindow", lambda *a, **k: None)
    monkeypatch.setattr(app.cv2, "setWindowProperty", lambda *a, **k: None)
    monkeypatch.setattr(app.cv2, "imshow", lambda name, img: shapes.append(img.shape))
    monkeypatch.setattr(app.cv2, "pollKey", poll)
    monkeypatch.setattr(app.cv2, "getWindowProperty", lambda *a: 1.0)
    monkeypatch.setattr(app.cv2, "destroyAllWindows", lambda: None)
    monkeypatch.setattr(app.cv2, "destroyWindow", lambda *a: None)
    monkeypatch.setattr(app.time, "sleep", lambda s: None)

    args = app.parse_args(
        ["--demo", "--windowed", "--autostart", "--only", "horizontal", "--duration", "0.1"]
    )
    settings = app.Settings(
        width=480,
        height=270,
        protocol=P.Protocol(),
        timing=Timing(countdown_s=0.0, path_s=0.1, rest_s=0.0),
        out=tmp_path,
        demo=True,
    )
    code = app.run_ui(args, settings, None, "Demo mode")
    assert code == 0
    assert len(shapes) > 10
    assert all(shape == (270, 480, 3) for shape in shapes)
    assert list(tmp_path.glob("pursuit_*.csv"))
