import random, shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent / "accident_data"
SRC = ROOT / "train"
OUT = ROOT / "train_balanced"

random.seed(1)
a = list((SRC / "accident").glob("*.*"))
n = list((SRC / "normal").glob("*.*"))
k = min(len(a), len(n))
print("accident", len(a), "| normal", len(n), "-> using", k, "of each")

for cls, files in [("accident", a), ("normal", n)]:
    dest = OUT / cls
    if dest.exists():
        shutil.rmtree(dest)
    dest.mkdir(parents=True)
    for f in random.sample(files, k):
        shutil.copy(f, dest / f.name)
print("Done. Upload from ml/accident_data/train_balanced")