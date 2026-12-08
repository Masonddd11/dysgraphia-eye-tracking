"""Build the evidence sheet and copy the key screens into demo/.

    uv run --with pillow python tools/make_pursuit_evidence.py
"""

from __future__ import annotations

import shutil
from pathlib import Path

from PIL import Image, ImageDraw

from fyp.pursuit import theme as T

BASE = Path(__file__).resolve().parent.parent
SCREENS = BASE / "data" / "screens"
OUT = BASE / "demo"

CELL_W, CELL_H = 900, 506
X1, X2 = 60, 1020
Y1, Y2 = 190, 830
W, H = 1980, 1430


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    picks = (
        ("01-menu.png", "menu.png", "Menu", (X1, Y1)),
        ("09-gaze-test.png", "check-tracking.png", "Check tracking", (X2, Y1)),
        ("06-session.png", "session.png", "Session", (X1, Y2)),
        ("07-summary.png", "summary.png", "Session summary", (X2, Y2)),
    )

    canvas = Image.new("RGB", (W, H), (246, 245, 241))
    draw = ImageDraw.Draw(canvas)
    title_f = T.font("semibold", 34)
    sub_f = T.font("regular", 15)
    label_f = T.font("regular", 14)
    foot_f = T.font("regular", 13)

    draw.text((60, 48), "Follow the target \u2014 trial build", font=title_f, fill=T.INK, anchor="la")
    draw.text(
        (60, 100),
        "Screens from the running UI \u00b7 demo mode \u00b7 synthetic gaze",
        font=sub_f,
        fill=T.MUTED,
        anchor="la",
    )

    for filename, copy_name, label, (x, y) in picks:
        src = SCREENS / filename
        if not src.exists():
            raise SystemExit(f"missing screenshot: {src}")
        shutil.copyfile(src, OUT / copy_name)
        draw.text((x, y - 26), label, font=label_f, fill=T.MUTED, anchor="la")
        img = Image.open(src).convert("RGB").resize((CELL_W, CELL_H), Image.LANCZOS)
        canvas.paste(img, (x, y))
        draw.rectangle((x, y, x + CELL_W - 1, y + CELL_H - 1), outline=T.HAIRLINE, width=1)

    draw.text(
        (60, 1385),
        "Generated from src/fyp/pursuit/ui.py \u00b7 1920\u00d71080 \u00b7 captures live in demo/live-*.png",
        font=foot_f,
        fill=T.MUTED,
        anchor="la",
    )

    canvas.save(OUT / "evidence-overview.png")
    print(f"wrote {OUT / 'evidence-overview.png'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

