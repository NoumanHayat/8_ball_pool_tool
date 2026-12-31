"""One CSV row for every screenshot (global key D, key S, or the menu button). No Qt in here.

Positions are in table units: 32 = cushion to cushion across, (0, 0) = top-left cushion corner,
x to the right, y down. Columns ending in _px are pixels inside the saved picture.
"""
from __future__ import annotations

import csv
import json
import math
from datetime import datetime
from pathlib import Path

from . import power, shot_power

FILE_NAME = "screenshots.csv"

FIELDS = [
    "picture", "picture_path", "time",
    # power box
    "power_percent", "power_source", "power_percent_raw",
    "speed_units_per_s", "roll_distance_units",
    "box_now_percent", "box_last_pull_percent", "lines_power_percent",
    # fill these in yourself
    "spin_side", "spin_top_back", "note",
    # picture and table geometry
    "image_width_px", "image_height_px", "pixel_scale",
    "cushion_left_px", "cushion_top_px", "cushion_right_px", "cushion_bottom_px",
    "px_per_unit", "ball_radius_px", "table_height_units",
    # aim circles on the overlay
    "C_x", "C_y", "A_x", "A_y", "T_x", "T_y", "W_x", "W_y", "aim_direction_deg",
    # balls found in the picture itself
    "cue_ball_x", "cue_ball_y", "balls_found", "balls_json",
    # what the overlay was predicting
    "predicted_cue_path_json", "predicted_target_path_json", "predicted_all_balls_json",
    "modes_on",
]


def choose_power(box_on, now):
    """(raw percent or None, where it came from): exactly what the box shows as the picture is taken."""
    if not box_on:
        return None, "box_off"
    if now is None:  # the box shows "--"
        return None, "no_reading"
    return now, "box_reading"


def _round(v, places=3):
    return "" if v is None else round(v, places)


def _shown(v):
    """The number the power box displays (full pull reads 100)."""
    return "" if v is None else round(power.shown(v), 2)


def build_row(path, when, box, geo, circles, balls, paths, flags):
    """
    box      {"on", "now", "last_pull", "held"}
    geo      {"table_left", "table_top", "cushion": (l, t, r, b), "ball_radius", "scale", "image": (w, h)}
             (screen/overlay pixels, except "image" which is the saved picture)
    circles  {"C": (x, y), "A": ..., "T": ..., "W": ...} in overlay pixels
    balls    [(name, x_px_in_picture, y_px_in_picture, confidence)] or None if not searched
    paths    {"cue": [(x, y)...], "target": [...], "all": {name: [(x, y)...]}} in overlay pixels
    """
    l, t, r, b = geo["cushion"]
    unit = (r - l) / shot_power.RULER
    k = geo["scale"]
    left_px, top_px = (l - geo["table_left"]) * k, (t - geo["table_top"]) * k

    def units(p):  # overlay pixels -> table units
        return (round((p[0] - l) / unit, 3), round((p[1] - t) / unit, 3))

    raw, source = choose_power(box["on"], box["now"])
    row = dict.fromkeys(FIELDS, "")
    row.update(
        picture=Path(path).name,
        picture_path=str(path),
        time=when.isoformat(timespec="milliseconds"),
        power_percent=_shown(raw),
        power_source=source,
        power_percent_raw=_round(raw, 2),
        speed_units_per_s="" if raw is None else round(shot_power.speed(raw) * shot_power.SPEED_TO_UNITS_PER_S, 3),
        roll_distance_units="" if raw is None else round(shot_power.distance(raw), 3),
        box_now_percent=_shown(box["now"]),
        box_last_pull_percent=_shown(box["last_pull"]),
        lines_power_percent=_shown(box["held"]),
        image_width_px=geo["image"][0],
        image_height_px=geo["image"][1],
        pixel_scale=round(k, 4),
        cushion_left_px=round(left_px, 2),
        cushion_top_px=round(top_px, 2),
        cushion_right_px=round((r - geo["table_left"]) * k, 2),
        cushion_bottom_px=round((b - geo["table_top"]) * k, 2),
        px_per_unit=round(unit * k, 4),
        ball_radius_px=round(geo["ball_radius"] * k, 2),
        table_height_units=round((b - t) / unit, 3),
        modes_on=" ".join(sorted(name for name, on in flags.items() if on)),
    )
    for name, p in circles.items():
        row[f"{name}_x"], row[f"{name}_y"] = units(p)
    dx, dy = circles["A"][0] - circles["C"][0], circles["A"][1] - circles["C"][1]
    if dx or dy:  # 0 = right, 90 = up (same as the shot recordings)
        row["aim_direction_deg"] = round(math.degrees(math.atan2(-dy, dx)), 2)

    if balls is not None:
        found = [{"name": n, "x": round((x - left_px) / (unit * k), 3), "y": round((y - top_px) / (unit * k), 3),
                  "x_px": round(x, 1), "y_px": round(y, 1), "conf": round(c, 3)} for n, x, y, c in balls]
        row["balls_found"] = len(found)
        row["balls_json"] = json.dumps(found, separators=(",", ":"))
        cue = max((f for f in found if f["name"].replace("_", " ") == "cue ball"),
                  key=lambda f: f["conf"], default=None)
        if cue:
            row["cue_ball_x"], row["cue_ball_y"] = cue["x"], cue["y"]

    for key, column in (("cue", "predicted_cue_path_json"), ("target", "predicted_target_path_json")):
        if paths.get(key):
            row[column] = json.dumps([units(p) for p in paths[key]], separators=(",", ":"))
    if paths.get("all"):
        row["predicted_all_balls_json"] = json.dumps(
            {n: [units(p) for p in pts] for n, pts in paths["all"].items()}, separators=(",", ":"))
    return row


def append(folder, row):
    """Add ``row`` to screenshots.csv in ``folder``. Returns the CSV path."""
    target = Path(folder) / FILE_NAME
    new = not target.exists() or target.stat().st_size == 0
    if not new:
        with target.open(newline="", encoding="utf-8-sig") as fh:
            head = next(csv.reader(fh), [])
        if head != FIELDS:  # edited or older layout: keep it and start a fresh file
            target.rename(target.with_name(f"screenshots_old_{datetime.now():%Y%m%d_%H%M%S_%f}.csv"))
            new = True
    with target.open("a", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, FIELDS)
        if new:
            writer.writeheader()
        writer.writerow(row)
    return target
