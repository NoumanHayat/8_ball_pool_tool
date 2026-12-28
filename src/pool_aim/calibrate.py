
"""Compare recorded shots with the prediction and improve shot_power's values.

Run from the project folder:
    PYTHONPATH=src python3 -m pool_aim.calibrate           # compare, fit, save only if better
    PYTHONPATH=src python3 -m pool_aim.calibrate --check   # compare only, change nothing

Fits on "training" shots and judges on "validation" shots. New values go to calibration.json
(the previous one is kept as calibration.previous.json). Delete calibration.json to undo everything.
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

HERE = Path(__file__).resolve().parent
FOLDER = HERE / "recordings"
OUT = HERE / "calibration.json"
TABLE_W, TABLE_H = 32.0, 16.04
S = np.arange(3, 160, 3.0)  # compare the ball's place every 3 units of travel
MIN_GAIN = 0.03  # keep new values only if validation error drops by at least 3 %
MIN_SHOTS = 40

# name: (lowest, highest) allowed value
LIMITS = {
    "E0": (.8, 1.6), "E1": (0, .05), "E2": (0, .6), "GRIP": (0, .4), "GRIP1": (0, .8),
    "SPIN_N": (.5, 1.6), "SPIN_T": (.5, 1.6), "SLIDE": (5, 30), "SIDE": (0, 1.6), "SIDE_KEEP": (0, 1),
    "ROLL_FROM_N": (-1.5, 0), "ROLL_FROM_T": (-1, .5), "KICK_N": (-.3, .6), "KICK_T": (-.3, .3),
    "KICK1": (-.3, .3),
}
NAMES = list(LIMITS)
KNOTS = [10, 35, 60, 85, 101.3]  # power points where the speed table is corrected
BASE_SPEEDS = list(sp.SPEEDS)


def load_shots():
    shots = []
    only = FOLDER / "calibration_ids.txt"  # if present, only these shots are used
    ids = set(only.read_text().split()) if only.exists() else None
    for f in sorted(FOLDER.glob("shot_*.json")):
        if ids is not None and f.stem not in ids:
            continue
        r = json.loads(f.read_text())
        if r.get("power") is None or r.get("ball_lost") or len(r.get("path", [])) <= 10:
            continue
        br = r["ball_radius_px"] / r["table_width_px"] * TABLE_W
        p = np.array(r["path"])[:, 1:] - br
        s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
        a = math.radians(r["direction_deg"] or 0.0)
        d = np.array([math.cos(a), -math.sin(a)])
        if r["bounces"]:  # longer line for the direction: start -> first cushion hit
            h = r["bounces"][0]
            v = np.array([h["hit_x"] - br, h["hit_y"] - br]) - p[0]
            n = np.linalg.norm(v)
            if n > 5 and (r["direction_deg"] is None or v @ d / n > math.cos(math.radians(5))):
                d = v / n
        elif r["direction_deg"] is None:
            continue
        g = S[S < s[-1]]
        r.update(br=br, P=p, len=float(s[-1]), g=g, d=(float(d[0]), float(d[1])),
                 obs=np.c_[np.interp(g, s, p[:, 0]), np.interp(g, s, p[:, 1])])
        shots.append(r)
    return shots


def apply(x):
    for name, v in zip(NAMES, x):
        setattr(sp, name, float(v))
    factor = x[len(NAMES):]
    sp.SPEEDS = [(p, v * float(np.interp(p, KNOTS, factor))) for p, v in BASE_SPEEDS]
    sp._P = [p for p, _ in sp.SPEEDS]
    sp._V = [v for _, v in sp.SPEEDS]


def predict(r):
    br = r["br"]
    path = sp.simulate(tuple(r["P"][0]), r["d"], sp.speed(r["power"]), TABLE_W - 2 * br, TABLE_H - 2 * br)
    q = np.array([(a[0], a[1]) for a in path])
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))]
    return q, s


def errors(r):
    """(mean distance between predicted and real path, stop position error, travel error %)."""
    q, s = predict(r)
    at = np.c_[np.interp(r["g"], s, q[:, 0]), np.interp(r["g"], s, q[:, 1])]
    path = float(np.mean(np.linalg.norm(at - r["obs"], axis=1))) if len(r["g"]) else 0.0
    return path, math.dist(q[-1], r["P"][-1]), abs(s[-1] - r["len"]) / r["len"] * 100


def score(shots):
    e = np.array([errors(r) for r in shots])
    return np.median(e, axis=0)


def show(title, shots):
    path, end, dist = score(shots)
    print(f"  {title:11} {len(shots):4} shots | path error {path:.2f} | stop error {end:.2f} | travel {dist:.1f} %")


def picture(r):
    """recordings/compare_last.png: green = real path, red = predicted."""
    try:
        import cv2
    except ImportError:
        return
    k, pad = 40, 30
    img = np.full((int(TABLE_H * k) + 2 * pad, int(TABLE_W * k) + 2 * pad, 3), 40, np.uint8)
    cv2.rectangle(img, (pad, pad), (img.shape[1] - pad, img.shape[0] - pad), (160, 120, 40), -1)
    q, _ = predict(r)
    for pts, colour in ((r["P"], (0, 255, 0)), (q, (0, 0, 255))):
        xy = ((np.asarray(pts) + r["br"]) * k + pad).astype(np.int32)
        cv2.polylines(img, [xy], False, colour, 2, cv2.LINE_AA)
        cv2.circle(img, (int(xy[-1][0]), int(xy[-1][1])), int(r["br"] * k), colour, 2)
    cv2.putText(img, f"power {r['power']}  green=real  red=predicted", (pad, 20),
                cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 255, 255), 1, cv2.LINE_AA)
    cv2.imwrite(str(FOLDER / "compare_last.png"), img)


def main(check_only=False):
    shots = load_shots()
    train = [r for r in shots if r["set"] == "training"]
    same = lambda a, b: (abs(a["power"] - b["power"]) < .3 and math.dist(a["start"], b["start"]) < .2
                         and math.dist(a["d"], b["d"]) < .02)
    val = [r for r in shots if r["set"] == "validation" and not any(same(r, t) for t in train)]
    if not shots:
        print("No usable shots in", FOLDER)
        return

    last = max(shots, key=lambda r: r["id"])
    path, end, dist = errors(last)
    print(f"Last shot ({last['id']}, power {last['power']}): path error {path:.2f}, "
          f"stop error {end:.2f}, travel error {dist:.1f} %")
    picture(last)
    print("Worst shots:")
    for r in sorted(shots, key=lambda r: -errors(r)[0])[:5]:
        print(f"  {r['id']}  power {r['power']:6.2f}  path error {errors(r)[0]:.2f}")
    print("Now:")
    show("training", train)
    if val:
        show("validation", val)
    if check_only:
        return
    if len(train) < MIN_SHOTS or len(val) < 8:
        print(f"Not fitting: need {MIN_SHOTS} training and 8 validation shots.")
        return

    low = np.array([LIMITS[n][0] for n in NAMES] + [.85] * len(KNOTS))
    high = np.array([LIMITS[n][1] for n in NAMES] + [1.18] * len(KNOTS))
    x0 = np.clip([getattr(sp, n) for n in NAMES] + [1.0] * len(KNOTS), low + 1e-6, high - 1e-6)

    def residuals(x):
        apply(x)
        out = []
        for r in train:
            q, s = predict(r)
            g = r["g"]
            err = np.c_[np.interp(g, s, q[:, 0]), np.interp(g, s, q[:, 1])] - r["obs"]
            row = np.zeros((len(S), 2))
            row[:len(g)] = err / (1 + g / 30)[:, None]  # early parts count more
            out.extend(row.ravel())
            out.append((s[-1] - r["len"]) / r["len"] / 0.04)
        out.extend((x - x0) / (high - low) * 1.5)  # do not drift far without good reason
        return np.array(out)

    before = score(val)[0]
    print("Fitting (this can take a few minutes)...")
    best = least_squares(residuals, x0, bounds=(low, high), loss="soft_l1", max_nfev=60,
                         diff_step=1e-3, x_scale=(high - low) / 10).x
    apply(best)
    print("With new values:")
    show("training", train)
    show("validation", val)
    after = score(val)[0]
    if after > before * (1 - MIN_GAIN):
        apply(x0)
        print(f"Not saved: validation path error {before:.2f} -> {after:.2f} is not a real improvement.")
        return
    if OUT.exists():
        shutil.copy(OUT, OUT.with_name("calibration.previous.json"))
    data = {n: getattr(sp, n) for n in NAMES}
    data["SPEEDS"] = sp.SPEEDS
    OUT.write_text(json.dumps(data, indent=1))
    picture(last)
    print(f"Saved {OUT.name}: validation path error {before:.2f} -> {after:.2f}. Restart Pool Aim.")


if __name__ == "__main__":
    main("--check" in sys.argv)
