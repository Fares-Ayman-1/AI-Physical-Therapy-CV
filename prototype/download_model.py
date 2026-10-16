"""Download a MediaPipe Pose Landmarker model into models/.   Usage: python download_model.py [lite|full|heavy]"""
import sys
import urllib.request
from pathlib import Path

URL = ("https://storage.googleapis.com/mediapipe-models/pose_landmarker/"
       "pose_landmarker_{m}/float16/latest/pose_landmarker_{m}.task")


def main():
    model = sys.argv[1] if len(sys.argv) > 1 else "full"
    if model not in ("lite", "full", "heavy"):
        raise SystemExit("model must be lite, full or heavy")
    out = Path(__file__).resolve().parent / "models" / f"pose_landmarker_{model}.task"
    out.parent.mkdir(exist_ok=True)
    if out.exists():
        print(f"Already downloaded: {out}")
        return
    print(f"Downloading {model} model ...")
    urllib.request.urlretrieve(URL.format(m=model), out)
    print(f"Saved {out} ({out.stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
