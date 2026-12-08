"""Design tokens and drawing primitives for the pursuit trial UI.

A quiet clinical surface: warm paper, one white panel, deep teal for selection
and progress, Segoe UI for the whole hierarchy. Pillow does the type and the
soft shadows; OpenCV only presents the final BGR frame.

Everything scales from the screen height so the same layout holds on the
tracker display and a laptop panel.

Quality notes
-------------
Panels and sprites are drawn at 2-4x and downsampled with Lanczos, because
Pillow's ``ellipse``/``rounded_rectangle`` are not anti-aliased. Panel layers
are rendered at their own size and padded for the shadow, never at full screen
size, so a 1440p frame stays cheap to paint.
"""

from __future__ import annotations

import math
import os
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

# ------------------------------------------------------------------ palette

BG_TOP = (247, 246, 242)
BG_BOTTOM = (239, 237, 231)
SURFACE = (255, 255, 254)
INK = (25, 25, 27)
MUTED = (103, 103, 108)
HAIRLINE = (226, 222, 214)
ACCENT = (16, 83, 87)
ACCENT_SOFT = (232, 241, 240)
ACCENT_LINE = (188, 209, 207)
TARGET = (10, 10, 12)
GAZE = (170, 50, 40)
ERROR = (145, 40, 31)


def bgr(color: tuple[int, int, int]) -> tuple[int, int, int]:
    """RGB token -> OpenCV BGR tuple."""
    return (color[2], color[1], color[0])


_FONT_CANDIDATES = {
    "regular": ("segoeui.ttf", "SegoeUIVF.ttf", "arial.ttf"),
    "semibold": ("seguisb.ttf", "segoeuib.ttf", "arialbd.ttf"),
    "light": ("segoeuil.ttf", "segoeuisl.ttf", "segoeui.ttf"),
}


def _font_dir() -> Path:
    return Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts"


@lru_cache(maxsize=64)
def font(weight: str, size: int) -> ImageFont.FreeTypeFont:
    size = max(int(size), 8)
    for name in _FONT_CANDIDATES.get(weight, _FONT_CANDIDATES["regular"]):
        path = _font_dir() / name
        if path.exists():
            return ImageFont.truetype(str(path), size)
    return ImageFont.load_default(size=size)


# ------------------------------------------------------------------ scale

def ui(w: int, h: int) -> float:
    return h / 1080.0


def margin(w: int, h: int) -> int:
    return int(w * 0.075)


def display_size(h: int) -> int:
    return int(74 * ui(1600, h))


def title_size(h: int) -> int:
    return int(46 * ui(1600, h))


def body_size(h: int) -> int:
    return int(18 * ui(1600, h))


def small_size(h: int) -> int:
    return int(15 * ui(1600, h))


# ------------------------------------------------------------------ text

def text_width(s: str, f: ImageFont.FreeTypeFont, tracking: float = 0.0) -> float:
    if not tracking:
        return f.getlength(s)
    return sum(f.getlength(ch) for ch in s) + tracking * max(len(s) - 1, 0)


def draw_text(
    draw: ImageDraw.ImageDraw,
    xy: tuple[int, int],
    s: str,
    f: ImageFont.FreeTypeFont,
    fill,
    tracking: float = 0.0,
    anchor: str = "la",
) -> None:
    """Left-anchored text with optional per-character tracking (em-derived px)."""
    if not tracking:
        draw.text(xy, s, font=f, fill=fill, anchor=anchor)
        return
    x, y = xy
    for ch in s:
        draw.text((x, y), ch, font=f, fill=fill, anchor=anchor)
        x += f.getlength(ch) + tracking


def tracked(size: int, em: float = -0.02) -> float:
    return size * em


def wrap(s: str, f: ImageFont.FreeTypeFont, max_width: float) -> list[str]:
    words = s.split()
    lines: list[str] = []
    current = ""
    for word in words:
        candidate = f"{current} {word}".strip()
        if text_width(candidate, f) <= max_width or not current:
            current = candidate
        else:
            lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines


# ------------------------------------------------------------------ surfaces

@lru_cache(maxsize=8)
def backdrop(w: int, h: int) -> Image.Image:
    """Flat warm paper, rendered once per size (no gradient banding)."""
    return Image.new("RGB", (w, h), BG_TOP)


@lru_cache(maxsize=8)
def _panel_sprite(
    bw: int, bh: int, radius: int, pad: int, offset: int, blur: float
) -> Image.Image:
    """White surface with a blurred shadow, drawn at 2x and downsampled."""
    f = 2
    w, h = bw + 2 * pad, bh + 2 * pad
    layer = Image.new("RGBA", (w * f, h * f), (0, 0, 0, 0))
    shadow = Image.new("RGBA", (w * f, h * f), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shadow)
    sd.rounded_rectangle(
        (pad * f, (pad + offset) * f, (pad + bw) * f, (pad + bh + offset) * f),
        radius=radius * f,
        fill=(22, 20, 16, 34),
    )
    layer.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(blur * f)))
    d = ImageDraw.Draw(layer)
    d.rounded_rectangle(
        (pad * f, pad * f, (pad + bw) * f, (pad + bh) * f),
        radius=radius * f,
        fill=SURFACE + (255,),
        outline=HAIRLINE + (255,),
        width=f,
    )
    return layer.resize((w, h), Image.LANCZOS)


