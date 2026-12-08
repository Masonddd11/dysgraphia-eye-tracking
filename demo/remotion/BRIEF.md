# Launch video — brief and storyboard

## Product

**Follow the target** — a trial build of a digitised occupational-therapy
oculomotor task. The patient follows a moving target on the Gazepoint display;
the rig records synchronized target and gaze. Built for therapist review; it
records, it does not score.

## Audience

Occupational therapists and the FYP supervisor reviewing the pivot. They know
the physical pen-tracking test; they need to recognise it on screen in seconds.

## Launch copy

- Headline: **Follow the target.**
- Tagline: **Oculomotor screening for therapist review.**
- Supporting: The OT pen-tracking task, digitised. Five clinical paths. Target
  and gaze, already aligned. One CSV per session.
- Honest qualifier: **Trial build · no scores yet.**

## Brand tokens (from `src/fyp/pursuit/theme.py`)

| Token | Value |
| --- | --- |
| Paper | `#F6F5F2` → `#EFEDE7` |
| Ink | `#19191B` |
| Muted | `#67676C` |
| Hairline | `#E2DED6` |
| Teal accent | `#105357` |
| Teal soft | `#E8F1F0` |
| Gaze mark | `#AA3228` |
| Type | Segoe UI (regular / semibold / light) |
| Radii | 24–26 px panels, 18 px pills |

## Real UI copy used

Menu: Start full session · Practise one path · Check tracking · Calibrate
tracker · How to run it · Quit. Screen labels: “Check tracking”, “Path 1 of 5”,
“Horizontal”, “Session captured”, “Valid gaze”, “Session”, “Recorded”,
“Samples”, “File”. No invented labels.

## Asset sources

- `public/menu.png` — real UI render, 1920×1080 (`data/screens/01-menu.png`)
- `public/summary.png` — real UI render (`data/screens/07-summary.png`)
- Scene 3 and 4 are rebuilt from the same tokens and copy so the target and
  gaze bubble can move.

## Storyboard

| Beat | Time | Visual | Text overlay |
| --- | --- | --- | --- |
| 1 Hook | 0.0–2.5 s | Paper; a pen stroke draws across the lower right | “A pen test shows the writing.” / “It cannot show the tracking.” |
| 2 Product | 2.5–5.5 s | Full-bleed menu UI, slow 2% push-in | “The OT task, digitised.” |
| 3 Paths | 5.5–10.5 s | Session screen rebuilt; target sweeps horizontally; time and progress run | “Five clinical paths.” / Horizontal · Vertical · Diagonal · H-pattern · Circle |
| 4 Hero | 10.5–16.5 s | Check-tracking screen; gaze bubble + fading trail moves; readout updates | “See where the patient is looking.” / “Live gaze and a trail, before every session.” |
| 5 Capture | 16.5–19.5 s | Summary UI; panel on the left | “Target and gaze, already aligned.” / “One CSV per session · 150 Hz” |
| 6 Endcard | 19.5–22.0 s | Paper | “Follow the target.” / “Oculomotor screening for therapist review.” / “Trial build · no scores yet.” |

## Constraints

- 1920×1080, 30 fps, ~22 s, silent, captions burned in.
- Product appears at 2.5 s (before the 3 s rule).
- Every caption ≥ 30 px at 1080 (≥ 20 px at 720).
- One differentiating beat: the live gaze bubble; it gets the longest scene.
- No invented features, no clinical claims, no scores shown.
