"""Fullscreen screens for the pursuit trial.

Visual system: warm paper, one white panel per screen, deep teal for selection
and progress, Segoe UI across the hierarchy. Motion is limited to state change
(the menu pill slides, the countdown numeral settles); the target itself never
animates.

Drawing is done with Pillow and presented as a BGR frame for OpenCV. Each
function repaints the whole frame, so the app loop stays a simple state machine.
"""

from __future__ import annotations

import time

import numpy as np
from PIL import Image, ImageDraw

from fyp.pursuit import theme as T

MENU_ITEMS = (
    ("Start full session", "five paths, about two minutes"),
    ("Practise one path", "run one movement only"),
    ("Check tracking", "show where the patient is looking"),
    ("Calibrate tracker", "Gazepoint, about one minute"),
    ("How to run it", "instructions for the therapist"),
    ("Quit", ""),
)

_COUNT_SEEN: dict[int, float] = {}


# ------------------------------------------------------------------ helpers

def blank(width: int, height: int) -> np.ndarray:
    return np.zeros((height, width, 3), np.uint8)


def _canvas(img: np.ndarray) -> tuple[int, int, Image.Image]:
    h, w = img.shape[:2]
    return w, h, T.backdrop(w, h).copy()


def _flush(canvas: Image.Image, img: np.ndarray) -> np.ndarray:
    img[:] = np.asarray(canvas)[:, :, ::-1]
    return img


def _footer(draw: ImageDraw.ImageDraw, w: int, h: int, s: str) -> None:
    draw.text(
        (T.margin(w, h), int(h * 0.955)),
        s,
        font=T.font("regular", T.small_size(h)),
        fill=T.MUTED,
        anchor="la",
    )


def _ease_out(x: float) -> float:
    x = min(max(x, 0.0), 1.0)
    return 1 - (1 - x) ** 3


def _status(draw: ImageDraw.ImageDraw, w: int, h: int, status: str) -> None:
    x = T.margin(w, h)
    small = T.font("regular", T.small_size(h))
    body = T.font("regular", int(T.small_size(h) * 1.1))
    product, _, size = status.partition("  ")
    draw.text((x, int(h * 0.770)), product or "Demo mode", font=body, fill=T.INK, anchor="la")
    if size:
        draw.text((x, int(h * 0.805)), size, font=small, fill=T.MUTED, anchor="la")
    draw.text(
        (x, int(h * 0.840)),
        "Trial build \u00b7 records only",
        font=small,
        fill=T.MUTED,
        anchor="la",
    )


# ------------------------------------------------------------------ menus

def draw_menu(img: np.ndarray, selected: int, status: str = "") -> np.ndarray:
    w, h, canvas = _canvas(img)
    draw = ImageDraw.Draw(canvas)
    x = T.margin(w, h)

    title_f = T.font("semibold", T.display_size(h))
    T.draw_text(
        draw,
        (x, int(h * 0.205)),
        "Follow the target",
        title_f,
        T.INK,
        tracking=T.tracked(T.display_size(h), -0.022),
    )
    body_f = T.font("regular", int(T.body_size(h) * 1.15))
    y = int(h * 0.305)
    for line in T.wrap(
        "A digital version of the occupational therapist's pen-tracking task.",
        body_f,
        w * 0.36,
    ):
        draw.text((x, y), line, font=body_f, fill=T.MUTED, anchor="la")
        y += int(T.body_size(h) * 1.6)

    _status(draw, w, h, status)

    row_h = h * 0.105
    box = (
        int(w * 0.52),
        int(h * 0.215),
        int(w * 0.925),
        int(h * 0.215 + row_h * len(MENU_ITEMS)),
    )
    T.paste_panel(canvas, w, h, box, radius=int(26 * T.ui(1600, h)))

    pill_y = T.animate("menu-pill", box[1] + row_h * selected, time.perf_counter())
    draw.rounded_rectangle(
        (box[0] + 10, int(pill_y) + 10, box[2] - 10, int(pill_y + row_h) - 10),
        radius=int(18 * T.ui(1600, h)),
        fill=T.ACCENT_SOFT,
    )

    title_f = T.font("semibold", int(23 * T.ui(1600, h)))
    sub_f = T.font("regular", int(14 * T.ui(1600, h)))
    num_f = T.font("regular", int(14 * T.ui(1600, h)))
    for i, (label, hint) in enumerate(MENU_ITEMS):
        top = box[1] + row_h * i
        cy = int(top + row_h / 2)
        active = i == selected
        draw.text(
            (box[0] + 34, cy),
            str(i + 1),
            font=num_f,
            fill=T.ACCENT if active else T.MUTED,
            anchor="lm",
        )
        draw.text(
            (box[0] + 86, int(cy - row_h * 0.13)),
            label,
            font=title_f,
            fill=T.INK,
            anchor="lm",
        )
        if hint:
            draw.text(
                (box[0] + 86, int(cy + row_h * 0.20)),
                hint,
                font=sub_f,
                fill=T.MUTED,
                anchor="lm",
            )
        if i:
            T.hairline(
                draw,
                box[0] + 28,
                int(top),
                box[2] - 28,
            )

    _footer(
        draw,
        w,
        h,
        "Up / down to move      Enter to choose      1 \u2013 6 to jump      Esc to quit",
    )
    return _flush(canvas, img)


