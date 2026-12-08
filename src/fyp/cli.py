"""fyp: one-word entry point for the eye-tracking copy-task rig.

Subcommands wrap the long invocations:

    fyp calibrate          # Gazepoint on-device calibration
    fyp gaze               # Gazepoint gaze stream (research tracker)
    fyp webcam             # webcam head-pose/gaze stream
    fyp both               # webcam head pose + Gazepoint gaze concurrently
    fyp pursuit            # moving-target oculomotor trial (Gazepoint)
    fyp smoke              # both sensors, 8 s, headless
    fyp test               # offline test suite

Aliases: cal, g, w, b, p, s, t.

Children run on the current interpreter (``python -m ...``) from the repo
root, so concurrent processes never race on uv's package reinstall and
relative data paths resolve consistently.
"""

from __future__ import annotations

import argparse
import subprocess
import sys
import time
from pathlib import Path

from fyp.pursuit.paths import PATHS

_ROOT = Path(__file__).resolve().parents[2]
_DEFAULT_CALIBRATION = _ROOT / "data" / "calibration.json"
_ALIASES = {
    "cal": "calibrate",
    "g": "gaze",
    "w": "webcam",
    "b": "both",
    "s": "smoke",
    "t": "test",
    "p": "pursuit",
}


def _abs(path: Path | None) -> str | None:
    if path is None:
        return None
    return str(path if path.is_absolute() else Path.cwd() / path)


def _run(cmd: list[str]) -> int:
    print("+", " ".join(cmd), flush=True)
    return subprocess.call(cmd, cwd=_ROOT)


def _calibrate_cmd(args: argparse.Namespace) -> list[str]:
    return [
        sys.executable,
        "-m",
        "fyp.gazepoint.cli",
        "--host",
        args.host,
        "--port",
        str(args.port),
        "--area",
        args.area,
        "--text-width",
        str(args.text_width),
        "--calibrate",
    ]


def _gazepoint_cmd(args: argparse.Namespace, *, with_stimulus: bool) -> list[str]:
    cmd = [
        sys.executable,
        "-m",
        "fyp.gazepoint.cli",
        "--host",
        args.host,
        "--port",
        str(args.port),
        "--rate",
        str(args.rate),
        "--text-width",
        str(args.text_width),
    ]
    if args.smooth is not None:
        cmd += ["--smooth", str(args.smooth)]
    cmd += ["--word-dwell-ms", str(args.word_dwell_ms)]
    if getattr(args, "font_scale", 0.0) > 0:
        cmd += ["--font-scale", str(args.font_scale)]
    cmd += ["--line-spacing", str(getattr(args, "line_spacing", 2.2))]
    if getattr(args, "word_margin", 0.0) > 0:
        cmd += ["--word-margin", str(args.word_margin)]
    if getattr(args, "row_lock", True) is False:
        cmd += ["--no-row-lock"]
    stimulus = _abs(args.stimulus) if with_stimulus else None
    if stimulus:
        cmd += ["--stimulus", stimulus]
    if args.duration:
        cmd += ["--duration", str(args.duration)]
    if args.headless:
        cmd += ["--headless"]
    return cmd


def _webcam_cmd(
    args: argparse.Namespace, *, headless: bool, with_stimulus: bool
) -> list[str]:
    cmd = [sys.executable, "-m", "fyp.webcam.cli"]
    calibration = _abs(args.calibration)
    if calibration is None and not args.no_calibration and _DEFAULT_CALIBRATION.exists():
        calibration = str(_DEFAULT_CALIBRATION)
    if calibration:
        cmd += ["--calibration", calibration]
    stimulus = _abs(args.stimulus) if with_stimulus else None
    if stimulus:
        cmd += ["--stimulus", stimulus]
    if args.duration:
        cmd += ["--duration", str(args.duration)]
    if headless:
        cmd += ["--headless"]
    if args.smooth is not None:
        cmd += ["--smooth", str(args.smooth)]
    if getattr(args, "font_scale", 0.0) > 0:
        cmd += ["--font-scale", str(args.font_scale)]
    cmd += ["--line-spacing", str(getattr(args, "line_spacing", 2.2))]
    if getattr(args, "word_margin", 0.0) > 0:
        cmd += ["--word-margin", str(args.word_margin)]
    if getattr(args, "row_lock", True) is False:
        cmd += ["--no-row-lock"]
    return cmd


