# AI Physical Therapy — prototype (Level 1 MVP, Python)

A working demo of the core pipeline from the technical guide:

```
camera → MediaPipe Pose → smoothing (One-Euro) → joint angle → rep counter (two thresholds)
       → error rules (live + end of rep) → feedback on screen (+ voice) → session report (JSON)
```

No machine learning yet. Everything here is rules and maths, so it works on day one.
The ML models (chapters 15–18 of the guide) will plug in later at the "error rules" step.

## Setup (once)

```bash
pip install -r requirements.txt
python download_model.py full      # MediaPipe pose model (~9 MB) into models/
```

## Run

```bash
python run_demo.py                                      # deep squat, webcam 0
python run_demo.py --exercise shoulder_abduction --side right --voice
python run_demo.py --exercise elbow_flexion
python run_demo.py --source my_video.mp4 --save-video out.mp4   # analyse a recorded video
python run_demo.py --model lite                         # faster on weak laptops
```

Keys: **q** quit · **r** reset · **v** voice on/off · **space** pause.
When you quit, a summary is printed and a report is saved in `reports/`.

| Exercise | Camera | Measured angle | Errors checked |
|---|---|---|---|
| `squat` | side | knee (hip–knee–ankle) | not deep enough, chest drops forward, too fast |
| `shoulder_abduction` | front | shoulder (hip–shoulder–elbow) | arm not high enough, leaning sideways, shoulder shrug, too fast |
| `elbow_flexion` | side | elbow (shoulder–elbow–wrist) | not bent enough, upper arm moves, body swing, too fast |

## How it works (files)

| File | What it does | Guide chapter |
|---|---|---|
| `pt_demo/pose.py` | MediaPipe Pose Landmarker → 33 points in pixels + visibility | 6 |
| `pt_demo/filters.py` | One-Euro filter to remove jitter | 7 |
| `pt_demo/geometry.py` | joint angle (arccos formula), trunk tilt | 9 |
| `pt_demo/counter.py` | rep state machine with two threshold lines (hysteresis) | 10 |
| `pt_demo/rules.py` | live checks (trunk lean, shrug, arm drift) and end-of-rep checks (range, speed), penalty score | 18–19 |
| `pt_demo/session.py` | per-rep results, weighted session score, JSON report | 19 |
| `pt_demo/tracker.py` | joins everything; no camera code, so it can be tested | 3 |
| `pt_demo/feedback.py` | one message at a time, priority + cool-down, Windows voice | 22 |
| `pt_demo/overlay.py` | skeleton, angle, counter, progress bar, banner | 22 |
| `exercises/*.json` | the knowledge base: angles, thresholds, errors, weights, EN/AR messages | 21 |

## Add a new exercise

Copy one JSON file in `exercises/`, change the three angle points, the direction (`increase`/`decrease`),
the rest / enter / exit / target angles and the error rules. No Python changes are needed.
Rule types: `rom` (target not reached), `too_fast` (rep shorter than `min_seconds`),
`metric_max` (a live measurement passes `threshold`: `trunk_tilt`, `trunk_tilt_change`,
`shoulder_elevation`, `upper_arm_drift`).

## Tests (no camera needed)

```bash
python tests/test_logic.py
```

Simulated people do good and bad reps; the tests check the counts and the detected errors.

## Troubleshooting

- **The window does not open / `cv2.imshow` "not implemented":** a "headless" OpenCV is shadowing the normal one.
  Run `pip uninstall -y opencv-python-headless`, then `pip install --force-reinstall opencv-contrib-python`.
- **Slow (under 20 FPS):** use `--model lite`, or close other programs using the camera.
- **No reps counted:** check that the whole body part is visible and that you stand as the exercise's camera view says.

## Important

- **All thresholds and weights are examples.** A physiotherapist must confirm them before use with patients.
- The video is processed on this computer and never saved, unless you pass `--save-video`.
- On-screen text is English because OpenCV cannot draw Arabic letters. The Arabic messages are
  already in the JSON files and will be shown in the web version.
- A 2D camera only measures angles that face it: use the camera view written for each exercise.
