"""Display facts and frame pacing for the fullscreen trial.

The trial must draw at the panel's native resolution and at the panel's refresh
rate. OpenCV's highgui window stretches whatever frame it is given to the window
size, so a 1920x1080 frame on a 3440x1440 panel is both soft and distorted (the
round target becomes an ellipse). Rendering at the native size and presenting
one frame per refresh fixes both.

Everything here is a thin, failure-tolerant wrapper around the OS: on a platform
or a session where a call is unavailable, the caller gets a sensible fallback
and the trial still runs.
"""

from __future__ import annotations

import ctypes
import sys
import time
from dataclasses import dataclass

FALLBACK_SIZE = (1920, 1080)
FALLBACK_HZ = 60.0
MIN_HZ = 30.0
MAX_HZ = 240.0


def enable_dpi_awareness() -> None:
    """Opt into physical pixels before any window is created.

    Without this, Windows scales the window on a display set above 100%, which
    resamples every frame and blurs the type.
    """
    if sys.platform != "win32":
        return
    try:  # Windows 10 1703+: per-monitor v2
        if ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4)):
            return
    except Exception:
        pass
    try:  # Windows 8.1+
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
        return
    except Exception:
        pass
    try:  # Vista+
        ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass


def screen_size() -> tuple[int, int] | None:
    """Physical size of the primary display, or None when unknown."""
    if sys.platform != "win32":
        return None
    try:
        w = int(ctypes.windll.user32.GetSystemMetrics(0))
        h = int(ctypes.windll.user32.GetSystemMetrics(1))
    except Exception:
        return None
    return (w, h) if w > 0 and h > 0 else None


def refresh_hz() -> float:
    """Current refresh rate of the desktop, or the 60 Hz fallback."""
    if sys.platform != "win32":
        return FALLBACK_HZ
    user32 = ctypes.windll.user32
    gdi32 = ctypes.windll.gdi32
    hdc = None
    try:
        hdc = user32.GetDC(0)
        hz = float(gdi32.GetDeviceCaps(hdc, 116))  # VREFRESH
    except Exception:
        return FALLBACK_HZ
    finally:
        if hdc:
            user32.ReleaseDC(0, hdc)
    return hz if MIN_HZ <= hz <= MAX_HZ else FALLBACK_HZ


def clamp_hz(hz: float) -> float:
    return min(max(float(hz), MIN_HZ), MAX_HZ)


@dataclass
class Pacer:
    """Fixed-rate presentation clock; late frames resync instead of spiralling.

    ``cv2.waitKey(ms)`` cannot be used for this: on Windows it sleeps for at
    least one system timer tick (~15 ms) even with ``ms=1``, which alone caps a
    loop near 22 fps. Poll with ``cv2.pollKey()`` and let ``time.sleep`` (a
    high-resolution waitable timer on Python 3.11+) do the pacing instead.
    """

    hz: float
    next_frame: float = 0.0

    @property
    def period(self) -> float:
        return 1.0 / clamp_hz(self.hz)

    def start(self, now: float | None = None) -> None:
        self.next_frame = (now if now is not None else time.perf_counter()) + self.period

    def remaining(self, now: float) -> float:
        """Seconds to sleep before the next frame; advances the clock."""
        left = self.next_frame - now
        if left < 0.0:
            left = 0.0
            self.next_frame = now + self.period
        else:
            self.next_frame += self.period
        return left