def _pursuit_cmd(args: argparse.Namespace) -> list[str]:
    cmd = [
        sys.executable,
        "-m",
        "fyp.pursuit.app",
        "--host",
        args.host,
        "--port",
        str(args.port),
        "--duration",
        str(args.duration),
        "--speed",
        str(args.speed),
    ]
    if args.screen_w:
        cmd += ["--screen-w", str(args.screen_w)]
    if args.screen_h:
        cmd += ["--screen-h", str(args.screen_h)]
    if args.demo:
        cmd += ["--demo"]
    if args.headless:
        cmd += ["--headless"]
    if args.windowed:
        cmd += ["--windowed"]
    if args.autostart:
        cmd += ["--autostart"]
    if args.test_gaze:
        cmd += ["--test-gaze"]
    if args.only:
        cmd += ["--only", args.only]
    if args.out:
        cmd += ["--out", _abs(args.out)]
    return cmd


def _run_both(args: argparse.Namespace) -> int:
    webcam = _webcam_cmd(args, headless=True, with_stimulus=False)
    gaze = _gazepoint_cmd(args, with_stimulus=not args.headless)
    print("+", " ".join(webcam), flush=True)
    print("+", " ".join(gaze), flush=True)
    procs = [subprocess.Popen(webcam, cwd=_ROOT), subprocess.Popen(gaze, cwd=_ROOT)]
    try:
        while True:
            codes = [proc.poll() for proc in procs]
            if all(code is not None for code in codes):
                return max(code for code in codes if code is not None)
            time.sleep(0.2)
    except KeyboardInterrupt:
        for proc in procs:
            if proc.poll() is None:
                proc.terminate()
        deadline = time.monotonic() + 10.0
        for proc in procs:
            try:
                proc.wait(timeout=max(deadline - time.monotonic(), 0.1))
            except subprocess.TimeoutExpired:
                proc.kill()
        return 130


def _smoke_args() -> argparse.Namespace:
    return argparse.Namespace(
        duration=8.0,
        stimulus=None,
        headless=True,
        calibration=None,
        no_calibration=False,
        smooth=None,
        word_dwell_ms=120.0,
        host="127.0.0.1",
        port=4242,
        rate=150.0,
        text_width=0,
        font_scale=0.0,
        line_spacing=2.2,
        word_margin=0.0,
        row_lock=True,
    )


