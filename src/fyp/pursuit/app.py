"""fyp-pursuit: moving-target oculomotor trial for therapist review.

A trial build, not a scoring tool. It renders the five clinical target paths
(horizontal, vertical, diagonal, H, circle), streams Gazepoint gaze at 150 Hz,
and writes one synchronized CSV row per gaze sample:

    t_s, phase, path, target_x_px, target_y_px, gaze_x_px, gaze_y_px, valid, pupil_px

The target position in each row is computed at that sample's timestamp, so the
file is already aligned. No metrics are computed here; that is the next phase.

Modes:
- default: fullscreen menu + session (for the OT)
- --demo: synthetic gaze, no tracker (to show the interface)
- --headless: run one full session with no window, print the summary
"""

from __future__ import annotations

import argparse
import math
import random
import statistics
import time
from collections import deque
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import cv2
import numpy as np

from fyp.gazepoint.client import OpenGazeClient, OpenGazeError
from fyp.pursuit import display
from fyp.pursuit import paths as P
from fyp.pursuit import ui
from fyp.pursuit.log import CsvLogger, Row
from fyp.pursuit.plan import Segment, Timing, build_plan, locate, total_duration

WINDOW = "fyp-pursuit"
DEFAULT_OUT = Path("data") / "pursuit"

# Arrow keys arrive as full codes from waitKeyEx: GTK on Linux, Win32 on Windows.
_KEY_UP = (82, 2490368, 65362)
_KEY_DOWN = (84, 2621440, 65364)


def _is_up(key: int) -> bool:
    return key in _KEY_UP or key == ord("w")


def _is_down(key: int) -> bool:
    return key in _KEY_DOWN or key == ord("s")

_CONNECT_HELP = (
    "The trial cannot reach the eye tracker.",
    "Start Gazepoint Control on this PC, connect the GP3 HD, then open the trial again.",
    "Use --demo to preview the interface without the tracker.",
)

_ENABLE = (
    "ENABLE_SEND_TIME",
    "ENABLE_SEND_POG_BEST",
    "ENABLE_SEND_PUPIL_LEFT",
    "ENABLE_SEND_PUPIL_RIGHT",
)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(prog="fyp-pursuit", description=__doc__)
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=4242)
    p.add_argument("--screen-w", type=int, default=0, help="override screen width (0 = query)")
    p.add_argument("--screen-h", type=int, default=0, help="override screen height (0 = query)")
    p.add_argument("--test-gaze", action="store_true", help="open the tracking check screen")
    p.add_argument("--demo", action="store_true", help="synthetic gaze, no tracker")
    p.add_argument("--headless", action="store_true", help="no window; run one session")
    p.add_argument("--windowed", action="store_true", help="window instead of fullscreen")
    p.add_argument("--fps", type=float, default=60.0,
                   help="presentation rate; match the panel (default 60)")
    p.add_argument("--autostart", action="store_true", help="skip the menu and start the session")
    p.add_argument("--duration", type=float, default=15.0, help="seconds per path (default 15)")
    p.add_argument("--speed", type=float, default=1.0, help="target speed multiplier")
    p.add_argument("--only", choices=[p.value for p in P.PATHS], default=None,
                   help="run a single path (headless or UI)")
    p.add_argument("--out", type=Path, default=DEFAULT_OUT, help="folder for the CSV")
    p.add_argument("--seed", type=int, default=7, help="demo noise seed")
    p.add_argument("--screens", type=Path, default=None, help="render UI screens to PNGs and exit")
    return p.parse_args(argv)


