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
## 1.7 - 2027-01-01
- shot_power.py: SIDE 0.39643 -> 0.59465, GRIP 0.09241 -> 0.06931, GRIP1 0.18996 -> 0.14247 (more side spin from cushions, less grip).
- Why: predicted path left the real one after cushion hits.
- Recorded shots, median error in ball widths (before -> after):
  training (108): path 0.79 -> 0.77, stop 4.12 -> 3.40. validation (27): path 1.13 -> 1.05, stop 4.99 -> 3.25.
- About ten settings were compared and validation was looked at while choosing, so check on new shots.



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
## 1.7 - 2027-01-01
- shot_power.py: SIDE 0.39643 -> 0.59465, GRIP 0.09241 -> 0.06931, GRIP1 0.18996 -> 0.14247 (more side spin from cushions, less grip).
- Why: predicted path left the real one after cushion hits.
- Recorded shots, median error in ball widths (before -> after):
  training (108): path 0.79 -> 0.77, stop 4.12 -> 3.40. validation (27): path 1.13 -> 1.05, stop 4.99 -> 3.25.
- About ten settings were compared and validation was looked at while choosing, so check on new shots.

## 1.8 - 2027-01-01
- shot_power.py: GRIP 0.06931 -> 0.0521, GRIP1 0.14247 -> 0.2033, SIDE 0.59465 -> 0.9045, E2 0.14482 -> 0.1413,
  KICK1 0.03411 -> -0.0724. Tuned so the first two banks match the 1 Jan screenshot (power assumed 100 %).
- Miss at banks 1, 2, 3 in screenshot pixels: 1.7 had 0, 9, 34; now 0, 9, 4 (ball radius about 24).
- Recorded shots, 1.7 -> 1.8 (path / stop): training 0.77/3.40 -> 0.76/2.46, validation 1.05/3.25 -> 1.08/3.22,
  power 90 % and up (46) 1.96/4.85 -> 2.01/3.04.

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
## 1.7 - 2027-01-01
- shot_power.py: SIDE 0.39643 -> 0.59465, GRIP 0.09241 -> 0.06931, GRIP1 0.18996 -> 0.14247 (more side spin from cushions, less grip).
- Why: predicted path left the real one after cushion hits.
- Recorded shots, median error in ball widths (before -> after):
  training (108): path 0.79 -> 0.77, stop 4.12 -> 3.40. validation (27): path 1.13 -> 1.05, stop 4.99 -> 3.25.
- About ten settings were compared and validation was looked at while choosing, so check on new shots.

## 1.8 - 2027-01-01
- shot_power.py: GRIP 0.06931 -> 0.0521, GRIP1 0.14247 -> 0.2033, SIDE 0.59465 -> 0.9045, E2 0.14482 -> 0.1413,
  KICK1 0.03411 -> -0.0724. Tuned so the first two banks match the 1 Jan screenshot (power assumed 100 %).
- Miss at banks 1, 2, 3 in screenshot pixels: 1.7 had 0, 9, 34; now 0, 9, 4 (ball radius about 24).
- Recorded shots, 1.7 -> 1.8 (path / stop): training 0.77/3.40 -> 0.76/2.46, validation 1.05/3.25 -> 1.08/3.22,
  power 90 % and up (46) 1.96/4.85 -> 2.01/3.04.

## 1.9 - 2027-01-01
- shot_power.py: cushion, slide and roll values and the speed table refitted (144 recorded shots, extra weight on
  shots of 90 % power and up and on the first two banks of the 1 Jan screenshot).
- ball_physics.py: new BALL_MU = 0.06, friction between balls (throws both balls, gives them side spin). BALL_E unchanged.
  Used by the all-ball prediction (A). The Box2D engine and the simple React lines do not use it.
- Test setup: clean recordings only (no tracking jumps), aim taken from the start of the real path, compared up to
  the first ball hit. Median stop error in ball widths, original / 1.8 / 1.9:
  48 shots held back from fitting 6.67 / 5.14 / 2.47; all 192 clean shots 5.27 / 3.91 / 2.51.
- Worse than 1.8 at 90 % power and up (all clean: 3.29 -> 5.13).
- The held-back shots were used to choose between fits, so the figures are a little optimistic.
- Ball friction rests on one cut shot (20261228_192150): struck ball direction 6.6 deg off -> about 3 deg off.


## 1.11 - 2027-01-01
- Based on 1.9. BALL_MU 0.06 -> 0.0 (game screenshots show the same object ball direction for left and right cuts).
- Cushion and cue ball values unchanged. Not confirmed on real shots; the one tracked cut shot fitted better with 0.06.
- To undo: set BALL_MU = 0.06.
