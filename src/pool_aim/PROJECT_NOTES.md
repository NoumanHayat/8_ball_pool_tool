# Pool Aim: notes (read this and CHANGES.md before changing anything)

A Python/Qt overlay that draws the predicted ball path from cue power, plus tools that measure real shots.

| File | Job |
|---|---|
| app.py | the overlay |
| shot_power.py | cue ball physics and fitted values |
| table_shape.py | cushions, jaws, pockets, yellow line |
| trajectory_box2d.py | optional Box2D engine with two balls |
| vision.py, best.pt | finding balls |
| shot_recorder.py, record_video.py | record cue ball shots |
| ball_tracker.py, track_video.py | track all balls, log predicted vs real |

Units: table width = 32, ball width = 1. Log speeds are units per second (= shot_power speed x 1.667).

Run: `PYTHONPATH=src python3 -m pool_aim.track_video myvideo.mp4`, then read tracking/summary.md and shot_log.csv.

Known problems
- Predictions drift with distance and number of bounces.
- BALL_E (ball-to-ball bounciness, 0.95) has not been fitted. Spin after ball hits is not modelled.
- The live overlay does not track all balls; only the video tool does.
- Colour detection (--colour) can jump near cushions and other balls, and can mistake the cue stick for a ball.
- Cue strike is predicted only when the aim ring (angle) or power bar (speed) is seen.
