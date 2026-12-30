# Pool Aim

A Python/Qt overlay for a pool game on screen. It draws aim lines and predicts where the balls will go, using cue power, cushions, cloth friction and ball-to-ball hits.

## Install

You need Python 3.9 or newer.

```bash
pip3 install PyQt5 numpy opencv-python mss pynput
```

Optional:

| Package | What it adds |
|---|---|
| `ultralytics` | AI ball finder using `best.pt` (needed for full Auto prediction) |
| `Box2D` | Second physics engine for bank and React lines |
| `scipy` | Used by some of the tools |

Put `best.pt` in `src/pool_aim/` or `src/pool_aim/models/`, or set `POOL_AIM_MODEL=/path/to/best.pt`.

On macOS, allow your Terminal under **System Settings → Privacy & Security** for Screen Recording, Accessibility and Input Monitoring, then restart it.

## Run

From the project folder (the one that contains `src`):

```bash
python3 dev.py -m pool_aim           # restarts when you change a Python file
PYTHONPATH=src python3 -m pool_aim   # normal run
```

The overlay starts hidden. Press **F7** to show it, and **F1** for the key list.

Options: `--fullscreen`, `--reset-config`.

## First use

1. Press **F** to fit the table and power box, or adjust them by hand.
2. Press **Enter** to lock the table.
3. Press **Z** to turn on the power box. Without a power reading, lines are straight and do not show speed.

## Shot modes

| Mode | How to place the circles |
|---|---|
| Bank / double bank (settings, F2) | **W** on the white ball, **C** on the target ball, **8** where the target should go |
| React shot (**E**) | **C** on the white ball, **A** for the angle, **T** on the target ball |

React shot is on by default and hides bank and double bank.

## Prediction

| Setting | Result |
|---|---|
| A off, D off | No extra prediction |
| **A** on, with bank, double bank or React | Adds the white ball's path after it hits the target |
| **A** on, those three off | Paths of every ball that moves |
| **D** on (A on or off) | White ball only |

In full mode, press **P** after each shot so the new ball positions are read.

**T** switches the ball-wide colour and side lines on and off. With T off you see thin lines.

## Main keys

| Key | Action |
|---|---|
| F7 / F8 | Show or hide the overlay / click through to the game |
| F2 | Settings |
| Enter | Lock or unlock the table |
| 1–6 | Send the last moved circle to a pocket |
| I, J, K, L then 1–6 | Bank off the top, left, bottom or right cushion |
| O / P | Auto-target from the game's line |
| U / H | Re-aim once / keep re-aiming |
| `[` `]` | Nudge the aim |
| `,` `.` | Smaller or bigger overlay balls |
| W | Snap onto the white ball |
| G / N | Ghost ball / pocket glow |
| Q | AI ball finder on or off |
| S / F9 | Screenshot |
| R | Reset (records one shot when the recorder is on) |
| V | Continuous recording (recorder on) |
| Ctrl+S / Ctrl+L | Save or load settings |
| Esc | Cancel, then quit |

## Files

| File | Job |
|---|---|
| `app.py` | The overlay |
| `all_predict.py` | Auto and cue-ball-only prediction |
| `ball_physics.py` | All balls: rolling, cushions, pockets, hits |
| `shot_power.py` | Cue ball physics and fitted values |
| `table_shape.py` | Cushions, jaws and pockets |
| `trajectory_box2d.py` | Optional Box2D engine |
| `vision.py`, `best.pt` | Finding balls |
| `shot_recorder.py`, `record_video.py` | Recording shots |
| `ball_tracker.py`, `track_video.py` | Tracking balls in a video and comparing with the prediction |

To check predictions against a video:

```bash
PYTHONPATH=src python3 -m pool_aim.track_video myvideo.mp4
```

Then read `tracking/summary.md` and `shot_log.csv`.

## Limits

- Predictions drift more with long shots and several cushion hits.
- Ball-to-ball bounce (`BALL_E = 0.95` in `ball_physics.py`) has not been fitted to enough recorded hits.
- A small aim error changes thin cuts a lot.
- Ball positions are only as good as the AI detection.

Read `PROJECT_NOTES.md` and `CHANGES.md` before changing tracking or physics.