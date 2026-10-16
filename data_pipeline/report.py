"""Report of a phase: a summary table per dataset + a picture with one skeleton from each dataset.

    data/interim/<stage>/report.md
    data/interim/<stage>/skeleton_check.png   (every skeleton must look like a person;
                                               the person's LEFT side is blue, RIGHT side orange)
"""
from __future__ import annotations

import json
from datetime import date

import numpy as np
import pandas as pd

from .recording import INTERIM, load_dataset
from .skeletons import BONES, SKELETONS

ORDER = ["uiprmd", "irds", "keraal", "execheck", "kimore", "mobiphysio", "qevd"]
TITLES = {"uiprmd": "01 UI-PRMD", "irds": "02 IntelliRehabDS", "keraal": "03 KERAAL", "execheck": "04 ExeCheck",
          "kimore": "05 KIMORE", "mobiphysio": "06 MobiPhysio", "qevd": "07 QEVD-FIT-COACH"}
# one recording to draw per dataset: (exercise, prefer correct)
SHOW = {"uiprmd": "deep_squat", "irds": "shoulder_abduction_right", "keraal": "torso_rotation",
        "execheck": "squat", "kimore": "squatting", "mobiphysio": "abduction", "qevd": "workout"}


def _available(stage):
    return [d for d in ORDER if (INTERIM / stage / d / "index.csv").exists()]


def _label_text(df: pd.DataFrame) -> str:
    parts = []
    c = df["correct"]
    if c.notna().any():
        parts.append(f"correct {int((c == 1).sum())} / incorrect {int((c == 0).sum())}"
                     + (f" / unknown {int(c.isna().sum())}" if c.isna().any() else ""))
    if df["error_type"].notna().any():
        parts.append(f"{df['error_type'].nunique()} error types")
    if df["score"].notna().any():
        s = df["score"].dropna()
        parts.append(f"score {s.min():.0f}-{s.max():.0f} (mean {s.mean():.1f})")
    return "; ".join(parts) or "-"


def write_report(stage: str = "1_read", title: str = "Phase 1 (READ) report", command: str = "read",
                 timings: dict | None = None, extra_md: list[str] | None = None) -> str:
    rows, sections = [], []
    for d in _available(stage):
        df = pd.read_csv(INTERIM / stage / d / "index.csv")
        fps = df["fps"].dropna()
        seg = df["segmented"].map({True: "rep", False: "set"}).fillna("?").value_counts().to_dict()
        rows.append({
            "Dataset": TITLES[d], "Recordings": len(df), "People": df["subject"].nunique(),
            "Exercises": df["exercise"].nunique(), "Skeleton": df["skeleton"].iloc[0],
            "Units": df["units"].iloc[0],
            "FPS": (f"{fps.median():.0f}" + (f" ({fps.min():.0f}-{fps.max():.0f})" if fps.max() - fps.min() > 1 else "")
                    if len(fps) else "-"),
            "Hours": round(df["duration_s"].sum() / 3600, 2),
            "Rep / set": ", ".join(f"{k} {v}" for k, v in seg.items()),
            "Labels": _label_text(df),
            "Missing points": f"{df['nan_frac'].mean():.1%}",
        })
        warn = (INTERIM / stage / d / "warnings.txt").read_text(encoding="utf-8").strip().splitlines()
        ex = df.groupby("exercise").agg(recordings=("rec_id", "size"), people=("subject", "nunique"),
                                        correct=("correct", lambda s: int((s == 1).sum())),
                                        incorrect=("correct", lambda s: int((s == 0).sum())))
        text = [f"### {TITLES[d]}", "", ex.to_markdown(), ""]
        if warn:
            text += [f"**Problems found in the data ({len(warn)}):**", ""]
            text += [f"- {w}" for w in warn[:12]]
            if len(warn) > 12:
                text.append(f"- ... and {len(warn) - 12} more (see `data/interim/{stage}/{d}/warnings.txt`)")
        else:
            text.append("No problems found.")
        sections.append("\n".join(text))
    md = [f"# {title}", "", f"Made on {date.today()} by `python -m data_pipeline.{command}`.", "",
          "## Summary", "", pd.DataFrame(rows).to_markdown(index=False), "",
          "- **rep** = the file holds one repetition; **set** = a whole set (cut into reps in phase 4).",
          "- **Missing points** = joints with no value (NaN), e.g. frames where MediaPipe found no person.",
          "- Check `skeleton_check.png`: every dataset must look like a person.", ""]
    if timings:
        md += ["Reading time: " + ", ".join(f"{k} {v:.0f} s" for k, v in timings.items()), ""]
    md += (extra_md or []) + ["## Per dataset", ""] + sections
    out = INTERIM / stage / "report.md"
    out.write_text("\n".join(md) + "\n", encoding="utf-8")
    return str(out)


def draw_check(stage: str = "1_read", title: str = "Phase 1 check") -> str:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    sets = _available(stage)
    fig, axes = plt.subplots(1, len(sets), figsize=(2.6 * len(sets), 4.2))
    axes = np.atleast_1d(axes)
    for ax, d in zip(axes, sets):
        recs = load_dataset(d, stage)
        pick = [r for r in recs if r.exercise.startswith(SHOW[d]) and r.labels.get("correct") in (1, None)
                and np.isfinite(r.joints).all(axis=(1, 2)).mean() > 0.8] or recs
        rec = pick[0]
        names = SKELETONS[rec.skeleton]
        y_down = "y DOWN" in rec.meta.get("axes", "")
        good = np.flatnonzero(np.isfinite(rec.joints).all(axis=(1, 2)))
        frames = [good[0], good[len(good) // 2]] if len(good) else []
        for f, faded, lw in zip(frames, (True, False), (1.5, 2.6)):
            p = rec.joints[f].copy()
            if rec.units == "normalized" and rec.meta.get("width") and rec.meta.get("height"):
                p[:, 0] *= rec.meta["width"] / rec.meta["height"]     # fractions -> true proportions
            for a, b in BONES[rec.skeleton]:
                i, j = names.index(a), names.index(b)
                both = (a + b).lower()
                side = ("mid" if "left" in both and "right" in both else
                        "left" if "left" in both else "right" if "right" in both else "mid")
                color = {"left": "#1f6feb", "right": "#e8710a", "mid": "#555555"}[side]
                ax.plot([p[i, 0], p[j, 0]], [p[i, 1], p[j, 1]], color=color, lw=lw, alpha=0.3 if faded else 1)
        ax.set_aspect("equal")
        if y_down:
            ax.invert_yaxis()
        if "sensor's left" in rec.meta.get("axes", ""):
            ax.invert_xaxis()                    # Kinect x points to the sensor's left: flip to look natural
        ax.set_xticks([]), ax.set_yticks([])
        ax.set_title(f"{TITLES[d]}\n{rec.exercise}\n{rec.rec_id.split('/')[-1][:22]}", fontsize=7.5)
    fig.suptitle(f"{title}: start of the recording (faded) and middle (solid). "
                 "Person's LEFT = blue, RIGHT = orange", fontsize=10)
    fig.tight_layout()
    out = INTERIM / stage / "skeleton_check.png"
    fig.savefig(out, dpi=130)
    plt.close(fig)
    return str(out)


def main():
    print(write_report())
    print(draw_check())


if __name__ == "__main__":
    main()
