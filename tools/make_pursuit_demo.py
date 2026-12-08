"""Render the pursuit-trial demo video and evidence sheet.

Frames come from the real UI module (``fyp.pursuit.ui``), at 1920x1080, so the
video is the product, not a mock. Gaze is synthetic and labelled as such; the
live tracker capture is the separate ``sample-capture.csv``.

    uv run --with pillow python tools/make_pursuit_demo.py
"""

from __future__ import annotations

import random
import math
import subprocess
import time
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw

from fyp.pursuit import paths as P
from fyp.pursuit import theme as T
from fyp.pursuit import ui

BASE = Path(__file__).resolve().parent.parent
OUT = BASE / "demo"
FPS = 30
W, H = 1920, 1080


def stamp(img: np.ndarray) -> np.ndarray:
    """Disclosure line on every frame."""
    rgb = Image.fromarray(img[:, :, ::-1])
    draw = ImageDraw.Draw(rgb)
    f = T.font("regular", int(13 * T.ui(1600, H)))
    label = "Demo mode \u00b7 synthetic gaze"
    draw.text(
        (int(W * 0.925) - T.text_width(label, f), int(H * 0.955)),
        label,
        font=f,
        fill=T.MUTED,
        anchor="la",
    )
    return np.asarray(rgb)[:, :, ::-1]


def card(title: str, sub: str, note: str) -> np.ndarray:
    canvas = T.backdrop(W, H).copy()
    draw = ImageDraw.Draw(canvas)
    title_f = T.font("semibold", int(62 * T.ui(1600, H)))
    tw = T.text_width(title, title_f, T.tracked(int(62 * T.ui(1600, H)), -0.022))
    T.draw_text(
        draw,
        ((W - tw) // 2, int(H * 0.400)),
        title,
        title_f,
        T.INK,
        tracking=T.tracked(int(62 * T.ui(1600, H)), -0.022),
    )
    sub_f = T.font("regular", int(20 * T.ui(1600, H)))
    sw = T.text_width(sub, sub_f)
    draw.text(((W - sw) // 2, int(H * 0.495)), sub, font=sub_f, fill=T.MUTED, anchor="la")
    note_f = T.font("regular", int(14 * T.ui(1600, H)))
    nw = T.text_width(note, note_f)
    draw.text(((W - nw) // 2, int(H * 0.780)), note, font=note_f, fill=T.MUTED, anchor="la")
    return np.asarray(canvas)[:, :, ::-1]


def outro() -> np.ndarray:
    canvas = T.backdrop(W, H).copy()
    draw = ImageDraw.Draw(canvas)
    x = T.margin(W, H)
    title_f = T.font("semibold", int(44 * T.ui(1600, H)))
    draw.text((x, int(H * 0.190)), "What this build records", font=title_f, fill=T.INK, anchor="la")
    body_f = T.font("regular", int(19 * T.ui(1600, H)))
    lines = (
        "Target position and gaze position, sampled together at 150 Hz.",
        "One CSV per session in data/pursuit/.",
        "No scores in this build \u2014 the therapist approves the task first.",
    )
    y = int(H * 0.330)
    for line in lines:
        draw.text((x, y), line, font=body_f, fill=T.INK, anchor="la")
        y += int(H * 0.070)
    foot = T.font("regular", int(14 * T.ui(1600, H)))
    draw.text((x, int(H * 0.840)), "Follow the target \u00b7 trial build", font=foot, fill=T.MUTED, anchor="la")
    return np.asarray(canvas)[:, :, ::-1]


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    raw = OUT / "_demo_raw.mp4"
    final = OUT / "fyp-pursuit-demo.mp4"
    writer = cv2.VideoWriter(
        str(raw), cv2.VideoWriter_fourcc(*"mp4v"), FPS, (W, H)
    )
    if not writer.isOpened():
        raise SystemExit("could not open the video writer")

    rng = random.Random(7)
    paths = list(P.PATHS)
    path_s = 3.0
    rest_s = 0.8
    session_total = len(paths) * path_s + (len(paths) - 1) * rest_s

    def emit(img: np.ndarray, seconds: float) -> None:
        frame = stamp(img)
        for _ in range(max(1, int(round(seconds * FPS)))):
            writer.write(frame)

    # intro
    emit(
        card(
            "Follow the target",
            "A digital version of the occupational therapist's pen-tracking task",
            "Trial build \u00b7 for therapist review",
        ),
        2.2,
    )

    # menu
    img = ui.blank(W, H)
    ui.draw_menu(img, 0, "Demo mode")
    emit(img, 2.0)

    # path select
    labels = tuple(P.LABELS[p] for p in P.PATHS)
    hints = tuple(P.HINTS[p] for p in P.PATHS)
    img = ui.blank(W, H)
    ui.draw_path_select(img, labels, hints, 2)
    emit(img, 1.6)

    # tracking check
    for f in range(int(2.0 * FPS)):
        t = f / FPS
        now_wall = time.perf_counter()
        trail = []
        for k in range(36):
            tk = t - (35 - k) * 0.04
            x = W * (0.5 + 0.20 * math.sin(0.55 * tk))
            y = H * (0.5 + 0.16 * math.sin(0.37 * tk + 1.3))
            trail.append((now_wall - (35 - k) * 0.04, x, y))
        img = ui.blank(W, H)
        ui.draw_gaze_test(img, trail[-1][1:], trail, 0.98, 150.0, "Demo mode")
        writer.write(stamp(img))

    # countdown
    for f in range(int(3.0 * FPS)):
        t = f / FPS
        n = max(3 - int(t), 1)
        img = ui.blank(W, H)
        ui.draw_countdown(img, n, "Horizontal", 1, len(paths))
        writer.write(stamp(img))

    # paths
    for i, path in enumerate(paths):
        for f in range(int(path_s * FPS)):
            t = f / FPS
            target = P.target_at(path, t, W, H)
            lag_t = max(t - 0.09, 0.0)
            lx, ly = P.target_at(path, lag_t, W, H)
            gaze = (lx + rng.gauss(0, 8), ly + rng.gauss(0, 8))
            img = ui.blank(W, H)
            ui.draw_session(
                img,
                P.LABELS[path],
                i + 1,
                len(paths),
                t,
                path_s,
                i * (path_s + rest_s) + t,
                session_total,
                target,
                gaze,
                True,
            )
            writer.write(stamp(img))
        if i == 1:
            for f in range(int(rest_s * FPS)):
                img = ui.blank(W, H)
                ui.draw_rest(
                    img, rest_s - f / FPS, P.LABELS[paths[i + 1]], i + 2, len(paths)
                )
                writer.write(stamp(img))

    # summary
    img = ui.blank(W, H)
    ui.draw_summary(
        img,
        "pursuit_20261208-120000",
        session_total,
        int(session_total * 150),
        0.974,
        "data/pursuit/pursuit_20261208-120000.csv",
        False,
    )
    emit(img, 2.6)

    # outro
    emit(outro(), 2.6)

    writer.release()

    subprocess.run(
        [
            "ffmpeg", "-y", "-loglevel", "error",
            "-i", str(raw),
            "-c:v", "libx264", "-preset", "medium", "-crf", "18",
            "-pix_fmt", "yuv420p", "-movflags", "+faststart",
            str(final),
        ],
        check=True,
    )
    raw.unlink(missing_ok=True)
    print(f"wrote {final} ({final.stat().st_size / 1e6:.1f} MB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
