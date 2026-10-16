"""
AI Physical Therapy - live demo.

    python run_demo.py                               # squat, webcam
    python run_demo.py --exercise shoulder_abduction --side right --voice
    python run_demo.py --source my_squats.mp4        # analyse a recorded video
"""
import argparse

from pt_demo.app import run
from pt_demo.exercise import list_exercises


def main():
    p = argparse.ArgumentParser(description="Camera-based rehab exercise coach (prototype).")
    p.add_argument("--exercise", default="squat", choices=list_exercises())
    p.add_argument("--source", default="0", help="webcam number (0, 1, ...) or a video file path")
    p.add_argument("--side", default="auto", choices=["auto", "left", "right"],
                   help="body side to measure; auto = the side the camera sees best")
    p.add_argument("--model", default="full", choices=["lite", "full", "heavy"],
                   help="MediaPipe model size: lite is fastest, heavy is most accurate")
    p.add_argument("--voice", action="store_true", help="speak the feedback (Windows voice)")
    p.add_argument("--mirror", action=argparse.BooleanOptionalAction, default=None,
                   help="mirror the picture (default: on for webcam, off for files)")
    p.add_argument("--save-video", metavar="OUT.mp4", help="also save the annotated video")
    p.add_argument("--no-window", action="store_true", help="process without showing a window")
    run(p.parse_args())


if __name__ == "__main__":
    main()
