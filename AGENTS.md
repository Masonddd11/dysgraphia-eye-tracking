# AGENTS.md

Instructions for OpenCode agents working in this repo.

## Project

Final-year project (FYP): science-first dysgraphia screening study. **Pivoted Dec 2026** from the eye-tracking copy task to a digitised occupational-therapy oculomotor task (moving target + Gazepoint pursuit capture); the copy-task modules remain in the repo but are dormant. Concept doc for the earlier design: `docs/ideas/eye-tracking-dysgraphia-copy-task.md`. The Python sensor/analysis package is the priority; treat any future frontend work as secondary.

Real structure landed 2026-09-08 (V1 webcam module); Gazepoint GP3 HD adapter landed 2026-10-26. Commands:

- Sync env: `uv sync`
- Clickable launcher: `uv run fyp-launcher` (local browser control panel on `127.0.0.1:8765`; macOS wrapper `FYP Launcher.app`, Windows `launch_fyp_windows.bat`). The wrapper resolves `uv`, sets `FYP_ROOT`, and starts the same CLI subprocesses.
- Tests: `uv run pytest -q` (97 offline tests: gaze calibration math, display layout, row/line lock, switch detector, head-pose extraction, stimulus layout + word lookup/margins, preview smoothing, OpenGaze protocol codec, launcher command construction, pursuit trajectories/session timing/CSV rows, display pacing, live painters)
- Webcam smoke (stats only): `uv run fyp-webcam --headless --duration 8`
- Webcam live preview (HUD + gaze dot): `uv run fyp-webcam --calibration data/calibration.json`
- Copy-task stimulus + word-level gaze overlay: `uv run fyp-webcam --calibration data/calibration.json --stimulus data/sample_paragraph.txt`
- 9-point gaze calibration: `uv run fyp-webcam --calibrate --out data/calibration.json` (auto-detects the display; `--screen-w/--screen-h` are optional overrides)
- Gazepoint calibration (GP3 HD, requires Gazepoint Control): `uv run fyp-gazepoint --calibrate`
- Gazepoint gaze smoke to LSL (150 Hz): `uv run fyp-gazepoint --headless --duration 8`
- Gazepoint copy-task overlay: `uv run fyp-gazepoint --stimulus data/sample_paragraph.txt`
- Oculomotor pursuit trial (therapist approval build): `uv run fyp-pursuit` (fullscreen menu; `--test-gaze` opens the live gaze-bubble check; `--demo` without a tracker; `--headless --duration 5` for a capture test; `--screens <dir>` renders the UI to PNGs)
- Shortcuts (console script `fyp`, after `uv sync`): `uv run fyp calibrate` / `gaze` / `webcam` / `both` / `pursuit` / `smoke` / `test` (aliases `cal g w b p s t`). `fyp both --stimulus <FILE>` shows the Gazepoint overlay while the webcam records head pose; children run on the current interpreter, so no uv reinstall race.

Module boundaries: `src/fyp/webcam/` — `landmarks.py` (FaceMesh + solvePnP head pose), `gaze.py` (calibration math, pure), `switching.py` (hysteresis/dwell state machine, pure), `stimulus.py` (paragraph word-wrap layout + gaze→word resolution, pure), `rowlock.py` (hysteresis row lock for word matching, pure), `lsl.py` (four outlets: FYP_WebcamGaze / FYP_WebcamHeadPose / FYP_WordIndex / FYP_SwitchEvents), `cli.py` (run loop + fullscreen stimulus overlay). Pure modules must stay numpy-only and unit-tested; hardware paths are verified by live smoke runs. `src/fyp/smoothing.py` — adaptive One Euro preview filter + word dwell + line lock helper (pure, display/derived-index only; never applied to LSL gaze). `src/fyp/screen.py` — cross-platform display size detection for fullscreen views. `src/fyp/launcher.py` / `launcher_commands.py` — local browser launcher and its pure command builder. `src/fyp/gazepoint/` — `protocol.py` (OpenGaze XML codec + POG fraction→px, pure), `client.py` (TCP client + on-device calibration), `lsl.py` (FYP_GazePoint: x_px, y_px, valid, pupil), `cli.py` (run loop + overlay). `src/fyp/pursuit/` — `paths.py` (five target trajectories, pure), `plan.py` (countdown/path/rest timing, pure), `log.py` (synchronized CSV rows), `display.py` (panel size + frame pacing, pure), `ui.py` (OpenCV screens), `app.py` (Gazepoint runner, demo mode, therapist menu). The Gazepoint supplies gaze only; monitor↔paper switching stays on the webcam head-pose stream. The copy-task stimulus/word-index path is legacy for this pivot: keep it working, but new screening work goes through `pursuit`.

Quirks:

- `mediapipe` is pinned `>=0.10.14,<0.10.15` — 0.10.15+ removed the legacy `mp.solutions` API this module uses.
- Two concurrent `uv run` processes can race on the per-run package reinstall and corrupt imports; use `uv run --no-sync` for the second concurrent process (e.g. an LSL consumer alongside the producer).
- Head-pitch contract: `pitch_down_deg` is POSITIVE when nose goes down; switch thresholds `--enter-deg/--exit-deg/--dwell-ms` operate on it.
- macOS: first camera use needs Camera permission granted to the terminal app.
- Gazepoint: Gazepoint Control (the OpenGaze server) is Windows-only ("Mac and Linux are not supported at this time" per Gazepoint). On macOS the adapter must point at a server on a Windows PC/VM via `--host <ip>`; the GP3 HD must be USB-attached to that Windows host, and the stimulus/calibration display must be the display that host drives. POG coordinates are screen fractions (0..1); the device's calibration is separate from the webcam `data/calibration.json`.
- Pursuit: the target animation must run on the display Gazepoint calibrates against. Device `TIME` is mapped to the host clock by the median receipt offset before a sample is logged; the trial writes `(target, gaze)` rows only — no scoring in this phase.
- Pursuit rendering: the frame is drawn at the physical panel size (`display.screen_size()`), because OpenCV stretches whatever it is given to the window and a 1080p frame on a 1440p/21:9 panel is soft and oval. Never pace the loop with `cv2.waitKey(ms)`: on Windows it sleeps a full ~15 ms timer tick even for 1 ms. Poll with `cv2.pollKey()` and sleep to the deadline (`display.Pacer`); default 60 Hz, `--fps` overrides.

## Toolchain (owner-locked)

- Python: always use `uv` (`uv run`, `uv add`, `uv sync`). Never pip / venv / requirements.txt workflows.
- JavaScript/TypeScript: always use `bun` (`bun install`, `bun add`, `bun run`). Never npm / yarn / pnpm.
