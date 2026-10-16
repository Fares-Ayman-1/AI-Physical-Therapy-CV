"""KERAAL reader (dataset 03): BlazePose (= MediaPipe) skeletons of low-back-pain exercises.

SKELETONS: we run OUR OWN MediaPipe (same model as the app) on the KERAAL videos.
The authors' blazepose/ JSON files do NOT line up with the videos we have: checked in phase 2
by drawing them on the video frames and by comparing with our MediaPipe on 6 videos - the
vertical position matches (slope 1.0) but the horizontal one is squeezed to 65-97% and shifted
by up to 19% of the image, differently in every video. That would ruin every arm angle.
Our run also has visibility values and recovers the 2 recordings whose JSON files are empty.
Use source="authors" to read their JSON files anyway (e.g. to compare).

Labels:
  - group1A (patients) + group2A (healthy): two annotators, XML files (.anvil).
    Annotator A saved UTF-16, annotator B UTF-8 -> we give the parser the raw bytes so it
    detects the encoding itself.
    Global evaluation: Correct / Incorrect / Incomplete / Motionless.
    correct = 1 (Correct), 0 (Incorrect or Incomplete), None (Motionless or annotators disagree).
  - group3 (healthy people making errors on purpose): label in the file name,
    "C" = correct, "E2B3" = error type 2 on body part 3.
Frames: one JSON key per video frame ("1.0", "2.0", ...); the videos are 10 fps.
"""
from __future__ import annotations

import json
import xml.etree.ElementTree as ET

import cv2
import numpy as np

from ..recording import Recording
from ..skeletons import MEDIAPIPE_33
from .common import Log, raw_dir
from .video_pose import pose_from_video

EXERCISES = {"CTK": "hiding_face", "ELK": "flank_stretch", "RTK": "torso_rotation"}
GROUPS = {"group1A": "patients_labelled", "group2A": "healthy_labelled", "group3": "healthy_errors_on_purpose"}
EVAL_TO_CORRECT = {"Correct": 1, "Incorrect": 0, "Incomplete": 0, "Motionless": None}


def read_blazepose(path) -> np.ndarray | None:
    """-> [frames, 33, 3] in MediaPipe order (x, y = fraction of the image, z = relative depth).
    None if the file has no frames (2 files in group1A: BlazePose found nobody)."""
    frames = json.loads(path.read_text())["positions"]
    if not frames:
        return None
    keys = sorted(frames, key=float)
    n = int(float(keys[-1]))
    out = np.full((n, 33, 3), np.nan, dtype=np.float32)
    for k in keys:
        pts = frames[k]
        if not pts:
            continue
        lower = {name.lower(): xyz for name, xyz in pts.items()}
        out[int(float(k)) - 1] = [lower.get(name, (np.nan,) * 3) for name in MEDIAPIPE_33]
    return out


def _time(text):
    """Seconds, or None for broken values (2 files of annotator B have end="tart:")."""
    try:
        return float(text)
    except (TypeError, ValueError):
        return None


def read_anvil(path) -> dict:
    """One annotator's XML -> {evaluation, global_errors[], temporal_errors[], bad_times}."""
    root = ET.fromstring(path.read_bytes())       # bytes: the parser reads the encoding itself
    out = {"evaluation": None, "global_errors": [], "temporal_errors": [], "bad_times": 0}
    for track in root.iter("track"):
        name = track.get("name")
        for el in track.iter("el"):
            attrs = {a.get("name").lower(): a.text for a in el.iter("attribute")}
            span = {"start_s": _time(el.get("start")), "end_s": _time(el.get("end"))}
            out["bad_times"] += (span["start_s"] is None) + (span["end_s"] is None)
            if name == "Global evaluation":
                out["evaluation"] = attrs.get("evaluation")
            elif name in ("Global error", "Temporal error"):
                err = {"error_type": attrs.get("type"), "body_part": attrs.get("bodypart"),
                       "severity": attrs.get("evaluation"), **span}
                out["global_errors" if name == "Global error" else "temporal_errors"].append(err)
    return out


def labels_from_annotators(ann: dict, log: Log, rec: str) -> dict:
    evals = {a: d["evaluation"] for a, d in ann.items()}
    votes = {EVAL_TO_CORRECT.get(e) for e in evals.values()}
    agree = len(votes) == 1
    correct = votes.pop() if agree else None
    if not agree:
        log.warn(f"{rec}: annotators disagree {evals} -> correct=None")
    first = next((d["global_errors"][0] for d in ann.values() if d["global_errors"]), {})
    types = {d["global_errors"][0]["error_type"] for d in ann.values() if d["global_errors"]}
    return {
        "correct": correct, "annotators_agree": agree, "evaluations": evals,
        # error type / body part only when the annotators name the same error type
        "error_type": first.get("error_type") if len(types) == 1 and correct == 0 else None,
        "body_part": first.get("body_part") if len(types) == 1 and correct == 0 else None,
        "error_spans": [[e["start_s"], e["end_s"]] for d in ann.values() for e in d["temporal_errors"]],
        "annotators": ann,
    }


