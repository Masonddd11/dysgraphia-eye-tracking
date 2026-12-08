# Dysgraphia Eye-Tracking Copy-Task Rig

Research prototype for a science-first dysgraphia screening study: an eye-tracking
copy-task rig that streams gaze, head pose, and attention-switch events over LSL.

> **Pivot (Dec 2026).** The screening task is moving from on-screen copying to a
> standard occupational-therapy oculomotor task: the patient follows a moving
> target (horizontal, vertical, diagonal, H, circle) while the GP3 HD records
> gaze. The copy-task modules stay in the repo but are dormant. The current
> build is a therapist-approval trial: it records, it does not score.

## Oculomotor trial (therapist approval build)

```powershell
uv run fyp-pursuit                                   # fullscreen menu on the tracker display
uv run fyp-pursuit --demo                            # interface demo, no tracker
uv run fyp-pursuit --demo --headless --duration 5    # capture test, no window
```

- Renders at the panel's native resolution, fullscreen, one frame per refresh
  (60 Hz default; `--fps` to match a different panel). The session repaints only
  the clock, bars, target and gaze, so 1440p/ultrawide stays smooth.
- Five paths, 15 s each, 5 s rest, 3 s countdown (about 100 s), fixed speeds.
- `Check tracking` (menu, or `--test-gaze`) shows a live gaze bubble with a short trail over a faint grid, for a pre-session tracking check; `G` toggles the same marker during a session.
- One CSV per session in `data/pursuit/`:
  `t_s, phase, path, target_x_px, target_y_px, gaze_x_px, gaze_y_px, valid, pupil_px`.
  The target position is computed at each gaze sample's timestamp.
- `G` toggles a live gaze marker for the therapist; `ESC` stops and still saves.
- No metrics or scores in this build — capture only.
- The menu can calibrate the Gazepoint, run the full session, or practise one path.

The trial must run on the Windows display that Gazepoint Control calibrates
against, with Gazepoint Control (OpenGaze, port 4242) already running.

Two gaze sources:

- **Webcam** (macOS / Linux / Windows): MediaPipe FaceMesh + 9-point calibration.
  Working prototype, region-level accuracy (~2-4 deg visual angle).
- **Gazepoint GP3 HD** (Windows host): 150 Hz research tracker via the OpenGaze
  API. Fixation-grade (~0.5-1.0 deg). Gazepoint Control, which hosts the
  OpenGaze server, is **Windows-only**; on macOS the adapter acts as a client
  to a Windows machine via `--host <ip>`.

## Quick start

### Windows (data collection with the GP3 HD)

```powershell
powershell -ExecutionPolicy Bypass -File .\install.ps1
```

Prerequisite: install **Gazepoint Control**, connect the GP3 HD to a USB 3.0
port, and confirm the OpenGaze API port is `4242` in Gazepoint Control.

### macOS / Linux (webcam + analysis)

```bash
bash install.sh
```

Both scripts install `uv` if needed, install Python 3.12, run `uv sync`, and
execute the offline test suite.

Manual equivalent:

```bash
uv sync
uv run fyp test
```

## Clickable launcher (macOS)

After running `bash install.sh` once:

1. Double-click **`FYP Launcher.app`** in the project folder.
2. A local control panel opens in your browser at `http://127.0.0.1:8765`.
3. Click **Calibrate**, then **Start reading task**. The existing OpenCV windows
   still open full-screen; the launcher just replaces the terminal commands.
4. Use **Stop current session** or press `ESC` in the OpenCV window when done.
   **Quit launcher** stops the local server.

The panel has webcam/Gazepoint modes, a stimulus-file picker, font/line-spacing
controls, a word-hit-margin field and a **Row lock** toggle. Settings are passed
straight to the same CLI code. If macOS blocks the unsigned app, right-click
**Open** once. Keep the `.app` next to the project folder; it uses the repo's
`uv` environment. On Windows, run `launch_fyp_windows.bat` instead.

## Commands

`uv run fyp ...` is the entry point (or just `fyp ...` if the venv is active):

| Command | Purpose |
|---|---|
| `fyp calibrate` | Gazepoint on-device calibration (Windows host) |
| `fyp gaze --stimulus data/sample_paragraph.txt` | Gazepoint gaze + word overlay |
| `fyp webcam --stimulus data/sample_paragraph.txt` | webcam head pose + gaze |
| `fyp both --stimulus data/sample_paragraph.txt` | webcam head pose + Gazepoint gaze |
| `fyp pursuit` | oculomotor moving-target trial (Gazepoint) |
| `fyp smoke` | both sensors, 8 s, headless |
| `fyp test` | offline test suite |
| `fyp-launcher` | clickable local control panel (usually started by `FYP Launcher.app`) |