def render_screens(out: Path, width: int, height: int) -> int:
    """Write every screen to PNG for design review (no tracker, no window)."""
    out.mkdir(parents=True, exist_ok=True)
    labels = tuple(P.LABELS[p] for p in P.PATHS)
    hints = tuple(P.HINTS[p] for p in P.PATHS)
    target = (width * 0.62, height * 0.42)
    gaze = (target[0] - 90, target[1] + 35)

    frames: dict[str, np.ndarray] = {}
    img = ui.blank(width, height)
    ui.draw_menu(img, 0, f"Gazepoint  {width}x{height}")
    frames["01-menu"] = img
    img = ui.blank(width, height)
    ui.draw_menu(img, 2, f"Gazepoint  {width}x{height}")
    frames["01b-menu-selected"] = img
    img = ui.blank(width, height)
    ui.draw_path_select(img, labels, hints, 2)
    frames["02-path-select"] = img
    img = ui.blank(width, height)
    ui.draw_instructions(img)
    frames["03-instructions"] = img
    img = ui.blank(width, height)
    ui.draw_countdown(img, 3, "Horizontal", 1, 5)
    frames["04-countdown"] = img
    img = ui.blank(width, height)
    ui.draw_rest(img, 3.2, "Vertical", 2, 5)
    frames["05-rest"] = img
    img = ui.blank(width, height)
    ui.draw_session(
        img, "Horizontal", 1, 5, 6.4, 15.0, 9.4, 103.0, target, gaze, True
    )
    frames["06-session"] = img
    img = ui.blank(width, height)
    ui.draw_summary(
        img, "pursuit_20261208-120000", 115.0, 17234, 0.973,
        r"data\pursuit\pursuit_20261208-120000.csv", False,
    )
    frames["07-summary"] = img
    img = ui.blank(width, height)
    ui.draw_error(img, "Tracker not connected", _CONNECT_HELP)
    frames["08-error"] = img

    now = time.perf_counter()
    trail = []
    for i in range(24):
        t = now - 1.3 + i * 0.055
        x = width * (0.5 + 0.20 * math.sin(i * 0.28))
        y = height * (0.5 + 0.16 * math.cos(i * 0.23))
        trail.append((t, x, y))
    img = ui.blank(width, height)
    ui.draw_gaze_test(img, trail[-1][1:], trail, 0.97, 149.0, f"Gazepoint  {width}x{height}")
    frames["09-gaze-test"] = img

    for name, frame in frames.items():
        cv2.imwrite(str(out / f"{name}.png"), frame)
    print(f"wrote {len(frames)} screens to {out}")
    return 0


# ------------------------------------------------------------------ tracker

@dataclass
class Settings:
    width: int
    height: int
    protocol: P.Protocol
    timing: Timing
    out: Path
    demo: bool


def connect_tracker(
    args: argparse.Namespace, preferred: tuple[int, int] | None = None
) -> tuple[OpenGazeClient, int, int, str]:
    """Connect, size the screen and enable the streams. Raises OpenGazeError."""
    client = OpenGazeClient(args.host, args.port)
    client.connect()
    if preferred is not None:
        width, height = int(preferred[0]), int(preferred[1])
    else:
        size = client.query_screen_size()
        if size is None:
            client.close()
            raise OpenGazeError("the tracker did not report a screen size; pass --screen-w/--screen-h")
        width, height = int(size[0]), int(size[1])
    client.set_screen(width, height)
    for cmd in _ENABLE:
        client.enable(cmd, True)
    client.enable("ENABLE_SEND_DATA", True)
    product = client.product_id() or "Gazepoint"
    return client, int(width), int(height), product


def resolve_screen(
    args: argparse.Namespace,
    client: OpenGazeClient | None,
    preferred: tuple[int, int] | None = None,
) -> tuple[int, int]:
    """Explicit size, then the physical panel, then the tracker, then 1080p.

    The window is fullscreen on this PC's primary display, so the panel's own
    size wins over whatever resolution Gazepoint was configured with: anything
    else is resampled by the window and looks soft (and rounds become ovals).
    """
    if args.screen_w and args.screen_h:
        return args.screen_w, args.screen_h
    if preferred is not None:
        return int(preferred[0]), int(preferred[1])
    if client is not None:
        size = client.query_screen_size()
        if size is not None:
            return int(size[0]), int(size[1])
    return 1920, 1080


# ------------------------------------------------------------------ clock

class ClockOffset:
    """Device TIME -> host perf_counter, from the median receipt offset."""

    def __init__(self) -> None:
        self._values: deque[float] = deque(maxlen=240)
        self._cached: float | None = None
        self._next_update = 0.0

    def add(self, device_s: float | None, now: float) -> None:
        if device_s is None:
            return
        self._values.append(now - device_s)
        if len(self._values) >= 20 and now >= self._next_update:
            self._cached = statistics.median(self._values)
            self._next_update = now + 0.25

    def host_time(self, device_s: float | None, now: float) -> float:
        if device_s is None or self._cached is None:
            return now
        return device_s + self._cached


# ------------------------------------------------------------------ session