def video_info(video_dir, stem_tail: str) -> tuple[float, int | None, int | None]:
    """fps, width, height of the matching video. Width/height are needed later: x and y are
    fractions of the image, so angles are only right after scaling x by width and y by height."""
    matches = list(video_dir.glob(f"*{stem_tail}.*")) if video_dir.exists() else []
    if not matches:
        return 10.0, None, None
    cap = cv2.VideoCapture(str(matches[0]))
    fps, w, h = cap.get(cv2.CAP_PROP_FPS), cap.get(cv2.CAP_PROP_FRAME_WIDTH), cap.get(cv2.CAP_PROP_FRAME_HEIGHT)
    cap.release()
    return (float(fps) if fps and fps > 0 else 10.0), int(w) or None, int(h) or None


def read(limit: int | None = None, log: Log | None = None, source: str = "mediapipe"):
    log = log or Log("keraal")
    root = raw_dir("03_KERAAL")
    count = 0
    for group in GROUPS:
        gdir = root / group
        if not gdir.exists():
            log.warn(f"{group} not downloaded")
            continue
        fps = width = height = None
        videos = sorted((gdir / "videos").glob("*-Anon-*.*"))
        for n_vid, video in enumerate(videos, 1):
            parts = video.stem.replace("-Anon-", "-BP-").split("-")   # G1A-BP-CTK-R1-Brest-022 / G3-BP-CTK-P1T1-Unknown-E2B3-4
            ex, person, clinic = parts[2], parts[3], parts[4]
            if fps is None:                            # same camera setup for the whole group
                fps, width, height = video_info(gdir / "videos", "-".join(parts[2:]))
            extra = {}
            if source == "mediapipe":
                print(f"\r    MediaPipe {group} {n_vid}/{len(videos)}  {video.name:40s}", end="", flush=True)
                pose = pose_from_video(video, "keraal")
                joints = pose["joints"]
                extra = {"visibility": pose["visibility"], "world": pose["world"], "frame_index": pose["frame_index"]}
                skel_source = f"{group}/videos/{video.name} (our MediaPipe)"
            else:
                path = gdir / "blazepose" / ("-".join(parts) + ".json")
                joints = read_blazepose(path) if path.exists() else None
                if joints is None:
                    log.warn(f"{path.name}: BlazePose file missing or empty, skipped")
                    continue
                skel_source = f"{group}/blazepose/{path.name} (authors, misaligned in x)"
            meta = {"group": group, "group_type": GROUPS[group], "clinic": clinic,
                    "width": width, "height": height, "pose_model": "mediapipe_full" if source == "mediapipe"
                    else "authors_blazepose",
                    "axes": "image: x right, y DOWN (fraction of width/height), z = depth (MediaPipe)",
                    "source": skel_source}
            if group == "group3":
                label, rec_no = parts[5], parts[6]
                subject = f"keraal_G3_{person[:2]}"    # P1T1 = person 1, trial 1
                meta.update(trial=person[2:], recording=int(rec_no))
                labels = ({"correct": 1} if label == "C" else
                          {"correct": 0, "error_type": f"Error{label[1]}", "body_part": f"Bodypart{label[3]}"})
                labels["label_raw"] = label
            else:
                rec_no = parts[5]
                subject = f"keraal_{person}_{clinic}"
                meta["recording"] = int(rec_no)
                ann = {}
                for who in ("A", "B"):
                    f = gdir / f"annotator{who}" / f"{parts[0]}-{ex}-{person}-{clinic}-{rec_no}.anvil"
                    if f.exists():
                        try:
                            ann[who] = read_anvil(f)
                        except ET.ParseError as e:
                            log.warn(f"{f.name}: cannot parse annotation ({e})")
                            continue
                        if ann[who].pop("bad_times"):
                            log.warn(f"annotator{who}/{f.name}: a start/end time is not a number, stored as None")
                stem = "-".join(parts)
                if not ann:
                    log.warn(f"{stem}: no annotation file")
                labels = labels_from_annotators(ann, log, stem) if ann else {"correct": None}
            missing = np.isnan(joints[:, 0, 0]).mean()
            if missing > 0.2:
                log.warn(f"{video.name}: {missing:.0%} of frames have no skeleton")
            yield Recording(
                rec_id=f"keraal/{'-'.join(parts).replace('-BP-', '-')}", dataset="keraal", subject=subject,
                exercise=EXERCISES.get(ex, ex), skeleton="mediapipe_33", joints=joints,
                units="normalized", fps=fps, segmented=False, labels=labels, meta=meta, extra=extra,
            )
            count += 1
            if limit and count >= limit:
                return
        if source == "mediapipe" and videos:
            print()
