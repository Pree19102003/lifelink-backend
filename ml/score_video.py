import os, sys
os.environ["TF_USE_LEGACY_KERAS"] = "1"
os.environ["TF_CPP_MIN_LOG_LEVEL"] = "2"

import cv2
import numpy as np
from pathlib import Path
from PIL import Image, ImageOps
import tensorflow as tf

ROOT = Path(__file__).resolve().parent
model = tf.keras.models.load_model(ROOT / "models" / "keras_model.h5", compile=False)
labels = [
    line.strip().split(" ", 1)[1].casefold()
    for line in open(ROOT / "models" / "labels.txt", encoding="utf-8")
    if line.strip()
]
idx = labels.index("accident")


def prep(frame_bgr):
    img = Image.fromarray(cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB))
    img = ImageOps.fit(img, (224, 224), Image.Resampling.LANCZOS)
    return np.asarray(img).astype(np.float32) / 127.5 - 1


def is_blank(frame_bgr):
    gray = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2GRAY)
    dark_share = (gray < 40).mean()          # share of very dark pixels
    return dark_share > 0.85 or gray.std() < 8


video = sys.argv[1]
n = int(sys.argv[2]) if len(sys.argv) > 2 else 12

# count frames by reading through once (works for .mp4 and browser .webm)
cap = cv2.VideoCapture(video)
total = 0
while cap.grab():
    total += 1
cap.release()
if total == 0:
    sys.exit("Could not read any frames from " + video)

targets = set(np.linspace(0, total - 1, n, dtype=int).tolist())
cap = cv2.VideoCapture(video)
frames, skipped, i = [], 0, 0
while cap.grab():
    if i in targets:
        ok, f = cap.retrieve()
        if ok:
            if is_blank(f):
                skipped += 1
            else:
                frames.append(f)
    i += 1
cap.release()

if not frames:
    sys.exit("No usable frames (all blank).")

scores = model.predict(np.stack([prep(f) for f in frames]), verbose=0)[:, idx]
for k, s in enumerate(scores):
    print(f"frame {k + 1:2d}: accident score {s:.2f}")
print(f"\nSkipped blank frames: {skipped}")
print(f"Highest: {scores.max():.2f}   Average: {scores.mean():.2f}   "
      f"Frames above 0.9: {(scores >= 0.9).sum()}/{len(scores)}")
print("Alert would be", "RAISED" if (scores >= 0.9).sum() >= 4 else "not raised", "(needs 4 frames above 0.9)")

# save the frames with their scores, to see what the model reacted to
out = ROOT / "debug_frames"
out.mkdir(exist_ok=True)
for f in out.glob("*.jpg"):
    f.unlink()
for k, (f, s) in enumerate(zip(frames, scores)):
    cv2.imwrite(str(out / f"{k + 1:02d}_score_{s:.2f}.jpg"), f)
print("Saved the frames to ml/debug_frames")