class SessionRun:
    """Timing + logging for one run. The drawing loop calls ``update`` too."""

    def __init__(
        self,
        plan: tuple[Segment, ...],
        protocol: P.Protocol,
        width: int,
        height: int,
        logger: CsvLogger,
        t0: float,
    ) -> None:
        self.plan = plan
        self.protocol = protocol
        self.width = width
        self.height = height
        self.logger = logger
        self.t0 = t0
        self.total = total_duration(plan)
        self.stopped = False
        self.live: tuple[float, float] | None = None

    def relative(self, now: float) -> float:
        return now - self.t0

    def update(self, now: float) -> tuple[int, Segment, float]:
        return locate(self.plan, self.relative(now))

    def target(self, seg: Segment, into: float) -> tuple[float, float] | None:
        if seg.kind != "path" or seg.path is None:
            return None
        return P.target_at(seg.path, into, self.width, self.height, self.protocol)

    def ingest(self, t_host: float, gaze_x: float, gaze_y: float, valid: bool, pupil: float) -> None:
        rel = t_host - self.t0
        _, seg, into = locate(self.plan, rel)
        if seg.kind != "path" or seg.path is None:
            return
        tx, ty = P.target_at(seg.path, into, self.width, self.height, self.protocol)
        self.logger.write(Row(rel, "path", seg.path.value, tx, ty, gaze_x, gaze_y, valid, pupil))
        if valid:
            self.live = (gaze_x, gaze_y)

    @property
    def finished(self) -> bool:
        return self.stopped or self.relative(time.perf_counter()) >= self.total


# ------------------------------------------------------------------ demo

def demo_sample(
    plan: tuple[Segment, ...],
    t_abs: float,
    t0: float,
    width: int,
    height: int,
    protocol: P.Protocol,
    rng: random.Random,
) -> tuple[float, float, bool, float] | None:
    """Synthetic gaze: target delayed by 90 ms, plus noise and drop-outs."""
    lag = 0.09
    _, seg, into = locate(plan, t_abs - t0 - lag)
    if seg.kind != "path" or seg.path is None:
        return None
    tx, ty = P.target_at(seg.path, into, width, height, protocol)
    sigma = 11.0 * (height / 1080.0)
    gx = tx + rng.gauss(0.0, sigma)
    gy = ty + rng.gauss(0.0, sigma)
    valid = rng.random() > 0.02
    if not valid:
        gx, gy = tx + 260.0, ty - 180.0
    return gx, gy, valid, 3.2


def demo_test_gaze(
    now: float, width: int, height: int, rng: random.Random
) -> tuple[float, float]:
    """A slow figure-of-eight for the tracking check, with a little noise."""
    x = width * (0.5 + 0.28 * math.sin(0.55 * now))
    y = height * (0.5 + 0.22 * math.sin(0.37 * now + 1.3))
    return x + rng.gauss(0.0, 5.0), y + rng.gauss(0.0, 5.0)


# ------------------------------------------------------------------ csv

def new_logger(out: Path) -> CsvLogger:
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    return CsvLogger(out / f"pursuit_{stamp}.csv")


# ------------------------------------------------------------------ headless

def run_headless(args: argparse.Namespace, settings: Settings, client: OpenGazeClient | None) -> int:
    paths = [P.Path(args.only)] if args.only else list(P.PATHS)
    plan = build_plan(paths, settings.timing)
    logger = new_logger(settings.out)
    t0 = time.perf_counter()
    run = SessionRun(plan, settings.protocol, settings.width, settings.height, logger, t0)
    offset = ClockOffset()
    rng = random.Random(args.seed)
    rate = 150.0
    next_demo = t0
    status_t = t0

    print(
        f"pursuit trial | {'DEMO' if settings.demo else 'Gazepoint'} | "
        f"{settings.width}x{settings.height} | {len(paths)} path(s) x {settings.timing.path_s:g}s"
    )
    try:
        while not run.finished:
            now = time.perf_counter()
            if settings.demo:
                while next_demo <= now:
                    sample = demo_sample(
                        plan, next_demo, t0, settings.width, settings.height, settings.protocol, rng
                    )
                    if sample is not None:
                        run.ingest(next_demo, *sample)
                    next_demo += 1.0 / rate
            elif client is not None:
                for gp in client.drain_samples():
                    offset.add(gp.time_s, now)
                    run.ingest(
                        offset.host_time(gp.time_s, now), gp.x_px, gp.y_px, gp.valid, gp.pupil_diameter_px
                    )
            if now - status_t >= 2.0:
                status_t = now
                _, seg, into = run.update(now)
                left = max(seg.duration_s - into, 0.0)
                print(f"  {seg.label:<12} {left:5.1f}s left")
            time.sleep(0.001)
    except KeyboardInterrupt:
        run.stopped = True
    finally:
        logger.close()

    rel = min(run.relative(time.perf_counter()), run.total)
    print("=== pursuit summary ===")
    print(f"csv={logger.path}")
    print(f"duration={rel:.1f}s samples={logger.rows} valid={logger.valid_fraction * 100:.1f}%")
    return 0


