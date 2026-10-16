"""QEVD-FIT-COACH reader (dataset 07, Kaggle copy): home workout videos + exercise start/end times.

No skeletons and no coach comments in this copy. We run MediaPipe ourselves (cached).
SLOW: 100 videos x ~3.7 min. Default stride=2 (every 2nd frame, ~11 fps) halves the time.
Not part of the default run: use   python -m data_pipeline.read qevd [--limit 2]
"""
from __future__ import annotations

import json

import numpy as np

from ..recording import Recording
from .common import Log, raw_dir
from .video_pose import pose_from_video


def read(limit: int | None = None, log: Log | None = None, model: str = "full", stride: int = 2):
    log = log or Log("qevd")
    root = raw_dir("07_QEVD-FIT-COACH") / "QEVD-FIT-COACH-Competition-CVPR2025"
    entries = json.loads((root / "feedbacks_long_range.json").read_text(encoding="utf-8"))
    entries = entries[:limit] if limit else entries
    for n, e in enumerate(entries, 1):
        video = root / e["long_range_video_file"]
        if not video.exists():
            log.warn(f"{video.name}: video missing")
            continue
        print(f"\r    MediaPipe {n}/{len(entries)}  {video.name}", end="", flush=True)
        pose = pose_from_video(video, "qevd", model=model, stride=stride)
        segments = [{"exercise": x, "start_s": float(a), "end_s": float(b)}
                    for x, a, b in zip(e["exercises"], e["exercise_start_timestamps"], e["exercise_end_timestamps"])]
        times = np.load(root / e["video_timestamps"]) if (root / e["video_timestamps"]).exists() else None
        extra = {"visibility": pose["visibility"], "world": pose["world"], "frame_index": pose["frame_index"]}
        if times is not None and len(times) > pose["frame_index"].max():
            extra["time_s"] = times[pose["frame_index"]].astype(np.float32)
        yield Recording(
            rec_id=f"qevd/{video.stem}", dataset="qevd", subject=f"qevd_{video.stem}",
            exercise="workout", skeleton="mediapipe_33", joints=pose["joints"],
            units="normalized", fps=float(pose["fps"]), segmented=False,
            labels={"correct": None, "segments": segments},
            meta={"n_exercises": len(segments), "stride": stride, "pose_model": f"mediapipe_{model}",
                  "subject_note": "the person in each video is not identified; one subject per video",
                  "axes": "image: x right, y DOWN (fraction of width/height), z = depth (MediaPipe)",
                  "source": e["long_range_video_file"]},
            extra=extra,
        )
    print()
