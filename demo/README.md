# Demo pack — Follow the target (trial build)

Screens and a short product video for the occupational therapist review.

## Launch video

`fyp-pursuit-launch.mp4` — 22.5 s social cut, 1920×1080, 30 fps, H.264,
silent, captions burned in. GIF preview: `fyp-pursuit-launch.gif` (640 px).
Poster: `launch-poster.png`.

| Beat | Time | On screen |
| --- | --- | --- |
| Hook | 0.0–2.5 s | “A pen test shows the writing.” → “It cannot show the tracking.” |
| Product | 2.5–5.5 s | Main menu |
| Paths | 5.5–10.5 s | Paths 1–3: horizontal, vertical, diagonal; the target moves |
| Gaze | 10.5–16.5 s | Check tracking: target, gaze bubble, 1.4 s trail, x/y/valid/Hz |
| Capture | 16.5–19.5 s | Session captured: 115 s, 17,234 samples, 97.3% valid |
| Endcard | 19.5–22.5 s | “Follow the target.” / trial-build qualifier |

Built with Remotion in `demo/remotion/`; the brief and storyboard are in
`BRIEF.md`. The menu and summary beats are real UI renders, retimed with a slow
push-in; the moving target and gaze in the middle two beats are synthetic
animation, not a participant recording. No scores appear anywhere.

Rebuild:

```powershell
cd demo/remotion
bun install
bunx remotion render Launch out/launch.mp4 --codec=h264 --crf=18
```

## Long interface walkthrough

`fyp-pursuit-demo.mp4` — 31.8 s, 1920×1080, 30 fps, H.264, silent.

Sequence: intro → menu → path select → tracking check → countdown → the five
paths (3 s each) → session summary → what the build records. Every frame is
labelled **Demo mode · synthetic gaze**; the gaze in the video is generated
(target + 90 ms lag + noise), not a recording of a person.

## Screens

| File | What it is |
| --- | --- |
| `evidence-overview.png` | Four key screens on one sheet |
| `menu.png` | Main menu |
| `check-tracking.png` | Live gaze bubble + trail over the grid |
| `session.png` | A path running with the therapist gaze overlay |
| `summary.png` | Session captured, sample counts, file path |
| `live-menu.png` | Full-screen capture of the app running |
| `live-countdown.png` | Live capture, countdown |
| `live-session.png` | Live capture, horizontal path |
| `live-summary.png` | Live capture, summary |
| `live-gaze-test.png` | Live capture, tracking check |

The `live-*.png` files are grabs of the real fullscreen app on the development
display (3440×1440, so the 1920×1080 frame is scaled). On the Gazepoint display
it renders 1:1.

## Capture evidence

`sample-capture.csv` is a demo session with the same schema the trial writes:

```
t_s, phase, path, target_x_px, target_y_px, gaze_x_px, gaze_y_px, valid, pupil_px
```

- 1,430 rows, five paths, 286 rows each
- ~143 Hz, 97.8% valid gaze
- target computed at each sample's timestamp

First row:

```
3.0933,path,horizontal,1066.58,540.00,961.01,545.63,1,3.200
```

## The tracking check

Menu → **Check tracking** (or `--test-gaze`) opens a screen with a live gaze
bubble, a 1.4 s fading trail, a faint 10% grid, and a readout:
`x, y, valid %, measured Hz`. `Esc` returns to the menu. In a session, `G`
toggles the same gaze marker for the therapist.

## Reproduce

```powershell
uv run fyp-pursuit --demo                 # interface, synthetic gaze
uv run fyp-pursuit --demo --test-gaze     # tracking check only
uv run fyp-pursuit --demo --headless --duration 2   # 5-path capture

uv run --with pillow python tools/make_pursuit_demo.py
uv run --with pillow python tools/make_pursuit_evidence.py
```

On the tracker rig, drop `--demo`; the bubble then shows the GP3 HD gaze.

## Honest note

The live captures prove the app runs and the screens are the product. The video
and sample CSV use synthetic gaze so the interface can be reviewed without a
participant. No clinical claim should be read into either.
