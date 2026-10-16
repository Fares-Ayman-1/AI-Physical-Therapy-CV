"""Phase 1 (READ): read every dataset into the common Recording format.

    python -m data_pipeline.read                      # all datasets except qevd (~5-10 min first time)
    python -m data_pipeline.read uiprmd irds          # only some
    python -m data_pipeline.read keraal --limit 20    # quick try on 20 recordings
    python -m data_pipeline.read qevd --limit 2       # the slow one (MediaPipe on long videos)

Output (data/interim/1_read/):
    <dataset>/recordings.pkl   all recordings (load with data_pipeline.recording.load_dataset)
    <dataset>/index.csv        one row per recording (open in Excel)
    <dataset>/warnings.txt     problems found in the raw data
    report.md                  summary of everything
    skeleton_check.png         one skeleton per dataset, to check by eye
"""
from __future__ import annotations

import argparse
import sys
import time
import traceback

from .readers import DEFAULT, READERS
from .readers.common import Log
from .recording import save_dataset
from .report import draw_check, write_report


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("datasets", nargs="*", help=f"any of: {', '.join(READERS)} (default: {' '.join(DEFAULT)})")
    p.add_argument("--limit", type=int, help="read only the first N recordings of each dataset (for testing)")
    args = p.parse_args()
    names = args.datasets or DEFAULT
    unknown = [n for n in names if n not in READERS]
    if unknown:
        sys.exit(f"unknown dataset(s): {unknown}. Choose from: {', '.join(READERS)}")

    timings = {}
    for name in names:
        print(f"=== {name}")
        t0, log = time.time(), Log(name)
        try:
            recs = list(READERS[name](limit=args.limit, log=log))
        except FileNotFoundError as e:
            print(f"    skipped: {e}")
            continue
        except Exception:                      # one broken dataset must not stop the others
            print(f"    FAILED, nothing saved for {name}:")
            traceback.print_exc()
            continue
        out = save_dataset(name, recs, log.items, stage="1_read")
        timings[name] = time.time() - t0
        print(f"    {len(recs)} recordings, {len({r.subject for r in recs})} people, "
              f"{len(log.items)} warnings, {timings[name]:.0f} s -> {out}")
    print("report:", write_report("1_read", timings=timings))
    print("check picture:", draw_check("1_read"))


if __name__ == "__main__":
    main()
