# Changes

Raise CODE_VERSION in track_video.py with every change to tracking or physics, then add an entry here:
date, version, what changed (old -> new value), why, and the test result before and after. Keep failures too.

## 1.1 - 2026-12-28
- New: ball_tracker.py and track_video.py. Follow every ball in a video; log predicted vs real angle and speed.
- New: the printed logo on the practice table is ignored (anything in the cloth's own colour).
- Test (made-up 60 fps video, colour detection, not the AI model): cushion angle error 0.2-0.8 degrees;
  ball-to-ball angle error 4-7 degrees, mostly from position noise near contact.
- Not tested: a real game recording, or detection with best.pt.

## 1.0 - 2026-12-27/28
- Pockets: removed the invisible wall across pocket mouths; added solid jaws.
  Recorded shots: correct pocket 11 -> 19 of 32, false pots 35 -> 28 of 182.
- Tried: jaw corners rounded to NOSE_R 25. Worse (19 -> 14 of 32). NOSE_R 50 and above were no better.
- Jaws fitted to a game screenshot: SIDE_MOUTH 47 -> 45, SIDE_BACK 38, NOSE_R 8.
  Correct pocket 16 of 32, false pots 19, average path error 1.19 (pointed jaws: 19, 28, 1.30).
- Yellow line: now shows where the ball centre hits; settings HIT_SHARP and HIT_LENGTH (drawing only).
- shot_power.py: about 17 ms -> 1 ms per path, same results.
- Tried: tuning the physics values on two thirds of the recorded shots. No real gain on the other third
  (typical path error 1.42 -> 1.36, stop point 2.70 -> 2.84), so the values were NOT changed.


# Changes

Raise CODE_VERSION in track_video.py with every change to tracking or physics, then add an entry here:
date, version, what changed (old -> new value), why, and the test result before and after. Keep failures too.

## 1.3 (2026-12-28): the R recorder tracks all balls

- New `all_balls.py`: after each recorded shot, finds every ball in the same pictures (best.pt, colour
  search for balls the model misses), skips the practice-table logo and writes
  `recordings/all_balls/<shot>/paths.jpg`, `tracked.mp4`, `balls.json` and `recordings/all_balls/shot_log.csv`.
- `ball_tracker.py`: now works with the project's own `table_shape.py` and `shot_power.py`; a ball that
  was standing still may be picked up again further away (fast first movement).
- `shot_recorder.py`: calls `all_balls.py` after the white-ball analysis; the status line shows how many
  balls were found and moved. The white-ball JSON files are unchanged.
- Tested on a made-up video only, not on real game footage or with best.pt.

## 1.2 - 2026-12-28
- Fixed: a video with several shots was logged as one shot (unchanged pictures were skipped before the
  end-of-shot check). Made-up two-shot video: 1 shot -> 2 shots.
- Known gap: a full ball hit that barely changes direction is not split from the stretch before it.

## 1.1 - 2026-12-28
- New: ball_tracker.py and track_video.py. Follow every ball in a video; log predicted vs real angle and speed.
- New: the printed logo on the practice table is ignored (anything in the cloth's own colour).
- Test (made-up 60 fps video, colour detection, not the AI model): cushion angle error 0.2-0.8 degrees;
  ball-to-ball angle error 4-7 degrees, mostly from position noise near contact.
- Not tested: a real game recording, or detection with best.pt.

## 1.0 - 2026-12-27/28
- Pockets: removed the invisible wall across pocket mouths; added solid jaws.
  Recorded shots: correct pocket 11 -> 19 of 32, false pots 35 -> 28 of 182.
- Tried: jaw corners rounded to NOSE_R 25. Worse (19 -> 14 of 32). NOSE_R 50 and above were no better.
- Jaws fitted to a game screenshot: SIDE_MOUTH 47 -> 45, SIDE_BACK 38, NOSE_R 8.
  Correct pocket 16 of 32, false pots 19, average path error 1.19 (pointed jaws: 19, 28, 1.30).
- Yellow line: now shows where the ball centre hits; settings HIT_SHARP and HIT_LENGTH (drawing only).
- shot_power.py: about 17 ms -> 1 ms per path, same results.
- Tried: tuning the physics values on two thirds of the recorded shots. No real gain on the other third
  (typical path error 1.42 -> 1.36, stop point 2.70 -> 2.84), so the values were NOT changed.
  # Changes

Raise CODE_VERSION in track_video.py with every change to tracking or physics, then add an entry here:
date, version, what changed (old -> new value), why, and the test result before and after. Keep failures too.

## 1.1 - 2026-12-28
- New: ball_tracker.py and track_video.py. Follow every ball in a video; log predicted vs real angle and speed.
- New: the printed logo on the practice table is ignored (anything in the cloth's own colour).
- Test (made-up 60 fps video, colour detection, not the AI model): cushion angle error 0.2-0.8 degrees;
  ball-to-ball angle error 4-7 degrees, mostly from position noise near contact.
- Not tested: a real game recording, or detection with best.pt.

## 1.0 - 2026-12-27/28
- Pockets: removed the invisible wall across pocket mouths; added solid jaws.
  Recorded shots: correct pocket 11 -> 19 of 32, false pots 35 -> 28 of 182.
- Tried: jaw corners rounded to NOSE_R 25. Worse (19 -> 14 of 32). NOSE_R 50 and above were no better.
- Jaws fitted to a game screenshot: SIDE_MOUTH 47 -> 45, SIDE_BACK 38, NOSE_R 8.
  Correct pocket 16 of 32, false pots 19, average path error 1.19 (pointed jaws: 19, 28, 1.30).
- Yellow line: now shows where the ball centre hits; settings HIT_SHARP and HIT_LENGTH (drawing only).
- shot_power.py: about 17 ms -> 1 ms per path, same results.
- Tried: tuning the physics values on two thirds of the recorded shots. No real gain on the other third
  (typical path error 1.42 -> 1.36, stop point 2.70 -> 2.84), so the values were NOT changed.


# Changes

Raise CODE_VERSION in track_video.py with every change to tracking or physics, then add an entry here:
date, version, what changed (old -> new value), why, and the test result before and after. Keep failures too.

## 1.4 - 2026-12-29
- New `ball_physics.py`: all balls use the fitted cloth, spin and cushion values from shot_power.py; balls hit
  each other at the exact touch point (BALL_E 0.95, unchanged). Replaces the simpler loop in all_predict.py.
- With A on, bank / double bank / React cue-only lines are hidden and the all-ball paths are drawn instead.
- A reads the balls when switched on; auto re-aim (H) re-reads them. Balls in pockets and the ghost circle are
  no longer counted as balls. Moving the aim circles overrides the old ghost position.
- Test, shot_20261228_192150 (one ball hit): target direction -136 deg predicted, -128 real with the recorded aim;
  -128 with the aim turned 0.55 deg, and both balls then stop within 3 units. One shot only, not a general fit.

## 1.3 (2026-12-28): the R recorder tracks all balls

- New `all_balls.py`: after each recorded shot, finds every ball in the same pictures (best.pt, colour
  search for balls the model misses), skips the practice-table logo and writes
  `recordings/all_balls/<shot>/paths.jpg`, `tracked.mp4`, `balls.json` and `recordings/all_balls/shot_log.csv`.
- `ball_tracker.py`: now works with the project's own `table_shape.py` and `shot_power.py`; a ball that
  was standing still may be picked up again further away (fast first movement).
- `shot_recorder.py`: calls `all_balls.py` after the white-ball analysis; the status line shows how many
  balls were found and moved. The white-ball JSON files are unchanged.
- Tested on a made-up video only, not on real game footage or with best.pt.

## 1.2 - 2026-12-28
- Fixed: a video with several shots was logged as one shot (unchanged pictures were skipped before the
  end-of-shot check). Made-up two-shot video: 1 shot -> 2 shots.
- Known gap: a full ball hit that barely changes direction is not split from the stretch before it.

## 1.1 - 2026-12-28
- New: ball_tracker.py and track_video.py. Follow every ball in a video; log predicted vs real angle and speed.
- New: the printed logo on the practice table is ignored (anything in the cloth's own colour).
- Test (made-up 60 fps video, colour detection, not the AI model): cushion angle error 0.2-0.8 degrees;
  ball-to-ball angle error 4-7 degrees, mostly from position noise near contact.
- Not tested: a real game recording, or detection with best.pt.

## 1.0 - 2026-12-27/28
- Pockets: removed the invisible wall across pocket mouths; added solid jaws.
  Recorded shots: correct pocket 11 -> 19 of 32, false pots 35 -> 28 of 182.
- Tried: jaw corners rounded to NOSE_R 25. Worse (19 -> 14 of 32). NOSE_R 50 and above were no better.
- Jaws fitted to a game screenshot: SIDE_MOUTH 47 -> 45, SIDE_BACK 38, NOSE_R 8.
  Correct pocket 16 of 32, false pots 19, average path error 1.19 (pointed jaws: 19, 28, 1.30).
- Yellow line: now shows where the ball centre hits; settings HIT_SHARP and HIT_LENGTH (drawing only).
- shot_power.py: about 17 ms -> 1 ms per path, same results.
- Tried: tuning the physics values on two thirds of the recorded shots. No real gain on the other third
  (typical path error 1.42 -> 1.36, stop point 2.70 -> 2.84), so the values were NOT changed.

  # Changes

Raise CODE_VERSION in track_video.py with every change to tracking or physics, then add an entry here:
date, version, what changed (old -> new value), why, and the test result before and after. Keep failures too.

## 1.1 - 2026-12-28
- New: ball_tracker.py and track_video.py. Follow every ball in a video; log predicted vs real angle and speed.
- New: the printed logo on the practice table is ignored (anything in the cloth's own colour).
- Test (made-up 60 fps video, colour detection, not the AI model): cushion angle error 0.2-0.8 degrees;
  ball-to-ball angle error 4-7 degrees, mostly from position noise near contact.
- Not tested: a real game recording, or detection with best.pt.

## 1.0 - 2026-12-27/28
- Pockets: removed the invisible wall across pocket mouths; added solid jaws.
  Recorded shots: correct pocket 11 -> 19 of 32, false pots 35 -> 28 of 182.
- Tried: jaw corners rounded to NOSE_R 25. Worse (19 -> 14 of 32). NOSE_R 50 and above were no better.
- Jaws fitted to a game screenshot: SIDE_MOUTH 47 -> 45, SIDE_BACK 38, NOSE_R 8.
  Correct pocket 16 of 32, false pots 19, average path error 1.19 (pointed jaws: 19, 28, 1.30).
- Yellow line: now shows where the ball centre hits; settings HIT_SHARP and HIT_LENGTH (drawing only).
- shot_power.py: about 17 ms -> 1 ms per path, same results.
- Tried: tuning the physics values on two thirds of the recorded shots. No real gain on the other third
  (typical path error 1.42 -> 1.36, stop point 2.70 -> 2.84), so the values were NOT changed.


# Changes

Raise CODE_VERSION in track_video.py with every change to tracking or physics, then add an entry here:
date, version, what changed (old -> new value), why, and the test result before and after. Keep failures too.

## 1.5 - 2026-12-29
- app.py rebuilt from the old system; Auto prediction (A) is an optional layer, off by default.
- A on with bank / double bank / React: their lines are unchanged, only the white ball after the hit is added.
  A on with all three off: all ball paths. Removed from 1.4: key 0, M shot log, P/O/U location files.
- Test: with A off the overlay renders pixel-identical to the old system in the tested modes. Not run on a live game.

## 1.4 - 2026-12-29
- New `ball_physics.py`: all balls use the fitted cloth, spin and cushion values from shot_power.py; balls hit
  each other at the exact touch point (BALL_E 0.95, unchanged). Replaces the simpler loop in all_predict.py.
- With A on, bank / double bank / React cue-only lines are hidden and the all-ball paths are drawn instead.
- A reads the balls when switched on; auto re-aim (H) re-reads them. Balls in pockets and the ghost circle are
  no longer counted as balls. Moving the aim circles overrides the old ghost position.
- Test, shot_20261228_192150 (one ball hit): target direction -136 deg predicted, -128 real with the recorded aim;
  -128 with the aim turned 0.55 deg, and both balls then stop within 3 units. One shot only, not a general fit.

## 1.3 (2026-12-28): the R recorder tracks all balls

- New `all_balls.py`: after each recorded shot, finds every ball in the same pictures (best.pt, colour
  search for balls the model misses), skips the practice-table logo and writes
  `recordings/all_balls/<shot>/paths.jpg`, `tracked.mp4`, `balls.json` and `recordings/all_balls/shot_log.csv`.
- `ball_tracker.py`: now works with the project's own `table_shape.py` and `shot_power.py`; a ball that
  was standing still may be picked up again further away (fast first movement).
- `shot_recorder.py`: calls `all_balls.py` after the white-ball analysis; the status line shows how many
  balls were found and moved. The white-ball JSON files are unchanged.
- Tested on a made-up video only, not on real game footage or with best.pt.

## 1.2 - 2026-12-28
- Fixed: a video with several shots was logged as one shot (unchanged pictures were skipped before the
  end-of-shot check). Made-up two-shot video: 1 shot -> 2 shots.
- Known gap: a full ball hit that barely changes direction is not split from the stretch before it.

## 1.1 - 2026-12-28
- New: ball_tracker.py and track_video.py. Follow every ball in a video; log predicted vs real angle and speed.
- New: the printed logo on the practice table is ignored (anything in the cloth's own colour).
- Test (made-up 60 fps video, colour detection, not the AI model): cushion angle error 0.2-0.8 degrees;
  ball-to-ball angle error 4-7 degrees, mostly from position noise near contact.
- Not tested: a real game recording, or detection with best.pt.

## 1.0 - 2026-12-27/28
- Pockets: removed the invisible wall across pocket mouths; added solid jaws.
  Recorded shots: correct pocket 11 -> 19 of 32, false pots 35 -> 28 of 182.
- Tried: jaw corners rounded to NOSE_R 25. Worse (19 -> 14 of 32). NOSE_R 50 and above were no better.
- Jaws fitted to a game screenshot: SIDE_MOUTH 47 -> 45, SIDE_BACK 38, NOSE_R 8.
  Correct pocket 16 of 32, false pots 19, average path error 1.19 (pointed jaws: 19, 28, 1.30).
- Yellow line: now shows where the ball centre hits; settings HIT_SHARP and HIT_LENGTH (drawing only).
- shot_power.py: about 17 ms -> 1 ms per path, same results.
- Tried: tuning the physics values on two thirds of the recorded shots. No real gain on the other third
  (typical path error 1.42 -> 1.36, stop point 2.70 -> 2.84), so the values were NOT changed.

  # Changes

Raise CODE_VERSION in track_video.py with every change to tracking or physics, then add an entry here:
date, version, what changed (old -> new value), why, and the test result before and after. Keep failures too.

## 1.1 - 2026-12-28
- New: ball_tracker.py and track_video.py. Follow every ball in a video; log predicted vs real angle and speed.
- New: the printed logo on the practice table is ignored (anything in the cloth's own colour).
- Test (made-up 60 fps video, colour detection, not the AI model): cushion angle error 0.2-0.8 degrees;
  ball-to-ball angle error 4-7 degrees, mostly from position noise near contact.
- Not tested: a real game recording, or detection with best.pt.

## 1.0 - 2026-12-27/28
- Pockets: removed the invisible wall across pocket mouths; added solid jaws.
  Recorded shots: correct pocket 11 -> 19 of 32, false pots 35 -> 28 of 182.
- Tried: jaw corners rounded to NOSE_R 25. Worse (19 -> 14 of 32). NOSE_R 50 and above were no better.
- Jaws fitted to a game screenshot: SIDE_MOUTH 47 -> 45, SIDE_BACK 38, NOSE_R 8.
  Correct pocket 16 of 32, false pots 19, average path error 1.19 (pointed jaws: 19, 28, 1.30).
- Yellow line: now shows where the ball centre hits; settings HIT_SHARP and HIT_LENGTH (drawing only).
- shot_power.py: about 17 ms -> 1 ms per path, same results.
- Tried: tuning the physics values on two thirds of the recorded shots. No real gain on the other third
  (typical path error 1.42 -> 1.36, stop point 2.70 -> 2.84), so the values were NOT changed.


# Changes

Raise CODE_VERSION in track_video.py with every change to tracking or physics, then add an entry here:
date, version, what changed (old -> new value), why, and the test result before and after. Keep failures too.

## 1.6 - 2026-12-30
- Bank, double bank and React (no Box2D): target speed now falls with the cut angle, v x cos(cut) x (1 + BALL_E) / 2.
  cut_power_loss is now True, so these lines differ from the old system. Box2D already did this itself.
- Key D shows the white ball's predicted path only, also with A off. Prediction paths are one ball wide.
- Not fitted: only one clean recorded cut (shot_20261228_192150, about 50 deg).

## 1.5 - 2026-12-29
- app.py rebuilt from the old system; Auto prediction (A) is an optional layer, off by default.
- A on with bank / double bank / React: their lines are unchanged, only the white ball after the hit is added.
  A on with all three off: all ball paths. Removed from 1.4: key 0, M shot log, P/O/U location files.
- Test: with A off the overlay renders pixel-identical to the old system in the tested modes. Not run on a live game.

## 1.4 - 2026-12-29
- New `ball_physics.py`: all balls use the fitted cloth, spin and cushion values from shot_power.py; balls hit
  each other at the exact touch point (BALL_E 0.95, unchanged). Replaces the simpler loop in all_predict.py.
- With A on, bank / double bank / React cue-only lines are hidden and the all-ball paths are drawn instead.
- A reads the balls when switched on; auto re-aim (H) re-reads them. Balls in pockets and the ghost circle are
  no longer counted as balls. Moving the aim circles overrides the old ghost position.
- Test, shot_20261228_192150 (one ball hit): target direction -136 deg predicted, -128 real with the recorded aim;
  -128 with the aim turned 0.55 deg, and both balls then stop within 3 units. One shot only, not a general fit.

## 1.3 (2026-12-28): the R recorder tracks all balls

- New `all_balls.py`: after each recorded shot, finds every ball in the same pictures (best.pt, colour
  search for balls the model misses), skips the practice-table logo and writes
  `recordings/all_balls/<shot>/paths.jpg`, `tracked.mp4`, `balls.json` and `recordings/all_balls/shot_log.csv`.
- `ball_tracker.py`: now works with the project's own `table_shape.py` and `shot_power.py`; a ball that
  was standing still may be picked up again further away (fast first movement).
- `shot_recorder.py`: calls `all_balls.py` after the white-ball analysis; the status line shows how many
  balls were found and moved. The white-ball JSON files are unchanged.
- Tested on a made-up video only, not on real game footage or with best.pt.

## 1.2 - 2026-12-28
- Fixed: a video with several shots was logged as one shot (unchanged pictures were skipped before the
  end-of-shot check). Made-up two-shot video: 1 shot -> 2 shots.
- Known gap: a full ball hit that barely changes direction is not split from the stretch before it.

## 1.1 - 2026-12-28
- New: ball_tracker.py and track_video.py. Follow every ball in a video; log predicted vs real angle and speed.
- New: the printed logo on the practice table is ignored (anything in the cloth's own colour).
- Test (made-up 60 fps video, colour detection, not the AI model): cushion angle error 0.2-0.8 degrees;
  ball-to-ball angle error 4-7 degrees, mostly from position noise near contact.
- Not tested: a real game recording, or detection with best.pt.

## 1.0 - 2026-12-27/28
- Pockets: removed the invisible wall across pocket mouths; added solid jaws.
  Recorded shots: correct pocket 11 -> 19 of 32, false pots 35 -> 28 of 182.
- Tried: jaw corners rounded to NOSE_R 25. Worse (19 -> 14 of 32). NOSE_R 50 and above were no better.
- Jaws fitted to a game screenshot: SIDE_MOUTH 47 -> 45, SIDE_BACK 38, NOSE_R 8.
  Correct pocket 16 of 32, false pots 19, average path error 1.19 (pointed jaws: 19, 28, 1.30).
- Yellow line: now shows where the ball centre hits; settings HIT_SHARP and HIT_LENGTH (drawing only).
- shot_power.py: about 17 ms -> 1 ms per path, same results.
- Tried: tuning the physics values on two thirds of the recorded shots. No real gain on the other third
  (typical path error 1.42 -> 1.36, stop point 2.70 -> 2.84), so the values were NOT changed.