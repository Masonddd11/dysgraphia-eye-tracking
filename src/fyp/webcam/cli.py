"""fyp-webcam CLI: capture -> FaceMesh -> gaze/head-pose/switch events -> LSL.

Modes:
- default: live session. Preview windows unless --headless; ESC or --duration ends.
- --calibrate: interactive 9-point screen-gaze calibration, saved to --out.
"""

from __future__ import annotations

import argparse
import time
from pathlib import Path

import cv2
import numpy as np

from fyp.screen import resolve_screen_size
from fyp.smoothing import OneEuroPoint
from fyp.webcam.gaze import Calibration, fit_calibration, gaze_error_px, map_gaze
from fyp.webcam.landmarks import FaceTracker
from fyp.webcam.lsl import WebcamOutlets
from fyp.webcam.rowlock import RowLock
from fyp.webcam.stimulus import (
    auto_font_scale,
    auto_thickness,
    auto_word_margins,
    layout_paragraph,
    render_paragraph,
    word_at,
)
from fyp.webcam.switching import MONITOR, SwitchConfig, SwitchDetector

_CAMERA_HELP = (
    "ERROR: camera did not open. On macOS grant Camera permission to the app "
    "running this command (System Settings -> Privacy & Security -> Camera, "
    "e.g. Terminal/iTerm), then rerun."
)

# Calibration points sit near the display edges so the fitted gaze map covers
# the whole screen, not just a central column.  The reading stimulus uses most
# of the width but keeps a small margin so glyphs do not touch the bezel.
CALIBRATION_FRACS = (0.08, 0.50, 0.92)
STIMULUS_WIDTH_FRACTION = 0.86


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(prog="fyp-webcam", description=__doc__)
    p.add_argument("--index", type=int, default=0, help="camera index (default 0)")
    p.add_argument("--width", type=int, default=1280)
    p.add_argument("--height", type=int, default=720)
    p.add_argument("--duration", type=float, default=0.0, help="seconds; 0 = until ESC/Ctrl-C")
    p.add_argument("--headless", action="store_true", help="no preview windows, stats to stdout")
    p.add_argument("--calibration", type=Path, default=None, help="calibration JSON to load")
    p.add_argument("--stimulus", type=Path, default=None, help="text file with the paragraph to display")
    p.add_argument(
        "--font-scale",
        type=float,
        default=0.0,
        help="stimulus font scale (0 = auto from screen height)",
    )
    p.add_argument(
        "--line-spacing",
        type=float,
        default=2.2,
        help="stimulus line spacing multiplier",
    )
    p.add_argument(
        "--word-margin",
        type=float,
        default=0.0,
        help="word hit margin px (0 = auto from font/line size)",
    )
    p.add_argument(
        "--row-lock",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="lock word matching to the current reading row",
    )
    p.add_argument("--smooth", type=float, default=0.35, help="gaze EMA alpha (0..1, higher=faster)")
    p.add_argument("--calibrate", action="store_true", help="run 9-point calibration and exit")
    p.add_argument(
        "--validate",
        action="store_true",
        help="measure held-out gaze accuracy on 5 points (needs --calibration)",
    )
    p.add_argument(
        "--calibration-seconds",
        type=float,
        default=4.5,
        help="seconds per calibration point (0.7s settle, rest collects samples)",
    )
    p.add_argument("--out", type=Path, default=Path("data/calibration.json"))
    p.add_argument("--screen-w", type=int, default=0, help="display width px (0 = detect)")
    p.add_argument("--screen-h", type=int, default=0, help="display height px (0 = detect)")
    p.add_argument("--enter-deg", type=float, default=18.0)
    p.add_argument("--exit-deg", type=float, default=12.0)
    p.add_argument("--dwell-ms", type=float, default=200.0)
    return p.parse_args()


def open_camera(args: argparse.Namespace) -> cv2.VideoCapture:
    cap = cv2.VideoCapture(args.index)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, args.width)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, args.height)
    return cap


