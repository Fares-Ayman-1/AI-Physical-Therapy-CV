"""MobiPhysio reader (dataset 06): phone videos + physiotherapist scores. TEST data only.

No skeletons in the dataset, so we run MediaPipe ourselves (video_pose.py, cached).
Scores file: 3 rows per video (one per physiotherapist); the average (0-100) is on the
first row. We keep the judges' numbers but not their names.
File name: E01_P02_AF_VFL_GM = exercise, person, camera angle, variation, gender.
"""
from __future__ import annotations

import csv

import numpy as np

from ..recording import Recording
from .common import Log, raw_dir
from .video_pose import pose_from_video

EXERCISES = {"E01": "abduction", "E02": "adduction", "E03": "lateral_rotation", "E04": "medial_rotation",
             "E05": "circumduction", "E06": "wrist_extension", "E07": "hip_joint_flexion",
             "E08": "both_leg_flexion", "E09": "back_extension"}
ANGLES = {"AF": "front", "AL": "left", "AR": "right"}
VARIATIONS = {"VFL": "full_light", "VML": "medium_light", "VLL": "low_light", "VLJ": "low_jitter",
              "VHJ": "high_jitter", "VO": "occlusion", "VLR": "low_resolution"}


def _num(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def read_scores(path) -> dict:
    """-> {video name: {"score": average 0-100, "judges": [{primary, control, total, score_100}, ...]}}"""
    scores, current = {}, None
    with open(path, newline="", encoding="utf-8-sig") as f:
        rows = list(csv.reader(f))
    for row in rows[2:]:                                    # 2 header rows
        if len(row) < 11:
            continue
        if row[0].strip():
            current = row[0].strip()
            avg = _num(row[12]) if len(row) > 12 and _num(row[12]) is not None else _num(row[11])
            scores[current] = {"score": avg, "judges": []}
        if current:
            scores[current]["judges"].append({
                "primary": [_num(x) for x in row[2:6]], "control": [_num(x) for x in row[6:9]],
                "total": _num(row[9]), "score_100": _num(row[10]),
            })
    return scores


def read(limit: int | None = None, log: Log | None = None, model: str = "full"):
    log = log or Log("mobiphysio")
    root = raw_dir("06_MobiPhysio")
    score_files = sorted(root.glob("Physiotherapist Exercise Marking*.csv"))
    scores = read_scores(score_files[0]) if score_files else {}
    if not scores:
        log.warn("scores CSV not found or empty")
    videos = sorted((root / "videos").glob("*.mp4"))
    for n, video in enumerate(videos[:limit] if limit else videos, 1):
        parts = video.stem.split("_")
        if len(parts) != 5:
            log.warn(f"unexpected file name: {video.name}")
            continue
        ex, person, angle, variation, gender = parts
        print(f"\r    MediaPipe {n}/{len(videos)}  {video.name:32s}", end="", flush=True)
        pose = pose_from_video(video, "mobiphysio", model=model)
        missing = float(np.isnan(pose["joints"][:, 0, 0]).mean())
        if missing > 0.2:
            log.warn(f"{video.name}: no person found in {missing:.0%} of frames")
        sc = scores.get(video.stem)
        if sc is None:
            log.warn(f"{video.name}: no score in the CSV")
        yield Recording(
            rec_id=f"mobiphysio/{video.stem}", dataset="mobiphysio", subject=f"mobiphysio_{person}",
            exercise=EXERCISES.get(ex, ex), skeleton="mediapipe_33", joints=pose["joints"],
            units="normalized", fps=float(pose["fps"]), segmented=None,
            labels={"correct": None, "score": sc["score"] if sc else None, "score_max": 100,
                    "judges": sc["judges"] if sc else []},
            meta={"exercise_code": ex, "camera": ANGLES.get(angle, angle),
                  "variation": VARIATIONS.get(variation, variation), "gender": {"GM": "M", "GF": "F"}.get(gender),
                  "width": int(pose["width"]), "height": int(pose["height"]), "pose_model": f"mediapipe_{model}",
                  "test_only": True,
                  "axes": "image: x right, y DOWN (fraction of width/height), z = depth (MediaPipe)",
                  "source": f"videos/{video.name}"},
            extra={"visibility": pose["visibility"], "world": pose["world"], "frame_index": pose["frame_index"]},
        )
    if videos:
        print()