# ------------------------------------------------------------------ ui

def _create_window(args: argparse.Namespace) -> None:
    cv2.namedWindow(WINDOW, cv2.WINDOW_NORMAL)
    if not args.windowed:
        cv2.setWindowProperty(WINDOW, cv2.WND_PROP_FULLSCREEN, cv2.WINDOW_FULLSCREEN)


def run_ui(args: argparse.Namespace, settings: Settings, client: OpenGazeClient | None, status: str) -> int:
    _create_window(args)
    width, height = settings.width, settings.height
    state = "gaze_test" if args.test_gaze else "menu"
    selected = 0
    path_selected = 0
    run: SessionRun | None = None
    logger: CsvLogger | None = None
    show_gaze = False
    test_trail: deque[tuple[float, float, float]] = deque(maxlen=400)
    test_valid: deque[tuple[float, bool]] = deque(maxlen=600)
    last_key = -1
    calib_text = ""
    rng = random.Random(args.seed)
    offset = ClockOffset()
    leave = False
    frames: dict[tuple, np.ndarray] = {}
    session_view: ui.SessionView | None = None
    gaze_view: ui.GazeTestView | None = None
    summary_meta: tuple | None = None
    pacer = display.Pacer(display.clamp_hz(args.fps))
    pacer.start()

    def cached(key: tuple, maker) -> np.ndarray:
        img = frames.get(key)
        if img is None:
            if len(frames) >= 12:
                frames.clear()
            img = maker()
            frames[key] = img
        return img

    paths = [P.Path(args.only)] if args.only else list(P.PATHS)
    labels = tuple(P.LABELS[p] for p in P.PATHS)
    hints = tuple(P.HINTS[p] for p in P.PATHS)

    def start(new_paths: list[P.Path]) -> None:
        nonlocal run, logger, state, show_gaze, summary_meta
        plan = build_plan(new_paths, settings.timing)
        logger = new_logger(settings.out)
        run = SessionRun(plan, settings.protocol, width, height, logger, time.perf_counter())
        show_gaze = False
        summary_meta = None
        state = "session"

    def finish(stopped: bool) -> None:
        nonlocal state, run, logger, summary_meta
        if run is None or logger is None:
            return
        run.stopped = stopped
        logger.close()
        summary_meta = (
            logger.path.stem,
            min(run.relative(time.perf_counter()), run.total),
            logger.rows,
            logger.valid_fraction,
            str(logger.path),
            stopped,
        )
        state = "summary"

    if args.autostart:
        start(paths)

    while not leave:
        now = time.perf_counter()
        key = last_key
        last_key = -1
        if key == 27 or key == ord("q"):
            if state == "session":
                finish(stopped=True)
                continue
            if state in ("instructions", "path_select", "calibration", "gaze_test"):
                state = "menu"
                continue
            if state == "summary":
                leave = True
                continue
            leave = True
            continue

        if key == ord("g") and state == "session":
            show_gaze = not show_gaze

        if state == "menu":
            if _is_up(key):
                selected = (selected - 1) % len(ui.MENU_ITEMS)
            elif _is_down(key):
                selected = (selected + 1) % len(ui.MENU_ITEMS)
            elif ord("1") <= key <= ord("6"):
                selected = key - ord("1")
                key = 13
            if key in (13, 10):
                if selected == 0:
                    start(paths)
                elif selected == 1:
                    state = "path_select"
                elif selected == 2:
                    test_trail.clear()
                    test_valid.clear()
                    state = "gaze_test"
                elif selected == 3:
                    if settings.demo or client is None:
                        calib_text = "Demo mode - there is no tracker to calibrate."
                    else:
                        calib_text = ""
                    state = "calibration"
                elif selected == 4:
                    state = "instructions"
                else:
                    leave = True

        elif state == "path_select":
            if _is_up(key):
                path_selected = (path_selected - 1) % len(P.PATHS)
            elif _is_down(key):
                path_selected = (path_selected + 1) % len(P.PATHS)
            elif ord("1") <= key <= ord("5"):
                start([P.PATHS[key - ord("1")]])
            elif key in (13, 10):
                start([P.PATHS[path_selected]])

        elif state == "instructions":
            if key in (13, 10):
                state = "menu"

        elif state == "calibration":
            if key in (13, 10):
                state = "menu"

        elif state == "summary":
            if key in (13, 10):
                state = "menu"
                run = None
                logger = None

        # calibration action runs once, outside the draw loop
        if state == "calibration" and client is not None and not settings.demo and not calib_text:
            splash = ui.blank(width, height)
            ui.draw_message(
                splash,
                "Calibration",
                "Calibrating",
                ("Follow the points shown by Gazepoint on the tracker screen.",),
                "Please wait",
            )
            cv2.imshow(WINDOW, splash)
            cv2.waitKey(300)
            cv2.destroyWindow(WINDOW)
            try:
                valid, error = client.calibrate()
                calib_text = f"{valid} valid points, average error {error:.2f}"
            except OpenGazeError as exc:
                calib_text = f"Calibration failed: {exc}"
            _create_window(args)

        # samples
        drained = client.drain_samples() if (client is not None and not settings.demo) else []
        if settings.demo and state == "gaze_test":
            gx, gy = demo_test_gaze(now, width, height, rng)
            test_trail.append((now, gx, gy))
            test_valid.append((now, True))
        elif settings.demo and run is not None and state == "session":
            sample = demo_sample(
                run.plan, now, run.t0, width, height, settings.protocol, rng
            )
            if sample is not None:
                run.ingest(now, *sample)
        elif client is not None:
            for gp in drained:
                offset.add(gp.time_s, now)
                if state == "gaze_test":
                    test_valid.append((now, gp.valid))
                    if gp.valid:
                        test_trail.append((now, gp.x_px, gp.y_px))
                if run is not None and state == "session":
                    run.ingest(
                        offset.host_time(gp.time_s, now),
                        gp.x_px,
                        gp.y_px,
                        gp.valid,
                        gp.pupil_diameter_px,
                    )

        if state == "session" and run is not None:
            if run.relative(time.perf_counter()) >= run.total:
                finish(stopped=False)

        # draw
        if state == "menu":
            frame = cached(
                ("menu", selected, status),
                lambda: ui.draw_menu(ui.blank(width, height), selected, status),
            )
        elif state == "path_select":
            frame = cached(
                ("paths", path_selected),
                lambda: ui.draw_path_select(
                    ui.blank(width, height), labels, hints, path_selected
                ),
            )
        elif state == "instructions":
            frame = cached(
                ("instructions",),
                lambda: ui.draw_instructions(ui.blank(width, height)),
            )
        elif state == "gaze_test":
            now_t = time.perf_counter()
            recent = [(t, ok) for t, ok in test_valid if now_t - t <= 2.0]
            valid_fraction = (
                sum(1 for _, ok in recent if ok) / len(recent) if recent else 0.0
            )
            rate_hz = len(recent) / 2.0 if recent else 0.0
            gaze = None
            if test_trail and now_t - test_trail[-1][0] <= 0.6:
                _, gx, gy = test_trail[-1]
                gaze = (gx, gy)
            if gaze_view is None:
                gaze_view = ui.GazeTestView(width, height, status)
            frame = gaze_view.render(
                gaze, list(test_trail), valid_fraction, rate_hz, now_t
            )
        elif state == "calibration":
            if calib_text.startswith("Calibration failed"):
                frame = cached(
                    ("calib-error", calib_text),
                    lambda: ui.draw_message(
                        ui.blank(width, height),
                        "Calibration",
                        "Calibration failed",
                        (calib_text.split(": ", 1)[-1],),
                        "Enter back to the menu",
                    ),
                )
            elif calib_text:
                frame = cached(
                    ("calib-ok", calib_text),
                    lambda: ui.draw_message(
                        ui.blank(width, height),
                        "Calibration",
                        "Tracker calibrated",
                        (calib_text,),
                        "Enter back to the menu",
                    ),
                )
            else:
                frame = cached(
                    ("calib-run",),
                    lambda: ui.draw_message(
                        ui.blank(width, height),
                        "Calibration",
                        "Calibrating",
                        ("Follow the points on the tracker screen.",),
                        "Please wait",
                    ),
                )
        elif state == "summary" and summary_meta is not None:
            frame = cached(
                ("summary", summary_meta),
                lambda: ui.draw_summary(ui.blank(width, height), *summary_meta),
            )
        elif state == "session" and run is not None:
            idx, seg, into = run.update(time.perf_counter())
            path_total = sum(1 for s in run.plan if s.kind == "path")
            path_index = sum(1 for s in run.plan[:idx] if s.kind == "path") + 1
            if seg.kind == "path":
                key = (width, height, seg.label, path_index, path_total)
                if session_view is None or session_view.key != key:
                    session_view = ui.SessionView(
                        width, height, seg.label, path_index, path_total
                    )
                frame = session_view.render(
                    into,
                    seg.duration_s,
                    run.relative(time.perf_counter()),
                    run.total,
                    run.target(seg, into),
                    run.live,
                    show_gaze,
                )
            elif seg.kind == "countdown":
                n = max(int(round(seg.duration_s - into)), 1)
                frame = cached(
                    ("countdown", n, seg.label, path_index, path_total),
                    lambda n=n: ui.draw_countdown(
                        ui.blank(width, height), n, seg.label, path_index, path_total
                    ),
                )
            else:
                next_label = next(
                    (s.label for s in run.plan[idx + 1:] if s.kind == "path"), ""
                )
                seconds = max(int(round(seg.duration_s - into)), 0)
                frame = cached(
                    ("rest", seconds, next_label, path_index, path_total),
                    lambda seconds=seconds: ui.draw_rest(
                        ui.blank(width, height),
                        seconds,
                        next_label,
                        path_index,
                        path_total,
                    ),
                )
        else:
            frame = ui.blank(width, height)

        cv2.imshow(WINDOW, frame)
        raw = cv2.pollKey()
        if raw == -1:
            last_key = -1
        elif raw in _KEY_UP or raw in _KEY_DOWN:
            last_key = raw
        else:
            last_key = raw & 0xFF
        sleep_s = pacer.remaining(time.perf_counter())
        if sleep_s > 0.0:
            time.sleep(sleep_s)
        if cv2.getWindowProperty(WINDOW, cv2.WND_PROP_VISIBLE) < 1:
            leave = True

    if logger is not None and state == "session":
        logger.close()
    cv2.destroyAllWindows()
    return 0