Aliases: `cal`, `g`, `w`, `b`, `p`, `s`, `t`.

Preview smoothing: both overlays use an adaptive One Euro filter
(`--smooth`, 0..1; **lower = smoother**; webcam default `0.35`, Gazepoint
default `0.4`). The Gazepoint overlay also debounces the word highlight
(`--word-dwell-ms`, default `120`), and both previews use a short row lock
before resolving a word. These affect the preview and the derived word index
only — the raw gaze streams stay raw.

### Screen layout on a laptop

The webcam calibration and stimulus detect the main display automatically.
There is no need to pass `--screen-w/--screen-h`; they remain available as
overrides for an external monitor or a virtual desktop. The 9 calibration dots
sit at 8% / 50% / 92% of the display, so they reach the edges instead of forming
a central cluster. The reading passage uses 86% of the width (82% for Gazepoint)
and is centred vertically.

The reading text is deliberately large for word-level gaze resolution: the
default font is 1.5× the 900 px baseline (1.8 at 1080p), and line spacing is
2.2×. Override either with `--font-scale 1.6` / `--line-spacing 2.4` on
`fyp webcam`, `fyp gaze`, `fyp-webcam` or `fyp-gazepoint`; use a smaller column
with `--text-width` on the Gazepoint path if the lines feel too long.

Word hit-testing has its own auto margin: about **9 px horizontally / 20 px
vertically at 1080p**, derived from the font and line spacing so it fills the
gap without making adjacent words ambiguous. The nearest expanded word wins
(not the first one in reading order). Override both axes with
`--word-margin <px>` if your tracker needs a more forgiving or tighter hit
area. A value that is too large will confuse neighbouring words, so the auto
setting is the recommended baseline.

**Row lock** is on by default. It keeps word matching on the current text line
and only switches rows after a clear vertical movement (about 120 ms outside
the line). This avoids horizontal gaze jitter jumping to a neighbouring line.
Turn it off with `--no-row-lock` on `webcam`, `gaze`, `fyp-webcam` or
`fyp-gazepoint`, or with the **Row lock** checkbox in the launcher.

`fyp calibrate` now defaults to a **full-screen** 3×3 grid. Use
`fyp calibrate --area text` if you deliberately want the grid confined to the
reading column. After changing monitors or resolution, recalibrate:
`uv run fyp-webcam --calibrate` or `uv run fyp calibrate`.

The Gazepoint server can run on another machine:

```bash
uv run fyp calibrate --host 192.168.1.50
uv run fyp gaze --host 192.168.1.50 --stimulus data/sample_paragraph.txt
```

For valid word-level gaze, the stimulus display must be the display Gazepoint
Control calibrates against (i.e. the Windows-driven screen).

## LSL streams

| Stream | Channels | Rate |
|---|---|---|
| `FYP_WebcamGaze` | x_px, y_px, confidence, blink | 60 Hz nominal |
| `FYP_WebcamHeadPose` | pitch_down_deg, yaw_deg, roll_deg | 60 Hz nominal |
| `FYP_WordIndex` | word index (-1 = off/eligible) | 60 Hz nominal |
| `FYP_SwitchEvents` | 0 = MONITOR, 1 = PAPER | irregular |
| `FYP_GazePoint` | x_px, y_px, valid, pupil_diameter_px | 150 Hz nominal |

## Layout

```
src/fyp/webcam/      webcam pipeline (FaceMesh, calibration, switching, stimulus)
src/fyp/gazepoint/   Gazepoint OpenGaze client + LSL + CLI
src/fyp/pursuit/     moving-target trial (trajectories, plan, CSV, UI, runner)
src/fyp/cli.py       unified `fyp` entry point
src/fyp/launcher.py  local browser control panel
src/fyp/launcher_commands.py  pure launcher command builder
src/fyp/launcher_assets/      launcher HTML/CSS/JS
FYP Launcher.app     double-click macOS launcher
launch_fyp_windows.bat  Windows launcher
src/fyp/screen.py    cross-platform display-size detection
tests/               offline tests (97)
docs/                concept, proposal, paper chapters
install.sh           macOS/Linux setup
install.ps1          Windows setup
```

## Calibration and data

- Webcam calibration: `data/calibration.json` (personal; git-ignored).
- Gazepoint calibration lives in Gazepoint Control on the Windows host.
- `data/` is git-ignored except `data/sample_paragraph.txt`.

## Scope

Research prototype, not a diagnostic device. The study protocol and its
limitations are in `docs/ideas/eye-tracking-dysgraphia-copy-task.md`.
