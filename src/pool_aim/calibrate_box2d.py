"""Fit Box2D cloth and cushion physics to recorded single-ball trajectories.

Run from the project root:
    PYTHONPATH=src python3 -m pool_aim.calibrate_box2d
    PYTHONPATH=src python3 -m pool_aim.calibrate_box2d --check

This calibrator fits the Box2D prediction path (not shot_power.simulate). It deliberately
leaves ball-to-ball restitution alone: single-ball recordings cannot identify that value.
"""
from __future__ import annotations

import json
import math
import shutil
import sys
from pathlib import Path

import numpy as np
from scipy.optimize import least_squares

from . import shot_power as sp
from . import trajectory_box2d as tb

HERE = Path(__file__).resolve().parent
FOLDER = HERE / "recordings"
OUT = HERE / "box2d_calibration.json"
TABLE_W, TABLE_H = 32.0, 16.04
SAMPLE_DISTANCES = np.arange(3.0, 160.0, 3.0)
MIN_GAIN = 0.03
MIN_TRAIN = 40
MIN_VALIDATION = 8

# Fit only parameters that single-ball paths can identify reasonably well.
LIMITS = {
    "SLIDE": (5.0, 30.0),
    "ROLL_A": (0.25, 0.9),
    "E0": (0.8, 1.6),
    "E1": (0.0, 0.05),
    "E2": (0.0, 0.6),
    "GRIP": (0.0, 0.4),
    "GRIP1": (0.0, 0.8),
}
NAMES = list(LIMITS)


def load_shots():
    shots = []
    for file in sorted(FOLDER.glob("shot_*.json")):
        try:
            r = json.loads(file.read_text())
            if r.get("power") is None or r.get("ball_lost") or len(r.get("path", [])) <= 10:
                continue
            if r.get("set") not in ("training", "validation"):
                continue
            br = float(r["ball_radius_px"]) / float(r["table_width_px"]) * TABLE_W
            raw = np.asarray(r["path"], dtype=float)
            if raw.ndim != 2 or raw.shape[1] < 3:
                continue
            points = raw[:, 1:3] - br
            # Remove duplicate detections before constructing distance coordinates.
            keep = np.r_[True, np.linalg.norm(np.diff(points, axis=0), axis=1) > 1e-4]
            points = points[keep]
            if len(points) <= 10:
                continue
            travelled = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(points, axis=0), axis=1))]
            if travelled[-1] <= 10:
                continue
            angle = math.radians(float(r.get("direction_deg") or 0.0))
            direction = np.array([math.cos(angle), -math.sin(angle)])
            # Use the observed first leg when a cushion hit is available; it is a better
            # direction measurement than a rounded UI angle.
            if r.get("bounces"):
                hit = r["bounces"][0]
                vec = np.array([float(hit["hit_x"]) - br, float(hit["hit_y"]) - br]) - points[0]
                norm = np.linalg.norm(vec)
                if norm > 5 and (r.get("direction_deg") is None or vec @ direction / norm > math.cos(math.radians(8))):
                    direction = vec / norm
            elif r.get("direction_deg") is None:
                continue
            g = SAMPLE_DISTANCES[SAMPLE_DISTANCES < travelled[-1]]
            if len(g) < 3:
                continue
            observed = np.column_stack((np.interp(g, travelled, points[:, 0]),
                                        np.interp(g, travelled, points[:, 1])))
            shots.append({"id": r.get("id", file.stem), "power": float(r["power"]),
                          "start": points[0], "direction": direction, "br": br,
                          "width": TABLE_W - 2 * br, "height": TABLE_H - 2 * br,
                          "observed": observed, "g": g, "end": points[-1],
                          "length": float(travelled[-1]), "set": r["set"]})
        except (OSError, ValueError, KeyError, TypeError, IndexError):
            continue
    return shots


def apply(values):
    for name, value in zip(NAMES, values):
        if name == "ROLL_A":
            tb.ROLL_A = float(value)
        else:
            setattr(sp, name, float(value))
    tb._run.cache_clear()


