"""Design tokens and drawing primitives for the pursuit trial UI.

A quiet clinical surface: warm paper, one white panel, deep teal for selection
and progress, Segoe UI for the whole hierarchy. Pillow does the type and the
soft shadows; OpenCV only presents the final BGR frame.

Everything scales from the screen height so the same layout holds on the
tracker display and a laptop panel.
"""

from __future__ import annotations

import math
import os
from functools import lru_cache
from pathlib import Path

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


@lru_cache(maxsize=16)
def panel_layer(w: int, h: int, box: tuple[int, int, int, int], radius: int) -> Image.Image:
    """White surface with an offset, blurred shadow, composited once."""
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    shadow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shadow)
    sd.rounded_rectangle(
        (box[0], box[1] + 10, box[2], box[3] + 10),
        radius=radius,
        fill=(22, 20, 16, 34),
    )
    layer.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(22 * ui(1600, h))))
    d = ImageDraw.Draw(layer)
    d.rounded_rectangle(box, radius=radius, fill=SURFACE + (255,), outline=HAIRLINE + (255,), width=1)
    return layer


def paste_panel(canvas: Image.Image, w: int, h: int, box, radius: int) -> None:
    canvas.paste(panel_layer(w, h, box, radius), (0, 0), panel_layer(w, h, box, radius))


def hairline(draw: ImageDraw.ImageDraw, x0: int, y0: int, x1: int, color=HAIRLINE) -> None:
    draw.line((x0, y0, x1, y0), fill=color, width=1)


# ------------------------------------------------------------------ sprites

@lru_cache(maxsize=8)
def target_sprite(h: int) -> Image.Image:
    s = ui(1600, h)
    r = max(8, int(round(11 * s)))
    pad = int(round(16 * s))
    size = pad * 2
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    shadow = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shadow)
    c = size / 2
    sd.ellipse((c - r, c - r + 2 * s, c + r, c + r + 2 * s), fill=(0, 0, 0, 46))
    img.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(4 * s)))
    d = ImageDraw.Draw(img)
    d.ellipse((c - r, c - r, c + r, c + r), fill=TARGET + (255,))
    return img


@lru_cache(maxsize=8)
def gaze_sprite(h: int) -> Image.Image:
    s = ui(1600, h)
    r = max(10, int(round(15 * s)))
    pad = int(round(26 * s))
    size = pad * 2
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    c = size / 2
    d.ellipse((c - r, c - r, c + r, c + r), outline=GAZE + (255,), width=max(1, int(2 * s)))
    tick = int(6 * s)
    gap = r + int(3 * s)
    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        d.line(
            (c + dx * gap, c + dy * gap, c + dx * (gap + tick), c + dy * (gap + tick)),
            fill=GAZE + (255,),
            width=max(1, int(1.5 * s)),
        )
    return img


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
