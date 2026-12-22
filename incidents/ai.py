import logging
import os
import threading

os.environ["TF_USE_LEGACY_KERAS"] = "1"
os.environ["TF_CPP_MIN_LOG_LEVEL"] = "2"

import cv2
import numpy as np
from pathlib import Path
from PIL import Image, ImageOps
import tensorflow as tf
from django.db import close_old_connections

from .models import Incident

logger = logging.getLogger(__name__)
ROOT = Path(__file__).resolve().parent.parent
MODEL_DIR = ROOT / "ml" / "models"
MODEL_PATH = MODEL_DIR / "keras_model.h5"
LABELS_PATH = MODEL_DIR / "labels.txt"

model = tf.keras.models.load_model(MODEL_PATH, compile=False)
with LABELS_PATH.open(encoding="utf-8") as labels_file:
    labels = [
        line.strip().split(" ", 1)[1].casefold()
        for line in labels_file
        if line.strip()
    ]
ACCIDENT_INDEX = labels.index("accident")


def prep(frame_bgr):
    img = Image.fromarray(cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB))
    img = ImageOps.fit(img, (224, 224), Image.Resampling.LANCZOS)
    return np.asarray(img).astype(np.float32) / 127.5 - 1


def is_blank(frame_bgr):
    gray = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2GRAY)
    dark_share = (gray < 40).mean()
    return dark_share > 0.85 or gray.std() < 8


def analyze_video(video_path, frame_count=12):
    cap = cv2.VideoCapture(str(video_path))
    total = 0
    while cap.grab():
        total += 1
    cap.release()

    if total == 0:
        raise ValueError(f"Could not read any frames from {video_path}")

    targets = set(np.linspace(0, total - 1, frame_count, dtype=int).tolist())
    cap = cv2.VideoCapture(str(video_path))
    frames = []
    skipped = 0
    frame_index = 0
    while cap.grab():
        if frame_index in targets:
            ok, frame = cap.retrieve()
            if ok:
                if is_blank(frame):
                    skipped += 1
                else:
                    frames.append(frame)
        frame_index += 1
    cap.release()

    if not frames:
        raise ValueError("No usable frames (all blank)")

    scores = model.predict(
        np.stack([prep(frame) for frame in frames]),
        verbose=0,
    )[:, ACCIDENT_INDEX]
    return scores, skipped


def _run_analysis(incident_id, video_path):
    close_old_connections()
    try:
        scores, _ = analyze_video(video_path)
        average_score = float(scores.mean())
        Incident.objects.filter(pk=incident_id).update(
            ai_score=average_score,
            status="completed",
        )
    except Exception:
        Incident.objects.filter(pk=incident_id).update(status="failed")
        logger.exception("AI analysis failed for incident %s", incident_id)
    finally:
        Path(video_path).unlink(missing_ok=True)
        close_old_connections()


def start_analysis(incident_id, video_path):
    thread = threading.Thread(
        target=_run_analysis,
        args=(incident_id, video_path),
        daemon=True,
    )
    thread.start()
