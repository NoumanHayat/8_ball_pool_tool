"""Random search for better physics values. Run from the project folder:

    PYTHONPATH=src python3 random_search.py 30     # minutes; Ctrl+C stops early

It does not edit your code. The best values are written to search_best.json.
"""
import json
import sys
import time

import numpy as np

from pool_aim import shot_power as sp, calibrate_box2d as cb

STEPS = {"E0": .02, "E1": .002, "E2": .02, "GRIP": .008, "GRIP1": .03, "SPIN_N": .03, "SPIN_T": .03,
         "ROLL_FROM_N": .04, "ROLL_FROM_T": .03, "KICK_N": .02, "KICK_T": .01, "KICK1": .02,
         "SIDE": .03, "SLIDE": .5, "START_ROLL": .02}
names = list(STEPS)
step = np.array([STEPS[n] for n in names])
shots = cb.load_shots()
train = [s for s in shots if s["set"] == "training"]
valid = [s for s in shots if s["set"] == "validation"]


def apply(x):
    for n, v in zip(names, x):
        setattr(sp, n, float(v))
    cb.tb._run.cache_clear()


def cost(x):
    apply(x)
    e = np.array([cb.shot_error(s) for s in train])
    return np.minimum(e[:, 0], 3).mean() + .2 * np.minimum(e[:, 1], 8).mean()


def report(x):
    apply(x)
    return f"train {cb.score(train).round(3)}  validation {cb.score(valid).round(3)}"


minutes = float(sys.argv[1]) if len(sys.argv) > 1 else 10
rng = np.random.default_rng()
best = np.array([getattr(sp, n) for n in names])
best_cost = cost(best)
print("Start:", report(best))
end, tries = time.time() + minutes * 60, 0
try:
    while time.time() < end:
        tries += 1
        trial = best + (rng.random(len(names)) < .3) * rng.normal(0, 1, len(names)) * step
        c = cost(trial)
        if c < best_cost:
            best, best_cost = trial, c
            with open("search_best.json", "w") as f:
                json.dump({n: round(float(v), 5) for n, v in zip(names, best)}, f, indent=2)
            print(f"try {tries}: {report(best)}")
except KeyboardInterrupt:
    print()
print(f"Tried {tries}. Final:", report(best))
for n, v in zip(names, best):
    print(f"{n} = {v:.5f}")