def predict(shot):
    v0 = sp.speed(shot["power"])
    result, _ = tb.simulate(
        {"cue": (tuple(shot["start"]), tuple(shot["direction"] * v0), sp.START_ROLL, 0.0)},
        shot["width"], shot["height"], radius=tb.BALL_RADIUS,
    )
    path = result["cue"].path
    points = np.asarray([(p[0], p[1]) for p in path], dtype=float)
    if len(points) < 2:
        return points, np.array([0.0])
    distance = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(points, axis=0), axis=1))]
    return points, distance


def shot_error(shot):
    points, distance = predict(shot)
    if len(points) < 2 or distance[-1] <= 0:
        return 1e3, 1e3
    pred = np.column_stack((np.interp(shot["g"], distance, points[:, 0]),
                            np.interp(shot["g"], distance, points[:, 1])))
    path_err = float(np.mean(np.linalg.norm(pred - shot["observed"], axis=1)))
    stop_err = float(np.linalg.norm(points[-1] - shot["end"]))
    return path_err, stop_err


def score(shots):
    return np.median(np.asarray([shot_error(s) for s in shots]), axis=0)


def show(label, shots):
    path, stop = score(shots)
    print(f"  {label:10} {len(shots):4} shots | path error {path:.3f} | stop error {stop:.3f}")


def main(check_only=False):
    shots = load_shots()
    train = [s for s in shots if s["set"] == "training"]
    validation = [s for s in shots if s["set"] == "validation"]
    if not shots:
        print("No usable labelled recordings in", FOLDER)
        return
    print("Box2D baseline:")
    show("training", train)
    if validation:
        show("validation", validation)
    if check_only:
        return
    if len(train) < MIN_TRAIN or len(validation) < MIN_VALIDATION:
        print(f"Not fitting: need at least {MIN_TRAIN} training and {MIN_VALIDATION} validation shots.")
        return

    x0 = np.array([sp.SLIDE, tb.ROLL_A] + [getattr(sp, n) for n in NAMES[2:]], dtype=float)
    low = np.array([LIMITS[n][0] for n in NAMES])
    high = np.array([LIMITS[n][1] for n in NAMES])
    x0 = np.clip(x0, low + 1e-7, high - 1e-7)
    before = float(score(validation)[0])

    def residuals(x):
        apply(x)
        out = []
        for shot in train:
            points, distance = predict(shot)
            if len(points) < 2 or distance[-1] <= 0:
                out.extend([100.0] * (len(shot["g"]) * 2 + 1))
                continue
            pred = np.column_stack((np.interp(shot["g"], distance, points[:, 0]),
                                    np.interp(shot["g"], distance, points[:, 1])))
            err = (pred - shot["observed"]) / (1.0 + shot["g"][:, None] / 30.0)
            out.extend(err.ravel())
            out.append((distance[-1] - shot["length"]) / max(shot["length"], 1.0) / 0.05)
        # Regularise toward the existing empirically fitted values.
        out.extend(((x - x0) / (high - low) * 1.5).tolist())
        return np.asarray(out)

    print("Fitting Box2D parameters (this may take several minutes)...")
    result = least_squares(residuals, x0, bounds=(low, high), loss="soft_l1",
                           max_nfev=45, diff_step=2e-3, x_scale=(high - low) / 10)
    apply(result.x)
    print("After fitting:")
    show("training", train)
    show("validation", validation)
    after = float(score(validation)[0])
    if not math.isfinite(after) or after >= before * (1.0 - MIN_GAIN):
        apply(x0)
        print(f"Not saved: validation path error did not improve by at least {MIN_GAIN:.0%} ({before:.3f} -> {after:.3f}).")
        return

    if OUT.exists():
        shutil.copy2(OUT, OUT.with_name("box2d_calibration.previous.json"))
    data = {name: float(value) for name, value in zip(NAMES, result.x)}
    OUT.write_text(json.dumps(data, indent=2) + "\n")
    print(f"Saved {OUT.name}: validation path error {before:.3f} -> {after:.3f}. Restart Pool Aim.")
    print("Note: BALL_E is unchanged; fitting it requires cue-ball/object-ball collision recordings.")


if __name__ == "__main__":
    main("--check" in sys.argv)