def run_session(args: argparse.Namespace) -> int:
    cap = open_camera(args)
    if not cap.isOpened():
        print(_CAMERA_HELP)
        return 2
    tracker, outlets = FaceTracker(), WebcamOutlets()
    detector = SwitchDetector(SwitchConfig(args.enter_deg, args.exit_deg, args.dwell_ms))
    cal: Calibration | None = None
    if args.calibration:
        cal = Calibration.from_json(args.calibration.read_text())
        print(f"loaded calibration screen={cal.screen} from {args.calibration}")
        detected = resolve_screen_size(0, 0)
        if abs(cal.screen[0] - detected[0]) > 1 or abs(cal.screen[1] - detected[1]) > 1:
            print(
                f"WARNING: calibration was captured for {cal.screen[0]:.0f}x"
                f"{cal.screen[1]:.0f}, but this display is {detected[0]:.0f}x"
                f"{detected[1]:.0f}. Recalibrate on this display for accurate word gaze."
            )

    screen = (
        cal.screen
        if cal is not None
        else resolve_screen_size(args.screen_w, args.screen_h)
    )
    layout = None
    row_lock: RowLock | None = None
    word_x_tol = word_y_tol = 0.0
    font, font_scale, thickness = cv2.FONT_HERSHEY_SIMPLEX, 0.0, 2
    if args.stimulus is not None:
        # Scale from the screen height, and use most of the width so the
        # passage reads as a full-screen stimulus on a 1080p laptop.
        font_scale = (
            args.font_scale if args.font_scale > 0 else auto_font_scale(screen[1])
        )
        thickness = auto_thickness(font_scale)
        column = int(screen[0] * STIMULUS_WIDTH_FRACTION)
        margin_x = max(0, (int(screen[0]) - column) // 2)
        layout = layout_paragraph(
            args.stimulus.read_text(),
            font,
            font_scale,
            thickness,
            int(screen[0]),
            margin_x,
            line_spacing=args.line_spacing,
            top_px=0,
        )
        if layout.boxes:
            block_top = min(b.y for b in layout.boxes)
            block_bottom = max(b.y + b.h for b in layout.boxes)
            block_h = block_bottom - block_top
            if block_h > screen[1] * 0.88:
                print(
                    "WARNING: the passage is taller than the display; "
                    "lower --font-scale or --line-spacing."
                )
            top = max(int(screen[1] * 0.06), int((screen[1] - block_h) / 2))
            shift = int(top - block_top)
            for box in layout.boxes:
                box.y += shift
        if args.word_margin > 0:
            word_x_tol = word_y_tol = float(args.word_margin)
        else:
            word_x_tol, word_y_tol = auto_word_margins(font_scale, layout.line_height)
        if args.row_lock:
            row_lock = RowLock(
                release_px=max(12.0, layout.line_height * 0.35),
                release_s=0.12,
                switch_margin_px=max(2.0, layout.line_height * 0.08),
            )
        n_lines = 1 + (layout.boxes[-1].line if layout.boxes else 0)
        print(
            f"stimulus: {len(layout.boxes)} words / {n_lines} lines from {args.stimulus} "
            f"(screen {screen[0]:.0f}x{screen[1]:.0f}, column {column}px, "
            f"word margin {word_x_tol:.0f}/{word_y_tol:.0f}px, "
            f"row lock {'on' if row_lock else 'off'})"
        )
        if not args.headless:
            cv2.namedWindow("stimulus", cv2.WINDOW_NORMAL)
            cv2.setWindowProperty("stimulus", cv2.WND_PROP_FULLSCREEN, cv2.WINDOW_FULLSCREEN)

    def resolve_word(gaze: np.ndarray, now_s: float) -> int:
        if layout is None:
            return -1
        boxes = layout.boxes
        if row_lock is not None:
            line = row_lock.update(float(gaze[1]), boxes, now_s)
            boxes = [box for box in boxes if box.line == line]
        return word_at(
            gaze,
            boxes,
            x_tolerance_px=word_x_tol,
            y_tolerance_px=word_y_tol,
        )

    frames = face_frames = blink_frames = 0
    pitches: list[float] = []
    lags: list[float] = []
    seen_events, read_fails = 0, 0
    gaze_smooth: np.ndarray | None = None
    last_valid_ts, current_word = 0.0, -1
    smooth = min(max(args.smooth, 0.0), 1.0)
    smoother = OneEuroPoint(min_cutoff=0.3 + 2.7 * smooth)
    t0, last_line = time.perf_counter(), 0.0

    print("streaming (Ctrl-C or ESC to stop)...")
    try:
        while True:
            ok, frame = cap.read()
            ts = time.perf_counter()
            if not ok:
                read_fails += 1
                if read_fails > 30:
                    print("ERROR: camera stopped delivering frames.")
                    break
                continue
            read_fails = 0
            frame = cv2.flip(frame, 1)
            r = tracker.process(frame, ts)
            frames += 1

            if r.ok:
                face_frames += 1
                blink_frames += int(r.blink)
                pitches.append(r.pitch_down_deg)
                outlets.push_head(r.pitch_down_deg, r.yaw_deg, r.roll_deg)
                if cal is not None and not r.blink:
                    raw = map_gaze(cal.coeffs, r.features, cal.screen)
                    if gaze_smooth is None or ts - last_valid_ts > 0.5:
                        smoother.reset()
                    gaze_smooth = np.array(smoother(float(raw[0]), float(raw[1]), ts))
                    last_valid_ts = ts
                    outlets.push_gaze(float(raw[0]), float(raw[1]), 1.0, 0.0)
                    if layout is not None:
                        widx = resolve_word(gaze_smooth, ts)
                        outlets.push_word(widx)
                        if widx != current_word and widx >= 0:
                            print(f"word {widx} '{layout.boxes[widx].text}' t={ts - t0:6.2f}s")
                        current_word = widx
                else:
                    outlets.push_gaze(-1.0, -1.0, 0.0, float(r.blink))
                    gaze_smooth = None
                    if layout is not None:
                        outlets.push_word(-1)
                detector.update(r.pitch_down_deg, (ts - t0) * 1000.0)
                for t_ms, state in detector.events[seen_events:]:
                    outlets.push_event(state)
                    name = "MONITOR" if state == MONITOR else "PAPER"
                    print(f"switch t={t_ms / 1000.0:6.2f}s -> {name}")
                seen_events = len(detector.events)
            else:
                outlets.push_gaze(-1.0, -1.0, 0.0, 0.0)
                gaze_smooth = None
                if layout is not None:
                    outlets.push_word(-1)

            lags.append((time.perf_counter() - ts) * 1000.0)

            if not args.headless:
                state_name = "MONITOR" if detector.state == MONITOR else "PAPER"
                rx, ry, lx, ly = r.iris_px
                for cx, cy in ((rx, ry), (lx, ly)):
                    if r.ok:
                        cv2.circle(frame, (int(cx), int(cy)), 4, (0, 255, 0), -1)
                hud = [
                    f"face={'ok' if r.ok else 'LOST'} EAR={r.ear:.2f}"
                    f"{' BLINK' if r.blink else ''}",
                    f"pitch(down+)={r.pitch_down_deg:+6.1f} yaw={r.yaw_deg:+6.1f}"
                    f" roll={r.roll_deg:+6.1f}",
                    f"state={state_name}  hz={frames / max(ts - t0, 1e-9):.1f}  ESC quit",
                ]
                for i, line in enumerate(hud):
                    cv2.putText(frame, line, (10, 24 + 22 * i), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 255, 255), 1)
                if layout is not None:
                    canvas = render_paragraph(
                        (int(screen[0]), int(screen[1])), layout, font, font_scale, thickness,
                        highlight=current_word,
                    )
                    if gaze_smooth is not None:
                        gx, gy = int(gaze_smooth[0]), int(gaze_smooth[1])
                        cv2.circle(canvas, (gx, gy), 12, (0, 0, 255), 2)
                        cv2.circle(canvas, (gx, gy), 2, (0, 0, 255), -1)
                    cv2.imshow("stimulus", canvas)
                elif cal is not None and r.ok and not r.blink:
                    g = map_gaze(cal.coeffs, r.features, cal.screen)
                    scale = 480.0 / cal.screen[0]
                    gx, gy = int(g[0] * scale), int(g[1] * scale)
                    canvas = np.zeros((int(cal.screen[1] * scale), 480, 3), dtype=np.uint8)
                    cv2.circle(canvas, (gx, gy), 8, (0, 255, 0), -1)
                    cv2.imshow("gaze (screen space)", canvas)
                cv2.imshow("fyp-webcam", frame)
                if (cv2.waitKey(1) & 0xFF) == 27:
                    break
            elif ts - last_line >= 1.0:
                last_line = ts
                pseg = pitches[-45:] or [0.0]
                print(
                    f"t={ts - t0:5.1f}s frames={frames} face={100 * face_frames / frames:.0f}%"
                    f" pitch[avg {np.mean(pseg):+.1f} min {np.min(pseg):+.1f} max {np.max(pseg):+.1f}]"
                    f" state={'MONITOR' if detector.state == MONITOR else 'PAPER'}"
                    + (f" word={current_word}" if layout is not None else "")
                    + f" lag={np.mean(lags[-45:]):.1f}ms"
                )

            if args.duration > 0 and (ts - t0) >= args.duration:
                break
    except KeyboardInterrupt:
        print("interrupted.")
    finally:
        tracker.close()
        cap.release()
        if not args.headless:
            cv2.destroyAllWindows()

    elapsed = max(time.perf_counter() - t0, 1e-9)
    print("=== webcam module summary ===")
    print(
        f"duration={elapsed:.1f}s frames={frames} ({frames / elapsed:.1f} Hz)"
        f" face={100 * face_frames / max(frames, 1):.0f}% blinks={blink_frames}"
    )
    if pitches:
        print(
            f"pitch_down_deg: mean {np.mean(pitches):+.1f} min {np.min(pitches):+.1f}"
            f" max {np.max(pitches):+.1f}"
        )
    print(f"switch events: {len(detector.events)}")
    for t_ms, state in detector.events:
        print(f"  t={t_ms / 1000.0:6.2f}s -> {'MONITOR' if state == MONITOR else 'PAPER'}")
    print(f"mean pipeline lag: {np.mean(lags):.1f} ms (capture->after-LSL-push)")
    if frames and face_frames == 0:
        print("WARNING: no face detected in any frame (lighting, no subject, or camera permission).")
    return 0