def paste_panel(canvas: Image.Image, w: int, h: int, box, radius: int) -> None:
    s = ui(1600, h)
    blur = max(1.0, 22 * s)
    offset = max(1, int(round(10 * s)))
    pad = int(math.ceil(blur * 2.2)) + offset + 2
    bw, bh = box[2] - box[0], box[3] - box[1]
    sprite = _panel_sprite(bw, bh, int(radius), pad, offset, round(blur, 1))
    canvas.paste(sprite, (box[0] - pad, box[1] - pad), sprite)


def hairline(draw: ImageDraw.ImageDraw, x0: int, y0: int, x1: int, color=HAIRLINE) -> None:
    draw.line((x0, y0, x1, y0), fill=color, width=1)


# ------------------------------------------------------------------ sprites

@lru_cache(maxsize=8)
def target_sprite(h: int) -> Image.Image:
    s = ui(1600, h)
    r = max(8, int(round(11 * s)))
    pad = int(round(16 * s))
    size = pad * 2
    f = 4
    big = size * f
    img = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    shadow = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shadow)
    c = big / 2
    sd.ellipse(
        (c - r * f, c - r * f + 2 * s * f, c + r * f, c + r * f + 2 * s * f),
        fill=(0, 0, 0, 46),
    )
    img.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(max(1, 4 * s * f))))
    d = ImageDraw.Draw(img)
    d.ellipse((c - r * f, c - r * f, c + r * f, c + r * f), fill=TARGET + (255,))
    return img.resize((size, size), Image.LANCZOS)


@lru_cache(maxsize=8)
def gaze_sprite(h: int) -> Image.Image:
    s = ui(1600, h)
    r = max(10, int(round(15 * s)))
    pad = int(round(26 * s))
    size = pad * 2
    f = 4
    big = size * f
    img = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    c = big / 2
    d.ellipse(
        (c - r * f, c - r * f, c + r * f, c + r * f),
        outline=GAZE + (255,),
        width=max(1, int(2 * s * f)),
    )
    tick = int(6 * s * f)
    gap = (r + int(3 * s)) * f
    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        d.line(
            (c + dx * gap, c + dy * gap, c + dx * (gap + tick), c + dy * (gap + tick)),
            fill=GAZE + (255,),
            width=max(1, int(1.5 * s * f)),
        )
    return img.resize((size, size), Image.LANCZOS)


@lru_cache(maxsize=16)
def bubble_sprite(h: int) -> Image.Image:
    """The tracking-check marker: soft halo, ring, centre dot."""
    s = ui(1600, h)
    size = int(round(80 * s))
    pad = max(1, int(round(4 * s)))
    radius = size // 2 + pad
    f = 4
    big = radius * 2 * f
    img = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    c = big / 2
    outer = int(34 * s * f)
    inner = int(22 * s * f)
    dot = int(4 * s * f)
    d.ellipse((c - outer, c - outer, c + outer, c + outer), fill=GAZE + (24,))
    d.ellipse(
        (c - inner, c - inner, c + inner, c + inner),
        outline=GAZE + (205,),
        width=max(1, int(2 * s * f)),
    )
    d.ellipse((c - dot, c - dot, c + dot, c + dot), fill=GAZE + (235,))
    out = radius * 2
    return img.resize((out, out), Image.LANCZOS)


@lru_cache(maxsize=256)
def trail_dot(radius: int, alpha: int) -> np.ndarray:
    """Soft BGRA dot for the gaze trail; alpha is 0-255."""
    r = max(1, int(radius))
    size = r * 2 + 2
    yy, xx = np.mgrid[0:size, 0:size]
    d = np.sqrt((xx - size / 2 + 0.5) ** 2 + (yy - size / 2 + 0.5) ** 2)
    fall = np.clip((r + 0.5 - d) / max(r, 1), 0.0, 1.0) ** 0.6
    a = np.clip(fall * int(alpha), 0, 255).astype(np.uint8)
    dot = np.zeros((size, size, 4), np.uint8)
    dot[..., 0] = GAZE[2]
    dot[..., 1] = GAZE[1]
    dot[..., 2] = GAZE[0]
    dot[..., 3] = a
    return dot


def bgra(sprite: Image.Image) -> np.ndarray:
    """PIL RGBA sprite -> contiguous BGRA uint8 array for fast blending."""
    arr = np.asarray(sprite.convert("RGBA"))
    return np.ascontiguousarray(arr[:, :, [2, 1, 0, 3]])


def paste_centered(canvas: Image.Image, sprite: Image.Image, x: float, y: float) -> None:
    px = int(round(x - sprite.width / 2))
    py = int(round(y - sprite.height / 2))
    canvas.paste(sprite, (px, py), sprite)


# ------------------------------------------------------------------ motion

_ANIMS: dict[str, dict[str, float]] = {}
REDUCED_MOTION = os.environ.get("FYP_REDUCED_MOTION", "").strip().lower() in (
    "1",
    "true",
    "yes",
)


def animate(key: str, target: float, now: float, tau: float = 0.075) -> float:
    """Exponential ease toward ``target``; interruptible by construction."""
    if REDUCED_MOTION:
        return target
    state = _ANIMS.get(key)
    if state is None:
        _ANIMS[key] = {"value": target, "target": target, "time": now}
        return target
    dt = max(now - state["time"], 0.0)
    state["time"] = now
    state["target"] = target
    state["value"] += (target - state["value"]) * (1.0 - math.exp(-dt / tau))
    if abs(target - state["value"]) < 0.5:
        state["value"] = target
    return state["value"]
