"""Run MediaPipe on many videos AT THE SAME TIME and save the results in the pose cache.
The readers then find every video already done, so `python -m data_pipeline.read` is fast.

    python -m data_pipeline.precache keraal --workers 4
    python -m data_pipeline.precache mobiphysio qevd --workers 4

Safe to stop and restart: finished videos are skipped.
"""
from __future__ import annotations

import argparse
import time
from concurrent.futures import ProcessPoolExecutor, as_completed

from .recording import DATA
from .readers.video_pose import pose_from_video

STRIDE = {"qevd": 2}


def videos_of(dataset: str):
    if dataset == "keraal":
        return sorted((DATA / "03_KERAAL" / "raw").glob("group*/videos/*-Anon-*.*"))
    if dataset == "mobiphysio":
        return sorted((DATA / "06_MobiPhysio" / "raw" / "videos").glob("*.mp4"))
    if dataset == "qevd":
        return sorted((DATA / "07_QEVD-FIT-COACH" / "raw").glob("*/long_range_videos/*.mp4"))
    raise SystemExit(f"no videos for {dataset}; choose keraal, mobiphysio or qevd")


def _one(args):
    video, dataset, stride = args
    t0 = time.time()
    out = pose_from_video(video, dataset, stride=stride)
    return video.name, len(out["joints"]), time.time() - t0


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("datasets", nargs="+")
    p.add_argument("--workers", type=int, default=4, help="videos processed at the same time (default 4)")
    args = p.parse_args()
    for ds in args.datasets:
        jobs = [(v, ds, STRIDE.get(ds, 1)) for v in videos_of(ds)]
        print(f"=== {ds}: {len(jobs)} videos, {args.workers} at a time", flush=True)
        t0, done = time.time(), 0
        with ProcessPoolExecutor(max_workers=args.workers) as pool:
            for fut in as_completed([pool.submit(_one, j) for j in jobs]):
                name, frames, sec = fut.result()
                done += 1
                left = (time.time() - t0) / done * (len(jobs) - done)
                print(f"    {done}/{len(jobs)}  {name:42s} {frames:5d} frames {sec:5.1f} s   ~{left / 60:.0f} min left",
                      flush=True)
        print(f"    done in {(time.time() - t0) / 60:.1f} min", flush=True)


if __name__ == "__main__":
    main()