def camera_inset_rect(screen_wh: tuple[int, int]) -> tuple[int, int, int, int]:
    """Camera-inset rect on the calibration canvas, placed in the bottom-row
    gap between the left and centre dots (the widest dot-free rectangle)."""
    w, h = screen_wh
    inset_w = min(320, int(0.4 * w) - 80)
    inset_w = max(inset_w, 1)
    inset_h = inset_w * 9 // 16
    gap_mid = int((CALIBRATION_FRACS[0] + CALIBRATION_FRACS[1]) / 2 * w)
    x = max(0, gap_mid - inset_w // 2)
    y = max(0, h - inset_h - 10)
    return x, y, inset_w, inset_h


def run_calibration(args: argparse.Namespace) -> int:
    cap = open_camera(args)
    if not cap.isOpened():
        print(_CAMERA_HELP)
        return 2
    tracker = FaceTracker()
    screen = resolve_screen_size(args.screen_w, args.screen_h)
    fracs = CALIBRATION_FRACS
    targets = [(fx * screen[0], fy * screen[1]) for fy in fracs for fx in fracs]
    dot_radius = max(12, int(min(screen) * 0.02))
    print(
        f"calibration canvas: {screen[0]:.0f}x{screen[1]:.0f} px; "
        f"dots at {', '.join(f'{100 * f:.0f}%' for f in fracs)}"
    )
    samples: list[tuple[np.ndarray, np.ndarray]] = []
    print("9-point calibration: look at each dot. Do not move your head, only your eyes.")
    cv2.namedWindow("calibration", cv2.WINDOW_NORMAL)
    cv2.setWindowProperty("calibration", cv2.WND_PROP_FULLSCREEN, cv2.WINDOW_FULLSCREEN)
    try:
        for idx, (tx, ty) in enumerate(targets):
            collected: list[np.ndarray] = []
            t_start = time.perf_counter()
            while (dwell := time.perf_counter() - t_start) < args.calibration_seconds:
                ok, frame = cap.read()
                if not ok:
                    continue
                frame = cv2.flip(frame, 1)
                r = tracker.process(frame, time.perf_counter())
                canvas = np.zeros((int(screen[1]), int(screen[0]), 3), dtype=np.uint8)
                cv2.circle(canvas, (int(tx), int(ty)), dot_radius, (0, 255, 0), -1)
                cv2.circle(
                    canvas,
                    (int(tx), int(ty)),
                    dot_radius + max(6, dot_radius // 2),
                    (0, 120, 0),
                    2,
                )
                ix, iy, iw, ih = camera_inset_rect((int(screen[0]), int(screen[1])))
                canvas[iy : iy + ih, ix : ix + iw] = cv2.resize(frame, (iw, ih))
                remaining = max(args.calibration_seconds - dwell, 0.0)
                instruction = (
                    f"point {idx + 1}/9 - look at the dot - "
                    f"next in {remaining:.1f}s (SPACE to skip)"
                )
                (tw, th), _ = cv2.getTextSize(
                    instruction, cv2.FONT_HERSHEY_SIMPLEX, 0.8, 2
                )
                cv2.putText(
                    canvas,
                    instruction,
                    (max(10, (int(screen[0]) - tw) // 2), max(30, th + 12)),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.8,
                    (255, 255, 255),
                    2,
                )
                cv2.imshow("calibration", canvas)
                key = cv2.waitKey(1) & 0xFF
                if key == 27:
                    return 2
                if key == 32 and dwell > 0.7:
                    break
                if dwell > 0.7 and r.ok and not r.blink:
                    collected.append(r.features)
            if len(collected) >= 4:
                mean_f = np.mean(collected, axis=0)
                samples.append((mean_f, np.array([tx, ty])))
                print(f"point {idx + 1}/9 ok ({len(collected)} samples)")
            else:
                print(f"point {idx + 1}/9 SKIPPED (face lost)")
    except KeyboardInterrupt:
        print("interrupted.")
        return 2
    finally:
        tracker.close()
        cap.release()
        cv2.destroyAllWindows()

    if len(samples) < 7:
        print(f"ERROR: only {len(samples)} valid points; need >= 7. Retry in better light.")
        return 2
    coeffs = fit_calibration(samples)
    rmse = float(np.sqrt(np.mean([np.sum((map_gaze(coeffs, f, screen) - t) ** 2) for f, t in samples])))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(Calibration(coeffs, screen).to_json())
    print(f"calibration saved to {args.out} | fit RMSE {rmse:.0f} px over {len(samples)} points")
    return 0


def run_validation(args: argparse.Namespace) -> int:
    """5 held-out points (off the 3x3 calibration grid) -> error in px."""
    cal = Calibration.from_json(args.calibration.read_text())
    cap = open_camera(args)
    if not cap.isOpened():
        print(_CAMERA_HELP)
        return 2
    tracker = FaceTracker()
    w, h = int(cal.screen[0]), int(cal.screen[1])
    points = [(0.3, 0.3), (0.7, 0.3), (0.5, 0.5), (0.3, 0.7), (0.7, 0.7)]
    print(f"validating {args.calibration} on 5 held-out points; look at each dot")
    cv2.namedWindow("validation", cv2.WINDOW_NORMAL)
    cv2.setWindowProperty("validation", cv2.WND_PROP_FULLSCREEN, cv2.WINDOW_FULLSCREEN)
    errors: list[float] = []
    try:
        for idx, (fx, fy) in enumerate(points):
            tx, ty = fx * w, fy * h
            gazes: list[np.ndarray] = []
            t_start = time.perf_counter()
            while (dwell := time.perf_counter() - t_start) < 3.0:
                ok, frame = cap.read()
                if not ok:
                    continue
                frame = cv2.flip(frame, 1)
                r = tracker.process(frame, time.perf_counter())
                canvas = np.zeros((h, w, 3), dtype=np.uint8)
                cv2.circle(canvas, (int(tx), int(ty)), 18, (0, 255, 0), -1)
                inset_w = min(240, int(0.15 * w))
                inset_h = inset_w * 9 // 16
                canvas[10 : 10 + inset_h, w - inset_w - 10 : w - 10] = cv2.resize(frame, (inset_w, inset_h))
                cv2.putText(
                    canvas,
                    f"point {idx + 1}/5 - next in {max(3.0 - dwell, 0.0):.1f}s",
                    (int(0.35 * w), 40),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.8,
                    (255, 255, 255),
                    2,
                )
                if r.ok and not r.blink:
                    g = map_gaze(cal.coeffs, r.features, cal.screen)
                    if dwell > 0.7:
                        gazes.append(g)
                    cv2.circle(canvas, (int(g[0]), int(g[1])), 8, (0, 0, 255), 2)
                cv2.imshow("validation", canvas)
                if (cv2.waitKey(1) & 0xFF) == 27:
                    return 2
            if len(gazes) >= 4:
                mean_g = np.mean(gazes, axis=0)
                err = gaze_error_px(mean_g, np.array([tx, ty]))
                errors.append(err)
                print(
                    f"point {idx + 1}/5 target=({tx:.0f},{ty:.0f})"
                    f" gaze=({mean_g[0]:.0f},{mean_g[1]:.0f}) error={err:.0f}px"
                )
            else:
                print(f"point {idx + 1}/5 INVALID (face lost)")
    except KeyboardInterrupt:
        print("interrupted.")
        return 2
    finally:
        tracker.close()
        cap.release()
        cv2.destroyAllWindows()

    if not errors:
        print("ERROR: no valid validation points; retry with better lighting/posture.")
        return 2
    errs = np.array(errors)
    print("=== webcam gaze accuracy (held-out) ===")
    print(f"mean {errs.mean():.0f}px | median {np.median(errs):.0f}px | max {errs.max():.0f}px")
    print(f"as % of screen width: mean {100 * errs.mean() / w:.1f}% | max {100 * errs.max() / w:.1f}%")
    return 0


def main() -> int:
    args = parse_args()
    if args.validate:
        if args.calibration is None:
            raise SystemExit("--validate requires --calibration <file>")
        if args.headless:
            raise SystemExit("--validate requires the preview window (drop --headless)")
        return run_validation(args)
    if args.calibrate:
        if args.headless:
            raise SystemExit("--calibrate requires the preview window (drop --headless)")
        return run_calibration(args)
    return run_session(args)


if __name__ == "__main__":
    raise SystemExit(main())
