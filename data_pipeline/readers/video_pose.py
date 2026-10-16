"""Run MediaPipe Pose on a video file (for MobiPhysio and QEVD, which only have videos).

Uses the same model file as the app (prototype/models/pose_landmarker_<model>.task), so the
skeletons look exactly like what the app produces. Results are cached in
data/interim/_pose_cache/<dataset>/ so every video is processed only once.
"""
from __future__ import annotations

import os
from pathlib import Path

for _var, _value in (("TF_CPP_MIN_LOG_LEVEL", "2"), ("GLOG_minloglevel", "2")):
    os.environ.setdefault(_var, _value)

import cv2  # noqa: E402
import numpy as np  # noqa: E402

from ..recording import INTERIM, ROOT  # noqa: E402

MODEL_DIR = ROOT / "prototype" / "models"


def pose_from_video(video: Path, dataset: str, model: str = "full", stride: int = 1) -> dict:
    """-> {joints [T,33,3] (x, y fraction of the image, z depth), visibility [T,33],
           world [T,33,3] (metres, hip-centred), frame_index [T], fps, video_fps, width, height}.
    stride=2 keeps every 2nd frame (twice as fast)."""
    cache = INTERIM / "_pose_cache" / dataset / f"{video.stem}_{model}_s{stride}.npz"
    if cache.exists():
        with np.load(cache) as z:
            return {k: z[k] for k in z.files}

    import mediapipe as mp
    from mediapipe.tasks import python as mp_tasks
    from mediapipe.tasks.python import vision

    model_path = MODEL_DIR / f"pose_landmarker_{model}.task"
    if not model_path.exists():
        raise FileNotFoundError(f"{model_path} not found. Run:  python prototype/download_model.py {model}")
    options = vision.PoseLandmarkerOptions(
        base_options=mp_tasks.BaseOptions(model_asset_path=str(model_path)),
        running_mode=vision.RunningMode.VIDEO, num_poses=1,
        min_pose_detection_confidence=0.5, min_pose_presence_confidence=0.5, min_tracking_confidence=0.5,
    )
    cap = cv2.VideoCapture(str(video))
    video_fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    width, height = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    nan3 = np.full((33, 3), np.nan, dtype=np.float32)
    joints, vis, world, index = [], [], [], []
    with vision.PoseLandmarker.create_from_options(options) as landmarker:
        i = 0
        while cap.grab():                                   # grab = decode cheaply; retrieve only kept frames
            if i % stride == 0:
                ok, frame = cap.retrieve()
                if not ok:
                    break
                image = mp.Image(image_format=mp.ImageFormat.SRGB, data=cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
                res = landmarker.detect_for_video(image, int(round(i * 1000.0 / video_fps)))
                if res.pose_landmarks:
                    lms, wl = res.pose_landmarks[0], res.pose_world_landmarks[0]
                    joints.append([[p.x, p.y, p.z] for p in lms])
                    vis.append([p.visibility if p.visibility is not None else np.nan for p in lms])
                    world.append([[p.x, p.y, p.z] for p in wl])
                else:
                    joints.append(nan3)
                    vis.append(np.full(33, np.nan))
                    world.append(nan3)
                index.append(i)
            i += 1
    cap.release()
    out = {
        "joints": np.array(joints, dtype=np.float32).reshape(-1, 33, 3),
        "visibility": np.array(vis, dtype=np.float32).reshape(-1, 33),
        "world": np.array(world, dtype=np.float32).reshape(-1, 33, 3),
        "frame_index": np.array(index, dtype=np.int32),
        "fps": np.float32(video_fps / stride), "video_fps": np.float32(video_fps),
        "width": np.int32(width), "height": np.int32(height),
    }
    cache.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(cache, **out)
    return out
