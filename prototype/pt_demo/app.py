"""Live demo loop: camera or video -> pose -> angle -> reps -> errors -> feedback on screen (and voice)."""
import sys
import time
from pathlib import Path

import cv2

from .exercise import load_exercise
from .feedback import Feedback
from .overlay import render
from .pose import PoseEstimator
from .tracker import ExerciseTracker

REPORT_DIR = Path(__file__).resolve().parent.parent / "reports"
WINDOW = "AI Physical Therapy - demo"


def open_source(source: str):
    """Returns (capture, is_live). A number means a webcam index; anything else is a video file."""
    if source.isdigit():
        backend = cv2.CAP_DSHOW if sys.platform == "win32" else cv2.CAP_ANY
        cap = cv2.VideoCapture(int(source), backend)
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
        return cap, True
    return cv2.VideoCapture(source), False


def print_rep(rep):
    verdict = "OK" if rep.correct else "errors: " + ", ".join(rep.errors)
    print(f"  Rep {rep.number}: peak {rep.peak_angle:.0f} deg | ROM {rep.rom:.0f} deg | "
          f"{rep.duration_s:.1f} s | score {rep.score:.0f} | {verdict}")


def print_summary(s: dict):
    print("\nSession summary")
    if not s.get("reps"):
        print("  No complete reps were counted.")
        return
    print(f"  Reps: {s['reps']} ({s['correct']} correct, {s['incorrect']} incorrect)")
    print(f"  Best ROM: {s['best_rom_deg']:.0f} deg (peak angle {s['best_peak_angle_deg']:.0f}, "
          f"target {s['target_angle_deg']:.0f})")
    if s["errors"]:
        print("  Errors: " + ", ".join(f"{k} x{v}" for k, v in s["errors"].items()))
    p = s["parts"]
    print(f"  Score: {s['session_score']:.0f}/100  (ROM {p['rom_achievement']:.0%}, correct {p['correct_ratio']:.0%}, "
          f"tempo {p['tempo_consistency']:.0%}, stability {p['stability']:.0%})")


def run(args):
    ex = load_exercise(args.exercise)
    cap, live = open_source(args.source)
    if not cap.isOpened():
        raise SystemExit(f"Cannot open video source: {args.source}")
    src_fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    mirror = live if args.mirror is None else args.mirror
    show = not args.no_window

    estimator = PoseEstimator(args.model)
    tracker = ExerciseTracker(ex, side=args.side)
    feedback = Feedback(voice=args.voice)
    writer = None

    print(f"\n{ex.name}  ({ex.camera_view} view)\n  {ex.setup_hint}")
    if show:
        print("  Keys: q = quit, r = reset, v = voice on/off, space = pause\n")
        cv2.namedWindow(WINDOW, cv2.WINDOW_NORMAL)
    feedback.offer([(1, "info", ex.setup_hint)], 0.0)

    t0 = time.monotonic()
    frame_i, fps, last_tick = 0, 0.0, time.monotonic()
    display, paused = None, False
    try:
        while True:
            if not paused:
                ok, frame = cap.read()
                if not ok:
                    break
                t = (time.monotonic() - t0) if live else frame_i / src_fps
                frame_i += 1

                xy, vis = estimator.detect(frame, t * 1000)
                res = tracker.process(xy, vis, t)
                feedback.offer(res.messages, t)
                if res.rep:
                    print_rep(res.rep)

                tick = time.monotonic()
                fps = 0.9 * fps + 0.1 / max(tick - last_tick, 1e-3)
                last_tick = tick

                display = cv2.flip(frame, 1) if mirror else frame.copy()
                render(display, ex, res, tracker.session, feedback.current(t), fps, feedback.voice, mirror)
                if args.save_video:
                    if writer is None:
                        h, w = display.shape[:2]
                        writer = cv2.VideoWriter(args.save_video, cv2.VideoWriter_fourcc(*"mp4v"), src_fps, (w, h))
                    writer.write(display)

            if show and display is not None:
                cv2.imshow(WINDOW, display)
                wait = 1
                if not live and not paused:  # play files at their real speed
                    ahead = frame_i / src_fps - (time.monotonic() - t0)
                    wait = max(1, int(ahead * 1000))
                key = cv2.waitKey(30 if paused else wait) & 0xFF
                if key in (ord("q"), 27) or cv2.getWindowProperty(WINDOW, cv2.WND_PROP_VISIBLE) < 1:
                    break
                if key == ord("r"):
                    tracker.reset()
                    print("  (reset)")
                elif key == ord("v"):
                    feedback.voice = not feedback.voice
                elif key == ord(" "):
                    paused = not paused
    finally:
        cap.release()
        if writer is not None:
            writer.release()
        estimator.close()
        if show:
            cv2.destroyAllWindows()

    summary = tracker.session.summary()
    print_summary(summary)
    if summary.get("reps"):
        print(f"  Report saved: {tracker.session.save(REPORT_DIR)}")
    return summary