def _add_webcam_options(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--duration", type=float, default=0.0, help="seconds; 0 = until Ctrl-C")
    parser.add_argument("--stimulus", type=Path, default=None, help="paragraph text file")
    parser.add_argument("--headless", action="store_true", help="no preview windows")
    parser.add_argument("--calibration", type=Path, default=None, help="webcam calibration JSON")
    parser.add_argument("--no-calibration", action="store_true", help="ignore data/calibration.json")
    parser.add_argument("--smooth", type=float, default=None, help="webcam gaze EMA alpha (0..1)")
    parser.add_argument(
        "--font-scale", type=float, default=0.0, help="stimulus font scale (0 = auto)"
    )
    parser.add_argument(
        "--line-spacing", type=float, default=2.2, help="stimulus line spacing multiplier"
    )
    parser.add_argument(
        "--word-margin", type=float, default=0.0, help="word hit margin px (0 = auto)"
    )
    parser.add_argument(
        "--row-lock",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="lock word matching to the current reading row",
    )


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="fyp",
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    sub = parser.add_subparsers(dest="action", required=True)

    cal = sub.add_parser("calibrate", aliases=["cal"], help="Gazepoint on-device calibration")
    cal.add_argument("--host", default="127.0.0.1")
    cal.add_argument("--port", type=int, default=4242)
    cal.add_argument(
        "--area",
        choices=("text", "full"),
        default="full",
        help="calibration grid area (default full screen)",
    )
    cal.add_argument(
        "--text-width", type=int, default=0, help="text column width px (0 = 82 percent of screen)"
    )

    gaze = sub.add_parser("gaze", aliases=["g"], help="Gazepoint gaze stream (research tracker)")
    gaze.add_argument("--duration", type=float, default=0.0, help="seconds; 0 = until Ctrl-C")
    gaze.add_argument("--stimulus", type=Path, default=None, help="paragraph text file")
    gaze.add_argument("--headless", action="store_true", help="no preview window")
    gaze.add_argument("--host", default="127.0.0.1")
    gaze.add_argument("--port", type=int, default=4242)
    gaze.add_argument("--rate", type=float, default=150.0, help="LSL nominal rate (GP3 HD = 150)")
    gaze.add_argument(
        "--text-width", type=int, default=0, help="text column width px (0 = 82 percent of screen)"
    )
    gaze.add_argument(
        "--font-scale", type=float, default=0.0, help="stimulus font scale (0 = auto)"
    )
    gaze.add_argument(
        "--line-spacing", type=float, default=2.2, help="stimulus line spacing multiplier"
    )
    gaze.add_argument(
        "--word-margin", type=float, default=0.0, help="word hit margin px (0 = auto)"
    )
    gaze.add_argument(
        "--row-lock",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="lock word matching to the current reading row",
    )
    gaze.add_argument(
        "--smooth",
        type=float,
        default=None,
        help="Gazepoint preview smoothing 0..1 (lower = smoother)",
    )
    gaze.add_argument(
        "--word-dwell-ms",
        type=float,
        default=120.0,
        help="Gazepoint word highlight dwell ms",
    )

    cam = sub.add_parser("webcam", aliases=["w"], help="webcam head-pose/gaze stream")
    _add_webcam_options(cam)

    both = sub.add_parser(
        "both", aliases=["b"], help="webcam head pose + Gazepoint gaze concurrently"
    )
    _add_webcam_options(both)
    both.add_argument("--host", default="127.0.0.1")
    both.add_argument("--port", type=int, default=4242)
    both.add_argument("--rate", type=float, default=150.0)
    both.add_argument(
        "--text-width", type=int, default=0, help="text column width px (0 = 82 percent of screen)"
    )
    both.add_argument(
        "--word-dwell-ms",
        type=float,
        default=120.0,
        help="Gazepoint word highlight dwell ms",
    )

    sub.add_parser("smoke", aliases=["s"], help="both sensors, 8 s, headless")
    sub.add_parser("test", aliases=["t"], help="run the offline test suite")

    purs = sub.add_parser(
        "pursuit", aliases=["p"], help="moving-target oculomotor trial (Gazepoint)"
    )
    purs.add_argument("--host", default="127.0.0.1")
    purs.add_argument("--port", type=int, default=4242)
    purs.add_argument("--screen-w", type=int, default=0)
    purs.add_argument("--screen-h", type=int, default=0)
    purs.add_argument("--demo", action="store_true", help="synthetic gaze, no tracker")
    purs.add_argument("--headless", action="store_true", help="no window; run one session")
    purs.add_argument("--windowed", action="store_true", help="window instead of fullscreen")
    purs.add_argument("--autostart", action="store_true", help="skip the menu and start")
    purs.add_argument("--test-gaze", action="store_true", help="open the tracking check screen")
    purs.add_argument("--duration", type=float, default=15.0, help="seconds per path")
    purs.add_argument("--speed", type=float, default=1.0, help="target speed multiplier")
    purs.add_argument(
        "--only", choices=[p.value for p in PATHS], default=None, help="run one path only"
    )
    purs.add_argument("--out", type=Path, default=None, help="folder for the CSV")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    action = _ALIASES.get(args.action, args.action)
    if action == "calibrate":
        return _run(_calibrate_cmd(args))
    if action == "gaze":
        return _run(_gazepoint_cmd(args, with_stimulus=True))
    if action == "webcam":
        return _run(_webcam_cmd(args, headless=args.headless, with_stimulus=True))
    if action == "both":
        return _run_both(args)
    if action == "pursuit":
        return _run(_pursuit_cmd(args))
    if action == "smoke":
        return _run_both(_smoke_args())
    return _run([sys.executable, "-m", "pytest", "-q"])


if __name__ == "__main__":
    raise SystemExit(main())