def draw_path_select(
    img: np.ndarray, labels: tuple[str, ...], hints: tuple[str, ...], selected: int
) -> np.ndarray:
    w, h, canvas = _canvas(img)
    draw = ImageDraw.Draw(canvas)
    x = T.margin(w, h)

    title_f = T.font("semibold", T.title_size(h))
    T.draw_text(
        draw,
        (x, int(h * 0.185)),
        "Which movement?",
        title_f,
        T.INK,
        tracking=T.tracked(T.title_size(h), -0.018),
    )
    body_f = T.font("regular", int(T.body_size(h) * 1.05))
    draw.text(
        (x, int(h * 0.255)),
        "Run the target once, then return to the menu.",
        font=body_f,
        fill=T.MUTED,
        anchor="la",
    )

    box = (int(w * 0.52), int(h * 0.215), int(w * 0.925), int(h * 0.215 + h * 0.100 * 5))
    T.paste_panel(canvas, w, h, box, radius=int(26 * T.ui(1600, h)))
    row_h = h * 0.100
    pill_y = T.animate("path-pill", box[1] + row_h * selected, time.perf_counter())
    draw.rounded_rectangle(
        (box[0] + 10, int(pill_y) + 10, box[2] - 10, int(pill_y + row_h) - 10),
        radius=int(18 * T.ui(1600, h)),
        fill=T.ACCENT_SOFT,
    )

    title_f = T.font("semibold", int(22 * T.ui(1600, h)))
    sub_f = T.font("regular", int(14 * T.ui(1600, h)))
    num_f = T.font("regular", int(14 * T.ui(1600, h)))
    for i, label in enumerate(labels):
        top = box[1] + row_h * i
        cy = int(top + row_h / 2)
        active = i == selected
        draw.text(
            (box[0] + 34, cy),
            str(i + 1),
            font=num_f,
            fill=T.ACCENT if active else T.MUTED,
            anchor="lm",
        )
        draw.text(
            (box[0] + 86, int(cy - row_h * 0.12)),
            label,
            font=title_f,
            fill=T.INK,
            anchor="lm",
        )
        draw.text(
            (box[0] + 86, int(cy + row_h * 0.22)),
            hints[i],
            font=sub_f,
            fill=T.MUTED,
            anchor="lm",
        )
        if i:
            T.hairline(draw, box[0] + 28, int(top), box[2] - 28)

    _footer(draw, w, h, "1 \u2013 5 or up / down, then Enter      Esc back to the menu")
    return _flush(canvas, img)


INSTRUCTION_LINES = (
    "Check tracking shows where the patient is looking. Use it before the first session.",
    "Calibrate the tracker once before the first patient (menu, option 4).",
    "The patient sits about 60 cm from the screen, head still.",
    "Ask them to follow the black dot with their eyes only \u2014 no head movement.",
    "Run the full session once, or practise a single path first.",
    "Between paths the dot rests in the centre. Let the patient blink and relax.",
    "G shows the live gaze point, for you. Leave it off for the patient.",
    "Esc stops a session early. A CSV is saved either way.",
)


def draw_instructions(img: np.ndarray) -> np.ndarray:
    w, h, canvas = _canvas(img)
    draw = ImageDraw.Draw(canvas)
    x = T.margin(w, h)

    title_f = T.font("semibold", T.title_size(h))
    T.draw_text(
        draw,
        (x, int(h * 0.150)),
        "How to run it",
        title_f,
        T.INK,
        tracking=T.tracked(T.title_size(h), -0.018),
    )

    body_f = T.font("regular", int(T.body_size(h) * 1.05))
    num_f = T.font("regular", int(T.small_size(h) * 1.05))
    max_width = w * 0.56
    y = int(h * 0.255)
    for i, line in enumerate(INSTRUCTION_LINES, start=1):
        draw.text((x, y + 2), str(i), font=num_f, fill=T.ACCENT, anchor="la")
        for chunk in T.wrap(line, body_f, max_width):
            draw.text((x + int(w * 0.030), y), chunk, font=body_f, fill=T.INK, anchor="la")
            y += int(T.body_size(h) * 1.75)
        y += int(h * 0.022)

    _footer(draw, w, h, "Enter back to the menu")
    return _flush(canvas, img)


