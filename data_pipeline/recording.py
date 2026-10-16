"""The one object every reader returns: a Recording = one skeleton sequence + its labels.

Every dataset is different, but after phase 1 each one is a list of Recordings. Every phase
saves its result in its own folder:
    data/interim/<stage>/<dataset>/recordings.pkl   (the arrays)
    data/interim/<stage>/<dataset>/index.csv        (one row per recording, easy to open in Excel)
with stage = "1_read", "2_mapped", ...
"""
from __future__ import annotations

import json
import pickle
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
INTERIM = DATA / "interim"


@dataclass
class Recording:
    rec_id: str                 # unique: "<dataset>/<original name>"
    dataset: str                # uiprmd, irds, keraal, execheck, kimore, mobiphysio, qevd
    subject: str                # the PERSON, prefixed with the dataset ("irds_101"); used for the person split
    exercise: str               # the dataset's own exercise name (mapped to our app names in phase 5)
    skeleton: str               # key of skeletons.SKELETONS
    joints: np.ndarray          # [frames, joints, dims] float32; NaN = joint not available in that frame
    units: str                  # "m", "cm", "normalized" (fraction of the image width/height)
    fps: float | None           # None if the source was stretched to a fixed number of frames
    segmented: bool | None      # True = one repetition, False = a whole set, None = unknown
    labels: dict = field(default_factory=dict)   # correct (1/0/None), error_type, body_part, score, ...
    meta: dict = field(default_factory=dict)     # everything else: side, group, source file, axes, ...
    extra: dict = field(default_factory=dict)    # more per-frame arrays: timestamps, tracking, visibility, ...

    def __post_init__(self):
        self.joints = np.asarray(self.joints, dtype=np.float32)
        if self.joints.ndim != 3:
            raise ValueError(f"{self.rec_id}: joints must be [frames, joints, dims], got {self.joints.shape}")

    @property
    def n_frames(self) -> int:
        return self.joints.shape[0]

    @property
    def duration_s(self) -> float | None:
        return self.n_frames / self.fps if self.fps else None

    @property
    def joint_names(self) -> list[str]:
        from .skeletons import SKELETONS
        return SKELETONS[self.skeleton]

    def index_row(self) -> dict:
        """One flat row for index.csv."""
        lab = self.labels
        row = {
            "rec_id": self.rec_id, "dataset": self.dataset, "subject": self.subject,
            "exercise": self.exercise, "skeleton": self.skeleton,
            "frames": self.n_frames, "joints": self.joints.shape[1], "dims": self.joints.shape[2],
            "units": self.units, "fps": self.fps,
            "duration_s": round(self.duration_s, 2) if self.duration_s else None,
            "segmented": self.segmented,
            "correct": lab.get("correct"), "error_type": lab.get("error_type"),
            "body_part": lab.get("body_part"), "score": lab.get("score"), "score_max": lab.get("score_max"),
            "nan_frac": round(float(np.isnan(self.joints).mean()), 4),
        }
        for k, v in self.meta.items():
            if isinstance(v, (str, int, float, bool)) or v is None:
                row[f"meta_{k}"] = v
        row["labels_json"] = json.dumps(lab, ensure_ascii=False, default=str)
        return row


def save_dataset(name: str, recordings: list[Recording], warnings: list[str], stage: str = "1_read") -> Path:
    out = INTERIM / stage / name
    out.mkdir(parents=True, exist_ok=True)
    with open(out / "recordings.pkl", "wb") as f:   # plain dicts, so it loads without this package too
        pickle.dump([vars(r) for r in recordings], f, protocol=pickle.HIGHEST_PROTOCOL)
    pd.DataFrame([r.index_row() for r in recordings]).to_csv(out / "index.csv", index=False, encoding="utf-8")
    (out / "warnings.txt").write_text("\n".join(warnings) + ("\n" if warnings else ""), encoding="utf-8")
    return out


def load_dataset(name: str, stage: str = "1_read") -> list[Recording]:
    with open(INTERIM / stage / name / "recordings.pkl", "rb") as f:
        return [Recording(**d) for d in pickle.load(f)]
