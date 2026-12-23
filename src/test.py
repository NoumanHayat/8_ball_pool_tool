"""Run your trained best.pt on one screenshot and save a picture showing what each ball was detected as.

Usage:
    python3 src/test.py screenshot.png
    python3 src/test.py screenshot.png --model path/to/best.pt --conf 0.35 --imgsz 960
    python3 src/test.py screenshot.png --out result.png --show

Needs:  pip install ultralytics opencv-python-headless
"""

import argparse
import os
import sys
from pathlib import Path

import cv2
from ultralytics import YOLO

COLOURS = {  # BGR; keys are your model's class names, lowercased
    "cue ball": (255, 255, 255),
    "target ball": (0, 255, 0),
    "black ball": (90, 90, 90),
    "solid": (0, 165, 255),
    "stripe": (255, 0, 255),
    "ghost_ball": (200, 200, 200),
    "object": (0, 0, 255),
    "targeet_line_start": (0, 255, 255),
    "targeet_line_end": (0, 255, 255),
    "deflection_line_start": (255, 255, 0),
    "deflection_line_end": (255, 255, 0),
}


def find_model(arg):
    if arg:
        return arg
    here = Path(__file__).resolve().parent
    for c in (
        os.environ.get("POOL_AIM_MODEL"),
        here / "models" / "best.pt",
        here / "pool_aim" / "models" / "best.pt",
        here.parent / "pool_aim" / "models" / "best.pt",
        here.parent / "models" / "best.pt",
        here / "best.pt",
        Path.cwd() / "best.pt",
        Path.cwd() / "models" / "best.pt",
        Path.cwd() / "pool_aim" / "models" / "best.pt",
    ):
        if c and Path(c).is_file():
            return str(c)
    sys.exit("best.pt not found. Pass it with --model /path/to/best.pt")


def main():
    ap = argparse.ArgumentParser(description="Show what the Pool Aim model detects in a screenshot.")
    ap.add_argument("image", help="screenshot to analyse")
    ap.add_argument("--model", help="path to best.pt (default: auto-search)")
    ap.add_argument("--conf", type=float, default=0.35)
    ap.add_argument("--imgsz", type=int, default=960)
    ap.add_argument("--out", help="output picture (default: <image>_detected.png)")
    ap.add_argument("--show", action="store_true", help="also open a preview window")
    args = ap.parse_args()

    img = cv2.imread(args.image)
    if img is None:
        sys.exit(f"Could not read image: {args.image}")

    model_file = find_model(args.model)
    print(f"Model: {model_file}")
    model = YOLO(model_file)
    res = model.predict(img, conf=args.conf, imgsz=args.imgsz, verbose=False)[0]

    out = img.copy()
    print(f"\n{'class':<14}{'conf':>6}   centre (x, y)    size (w x h)")
    print("-" * 56)
    counts = {}
    for box in sorted(res.boxes, key=lambda b: -float(b.conf[0])):
        x1, y1, x2, y2 = (float(v) for v in box.xyxy[0].tolist())
        name = str(res.names[int(box.cls[0])]).lower()
        conf = float(box.conf[0])
        counts[name] = counts.get(name, 0) + 1
        print(f"{name:<14}{conf:>6.2f}   ({(x1 + x2) / 2:6.1f}, {(y1 + y2) / 2:6.1f})   {x2 - x1:.0f} x {y2 - y1:.0f}")

        col = COLOURS.get(name, (0, 0, 255))
        p1, p2 = (int(x1), int(y1)), (int(x2), int(y2))
        cv2.rectangle(out, p1, p2, col, 2)
        label = f"{name} {conf:.2f}"
        (tw, th), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.5, 1)
        ty = max(th + 4, p1[1] - 4)
        cv2.rectangle(out, (p1[0], ty - th - 4), (p1[0] + tw + 4, ty + 2), (0, 0, 0), -1)
        cv2.putText(out, label, (p1[0] + 2, ty - 2), cv2.FONT_HERSHEY_SIMPLEX, 0.5, col, 1, cv2.LINE_AA)

    print("\nTotals:", ", ".join(f"{k}: {v}" for k, v in sorted(counts.items())) or "nothing detected")

    out_path = args.out or str(Path(args.image).with_name(Path(args.image).stem + "_detected.png"))
    cv2.imwrite(out_path, out)
    print(f"Saved: {out_path}")

    if args.show:
        cv2.imshow("detections (any key to close)", out)
        cv2.waitKey(0)
        cv2.destroyAllWindows()


if __name__ == "__main__":
    main()