# ------------------------------------------------------------------ main

def main(argv: list[str] | None = None) -> int:
    display.enable_dpi_awareness()
    args = parse_args(argv)
    if args.screens is not None:
        width, height = args.screen_w or 1920, args.screen_h or 1080
        return render_screens(args.screens, width, height)
    timing = Timing(path_s=max(args.duration, 1.0))
    protocol = P.Protocol().scaled(args.speed)
    native = display.screen_size()
    preferred = (
        (args.screen_w, args.screen_h) if (args.screen_w and args.screen_h) else native
    )
    client: OpenGazeClient | None = None
    width, height = resolve_screen(args, None, preferred)
    status = "Demo mode"

    if not args.demo:
        try:
            client, width, height, product = connect_tracker(args, preferred)
            status = f"{product}  {width}x{height}"
        except OpenGazeError as exc:
            if args.headless:
                for line in _CONNECT_HELP:
                    print(line)
                print(f"({args.host}:{args.port}) {exc}")
                return 2
            # UI error screen
            settings = Settings(width, height, protocol, timing, args.out, args.demo)
            _create_window(args)
            while True:
                img = ui.blank(width, height)
                ui.draw_error(img, "Tracker not connected", _CONNECT_HELP)
                cv2.imshow(WINDOW, img)
                if (cv2.waitKey(1) & 0xFF) in (13, 10, 27):
                    break
                if cv2.getWindowProperty(WINDOW, cv2.WND_PROP_VISIBLE) < 1:
                    break
            cv2.destroyAllWindows()
            return 2

    settings = Settings(width, height, protocol, timing, args.out, args.demo)
    if args.headless:
        return run_headless(args, settings, client)
    try:
        return run_ui(args, settings, client, status)
    finally:
        if client is not None:
            client.close()


if __name__ == "__main__":
    raise SystemExit(main())