# ------------------------------------------------------------------ session

def draw_countdown(
    img: np.ndarray, n: int, path_label: str, index: int, total: int
) -> np.ndarray:
    w, h, canvas = _canvas(img)
    draw = ImageDraw.Draw(canvas)
    small = T.font("regular", T.small_size(h))
    body = T.font("regular", int(T.body_size(h) * 1.1))

    draw.text(
        (w // 2, int(h * 0.245)),
        f"Path {index} of {total}",
        font=small,
        fill=T.MUTED,
        anchor="ma",
    )
    draw.text((w // 2, int(h * 0.285)), path_label, font=body, fill=T.INK, anchor="ma")

    seen = _COUNT_SEEN.setdefault(n, time.perf_counter())
    e = 1.0 if T.REDUCED_MOTION else _ease_out((time.perf_counter() - seen) / 0.22)
    size = int(210 * T.ui(1600, h) * (1.06 - 0.06 * e))
    num_f = T.font("light", size)
    draw.text(
        (w // 2, int(h * 0.545)),
        str(n),
        font=num_f,
        fill=T.ACCENT,
        anchor="mm",
    )

    draw.text(
        (w // 2, int(h * 0.695)),
        "Get ready",
        font=T.font("regular", int(T.body_size(h) * 1.2)),
        fill=T.MUTED,
        anchor="ma",
    )
    sprite = T.target_sprite(h)
    T.paste_centered(canvas, sprite, w / 2, h * 0.815)
    _footer(draw, w, h, "Follow the dot with your eyes only      Esc to stop")
    return _flush(canvas, img)


def draw_rest(
    img: np.ndarray, remaining_s: float, next_label: str, index: int, total: int
) -> np.ndarray:
    w, h, canvas = _canvas(img)
    draw = ImageDraw.Draw(canvas)

    draw.text(
        (w // 2, int(h * 0.390)),
        "Rest",
        font=T.font("semibold", int(44 * T.ui(1600, h))),
        fill=T.INK,
        anchor="ma",
    )
    draw.text(
        (w // 2, int(h * 0.455)),
        f"{max(remaining_s, 0):.0f} seconds",
        font=T.font("regular", int(T.body_size(h) * 1.05)),
        fill=T.MUTED,
        anchor="ma",
    )
    sprite = T.target_sprite(h)
    T.paste_centered(canvas, sprite, w / 2, h * 0.565)
    draw.text(
        (w // 2, int(h * 0.640)),
        f"Next: {next_label}",
        font=T.font("regular", T.small_size(h)),
        fill=T.MUTED,
        anchor="ma",
    )
    _footer(draw, w, h, f"Path {index} of {total} is next      Esc to stop")
    return _flush(canvas, img)


def draw_session(
    img: np.ndarray,
    path_label: str,
    path_index: int,
    path_total: int,
    path_elapsed: float,
    path_duration: float,
    session_elapsed: float,
    session_total: float,
    target: tuple[float, float],
    gaze: tuple[float, float] | None,
    show_gaze: bool,
) -> np.ndarray:
    w, h, canvas = _canvas(img)
    draw = ImageDraw.Draw(canvas)
    x = T.margin(w, h)

    draw.text(
        (x, int(h * 0.095)),
        f"Path {path_index} of {path_total}",
        font=T.font("regular", T.small_size(h)),
        fill=T.MUTED,
        anchor="la",
    )
    title_f = T.font("semibold", int(34 * T.ui(1600, h)))
    T.draw_text(
        draw,
        (x, int(h * 0.125)),
        path_label,
        title_f,
        T.INK,
        tracking=T.tracked(int(34 * T.ui(1600, h)), -0.015),
    )

    clock_f = T.font("regular", int(20 * T.ui(1600, h)))
    clock = f"{max(path_duration - path_elapsed, 0):04.1f}s"
    draw.text(
        (int(w * 0.925) - T.text_width(clock, clock_f), int(h * 0.130)),
        clock,
        font=clock_f,
        fill=T.MUTED,
        anchor="la",
    )

    bar_x0, bar_x1 = x, int(w * 0.925)
    y_path = int(h * 0.905)
    y_all = int(h * 0.928)
    draw.line((bar_x0, y_path, bar_x1, y_path), fill=T.HAIRLINE, width=max(2, int(3 * T.ui(1600, h))))
    f_path = min(max(path_elapsed / path_duration, 0.0), 1.0) if path_duration else 0.0
    draw.line(
        (bar_x0, y_path, bar_x0 + (bar_x1 - bar_x0) * f_path, y_path),
        fill=T.ACCENT,
        width=max(2, int(3 * T.ui(1600, h))),
    )
    draw.line((bar_x0, y_all, bar_x1, y_all), fill=T.HAIRLINE, width=1)
    f_all = min(max(session_elapsed / session_total, 0.0), 1.0) if session_total else 0.0
    draw.line(
        (bar_x0, y_all, bar_x0 + (bar_x1 - bar_x0) * f_all, y_all),
        fill=T.ACCENT_LINE,
        width=max(1, int(2 * T.ui(1600, h))),
    )

    T.paste_centered(canvas, T.target_sprite(h), target[0], target[1])
    if show_gaze and gaze is not None:
        T.paste_centered(canvas, T.gaze_sprite(h), gaze[0], gaze[1])

    _footer(draw, w, h, "G  live gaze, for the therapist      Esc  stop")
    return _flush(canvas, img)


# ------------------------------------------------------------------ test mode

def draw_gaze_test(
    img: np.ndarray,
    gaze: tuple[float, float] | None,
    trail: list[tuple[float, float, float]],
    valid_fraction: float,
    rate_hz: float,
    status: str,
) -> np.ndarray:
    """Therapist check: a live gaze bubble with a short trail over a faint grid."""
    w, h, canvas = _canvas(img)
    draw = ImageDraw.Draw(canvas)
    x = T.margin(w, h)
    s = T.ui(1600, h)

    grid = (236, 233, 227)
    for i in range(1, 10):
        gx = int(w * i / 10)
        gy = int(h * i / 10)
        draw.line((gx, int(h * 0.225), gx, int(h * 0.875)), fill=grid, width=1)
        draw.line((x, gy, int(w * 0.925), gy), fill=grid, width=1)
    cx, cy = w // 2, h // 2
    draw.line((cx - int(18 * s), cy, cx + int(18 * s), cy), fill=T.ACCENT_LINE, width=1)
    draw.line((cx, cy - int(18 * s), cx, cy + int(18 * s)), fill=T.ACCENT_LINE, width=1)

    draw.text(
        (x, int(h * 0.095)),
        "Check tracking",
        font=T.font("semibold", int(34 * s)),
        fill=T.INK,
        anchor="la",
    )
    draw.text(
        (x, int(h * 0.152)),
        "Where the patient is looking. Ask them to look around the screen.",
        font=T.font("regular", T.small_size(h)),
        fill=T.MUTED,
        anchor="la",
    )

    if status:
        status_f = T.font("regular", T.small_size(h))
        draw.text(
            (int(w * 0.925) - T.text_width(status, status_f), int(h * 0.100)),
            status,
            font=status_f,
            fill=T.MUTED,
            anchor="la",
        )

    now = time.perf_counter()
    if gaze is not None:
        overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        od = ImageDraw.Draw(overlay)
        for stamp, px, py in trail:
            age = now - stamp
            if 0.0 <= age <= 1.4:
                k = 1.0 - age / 1.4
                r = max(1, int(round((2 + 5 * k) * s)))
                od.ellipse(
                    (px - r, py - r, px + r, py + r),
                    fill=T.GAZE + (int(70 * k),),
                )
        gx, gy = gaze
        outer = int(34 * s)
        inner = int(22 * s)
        od.ellipse(
            (gx - outer, gy - outer, gx + outer, gy + outer),
            fill=T.GAZE + (24,),
        )
        od.ellipse(
            (gx - inner, gy - inner, gx + inner, gy + inner),
            outline=T.GAZE + (205,),
            width=max(1, int(2 * s)),
        )
        od.ellipse(
            (gx - 4 * s, gy - 4 * s, gx + 4 * s, gy + 4 * s),
            fill=T.GAZE + (235,),
        )
        canvas.paste(overlay, (0, 0), overlay)
        readout = (
            f"x {gaze[0]:.0f}   y {gaze[1]:.0f}   "
            f"valid {valid_fraction * 100:.0f}%   {rate_hz:.0f} Hz"
        )
        colour = T.INK
    else:
        readout = "No gaze data yet \u2014 check the tracker connection."
        colour = T.MUTED

    draw.text(
        (x, int(h * 0.910)),
        readout,
        font=T.font("regular", T.small_size(h)),
        fill=colour,
        anchor="la",
    )
    _footer(draw, w, h, "Esc  back to the menu")
    return _flush(canvas, img)


# ------------------------------------------------------------------ end states

def draw_summary(
    img: np.ndarray,
    session_id: str,
    duration_s: float,
    rows: int,
    valid_fraction: float,
    csv_path: str,
    stopped_early: bool,
) -> np.ndarray:
    w, h, canvas = _canvas(img)
    draw = ImageDraw.Draw(canvas)
    x = T.margin(w, h)

    title = "Session stopped" if stopped_early else "Session captured"
    title_f = T.font("semibold", T.title_size(h))
    T.draw_text(
        draw,
        (x, int(h * 0.120)),
        title,
        title_f,
        T.INK,
        tracking=T.tracked(T.title_size(h), -0.018),
    )

    box = (x, int(h * 0.235), int(x + w * 0.56), int(h * 0.235 + h * 0.36))
    T.paste_panel(canvas, w, h, box, radius=int(24 * T.ui(1600, h)))

    label_f = T.font("regular", T.small_size(h))
    value_f = T.font("regular", int(T.body_size(h) * 1.05))
    file_f = T.font("regular", int(T.small_size(h) * 0.95))
    rows_data = (
        ("Session", session_id),
        ("Recorded", f"{duration_s:.0f} seconds"),
        ("Samples", f"{rows}"),
        ("Valid gaze", f"{valid_fraction * 100:.1f}%"),
    )
    y = box[1] + int(h * 0.045)
    for label, value in rows_data:
        draw.text((box[0] + 36, y), label, font=label_f, fill=T.MUTED, anchor="la")
        draw.text((box[0] + 220, y - 2), value, font=value_f, fill=T.INK, anchor="la")
        y += int(h * 0.058)

    draw.text((box[0] + 36, y), "File", font=label_f, fill=T.MUTED, anchor="la")
    file_y = y
    for chunk in T.wrap(csv_path, file_f, box[2] - (box[0] + 220) - 36):
        draw.text((box[0] + 220, file_y), chunk, font=file_f, fill=T.INK, anchor="la")
        file_y += int(T.small_size(h) * 1.45)

    draw.text(
        (x, int(h * 0.680)),
        "Trial build: this records the session only \u2014 no scores are produced.",
        font=T.font("regular", T.small_size(h)),
        fill=T.MUTED,
        anchor="la",
    )
    _footer(draw, w, h, "Enter  menu      Esc  quit")
    return _flush(canvas, img)


def draw_message(
    img: np.ndarray, kicker: str, title: str, lines: tuple[str, ...], footer: str
) -> np.ndarray:
    w, h, canvas = _canvas(img)
    draw = ImageDraw.Draw(canvas)
    x = T.margin(w, h)

    draw.text(
        (x, int(h * 0.150)),
        kicker,
        font=T.font("regular", T.small_size(h)),
        fill=T.MUTED,
        anchor="la",
    )
    title_f = T.font("semibold", T.title_size(h))
    T.draw_text(
        draw,
        (x, int(h * 0.190)),
        title,
        title_f,
        T.INK,
        tracking=T.tracked(T.title_size(h), -0.018),
    )
    body_f = T.font("regular", int(T.body_size(h) * 1.05))
    y = int(h * 0.310)
    for line in lines:
        for chunk in T.wrap(line, body_f, w * 0.58):
            draw.text((x, y), chunk, font=body_f, fill=T.INK, anchor="la")
            y += int(T.body_size(h) * 1.75)
        y += int(h * 0.012)
    _footer(draw, w, h, footer)
    return _flush(canvas, img)


def draw_error(img: np.ndarray, title: str, lines: tuple[str, ...]) -> np.ndarray:
    w, h, canvas = _canvas(img)
    draw = ImageDraw.Draw(canvas)
    x = T.margin(w, h)
    title_f = T.font("semibold", T.title_size(h))
    T.draw_text(
        draw,
        (x, int(h * 0.190)),
        title,
        title_f,
        T.ERROR,
        tracking=T.tracked(T.title_size(h), -0.018),
    )
    body_f = T.font("regular", int(T.body_size(h) * 1.05))
    y = int(h * 0.310)
    for line in lines:
        for chunk in T.wrap(line, body_f, w * 0.58):
            draw.text((x, y), chunk, font=body_f, fill=T.INK, anchor="la")
            y += int(T.body_size(h) * 1.75)
        y += int(h * 0.010)
    _footer(draw, w, h, "Enter  quit")
    return _flush(canvas, img)
