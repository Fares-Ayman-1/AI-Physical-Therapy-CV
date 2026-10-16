"""Thin wrapper around the MediaPipe Pose Landmarker (Tasks API, VIDEO mode)."""
import os
from pathlib import Path

import cv2
import numpy as np

# Keep the console readable: hide MediaPipe / TensorFlow start-up logs.
for var, value in (("TF_CPP_MIN_LOG_LEVEL", "2"), ("GLOG_minloglevel", "2"), ("TF_ENABLE_ONEDNN_OPTS", "0")):
    os.environ.setdefault(var, value)

MODEL_DIR = Path(__file__).resolve().parent.parent / "models"


class PoseEstimator:
    def __init__(self, model: str = "full"):
        import mediapipe as mp
        from mediapipe.tasks import python as mp_tasks
        from mediapipe.tasks.python import vision

        path = MODEL_DIR / f"pose_landmarker_{model}.task"
        if not path.exists():
            raise FileNotFoundError(f"{path} not found. Run first:  python download_model.py {model}")
        options = vision.PoseLandmarkerOptions(
            base_options=mp_tasks.BaseOptions(model_asset_path=str(path)),
            running_mode=vision.RunningMode.VIDEO,
            num_poses=1,
            min_pose_detection_confidence=0.5,
            min_pose_presence_confidence=0.5,
            min_tracking_confidence=0.5,
        )
        self._mp = mp
        self._landmarker = vision.PoseLandmarker.create_from_options(options)
        self._last_ts = -1

    def detect(self, frame_bgr, timestamp_ms: int):
        """Returns (xy, visibility): (33, 2) pixel coordinates and (33,) scores, or (None, None)."""
        ts = max(int(timestamp_ms), self._last_ts + 1)  # MediaPipe needs strictly increasing timestamps
        self._last_ts = ts
        rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
        image = self._mp.Image(image_format=self._mp.ImageFormat.SRGB, data=rgb)
        result = self._landmarker.detect_for_video(image, ts)
        if not result.pose_landmarks:
            return None, None
        h, w = frame_bgr.shape[:2]
        lms = result.pose_landmarks[0]
        xy = np.array([[lm.x * w, lm.y * h] for lm in lms], dtype=float)   # fractions -> pixels
        vis = np.array([lm.visibility if lm.visibility is not None else 0.0 for lm in lms], dtype=float)
        return xy, vis

    def close(self):
        self._landmarker.close()
