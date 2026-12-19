import random, shutil
from pathlib import Path

root = Path("Model/pool_is")
imgs = sorted((root / "train/images").glob("*"))
random.seed(42)
random.shuffle(imgs)

n_val = max(1, int(len(imgs) * 0.2))
for img in imgs[:n_val]:
    label = root / "train/labels" / (img.stem + ".txt")
    (root / "valid/images").mkdir(parents=True, exist_ok=True)
    (root / "valid/labels").mkdir(parents=True, exist_ok=True)
    shutil.move(str(img), root / "valid/images" / img.name)
    if label.exists():
        shutil.move(str(label), root / "valid/labels" / label.name)

print(f"Moved {n_val} of {len(imgs)} images to valid/")