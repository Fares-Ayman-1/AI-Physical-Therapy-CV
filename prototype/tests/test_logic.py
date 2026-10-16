"""
Tests that need no camera: simulated people doing reps (good and bad) go through the real tracker.

    python -m pytest tests          (or)          python tests/test_logic.py
"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from pt_demo.counter import RepCounter                    # noqa: E402
from pt_demo.exercise import list_exercises, load_exercise  # noqa: E402
from pt_demo.geometry import joint_angle, tilt_from_vertical  # noqa: E402
from pt_demo.landmarks import NAMES                       # noqa: E402
from pt_demo.tracker import ExerciseTracker               # noqa: E402

FPS = 30
rng = np.random.default_rng(0)


def bump(u):
    """0 -> 1 -> 0 smoothly for u in [0, 1]."""
    return 0.5 - 0.5 * np.cos(2 * np.pi * u)


def put(xy, name, p):
    for side in ("left", "right"):
        xy[NAMES[f"{side}_{name}"]] = p


# ---------------------------------------------------------------- simulated squat (side view)
def squat_pose(knee_deg, lean_deg):
    xy = np.zeros((33, 2))
    ankle = np.array([320.0, 420.0])
    knee = ankle + (0, -110)
    th = np.radians(knee_deg)
    hip = knee + 110 * np.array([-np.sin(th), np.cos(th)])       # hip moves back as the knee bends
    ph = np.radians(lean_deg)
    shoulder = hip + 130 * np.array([np.sin(ph), -np.cos(ph)])  # trunk leans forward
    for name, p in [("ankle", ankle), ("knee", knee), ("hip", hip), ("shoulder", shoulder),
                    ("ear", shoulder + (5, -45)), ("elbow", shoulder + (20, 60)), ("wrist", shoulder + (45, 100)),
                    ("heel", ankle + (-10, 10)), ("foot", ankle + (25, 12))]:
        put(xy, name, p)
    xy[0] = shoulder + (20, -40)
    return xy + rng.normal(0, 1.0, xy.shape)


def side_view_visibility():
    vis = np.full(33, 0.3)                     # the far (right) side is hidden
    vis[[0, 7, 11, 13, 15, 23, 25, 27, 29, 31]] = 0.95
    return vis


def run_squats(reps):
    """reps: list of (bottom knee angle, seconds, peak trunk lean)."""
    tracker = ExerciseTracker(load_exercise("squat"))
    vis, t, results = side_view_visibility(), 0.0, []

    def frames(seconds, knee_fn, lean_fn):
        nonlocal t
        n = int(seconds * FPS)
        for i in range(n):
            u = i / max(n - 1, 1)
            res = tracker.process(squat_pose(knee_fn(u), lean_fn(u)), vis, t)
            if res.rep:
                results.append(res.rep)
            t += 1 / FPS

    frames(1.0, lambda u: 170, lambda u: 15)
    for bottom, seconds, lean in reps:
        frames(seconds, lambda u, b=bottom: 170 - (170 - b) * bump(u), lambda u, l=lean: 15 + (l - 15) * bump(u))
        frames(0.7, lambda u: 170, lambda u: 15)
    return tracker, results


def test_geometry():
    assert abs(joint_angle((400, 400), (550, 600), (450, 800)) - 116.57) < 0.1   # example from the guide
    assert abs(tilt_from_vertical((0, 100), (0, 0))) < 1e-6                      # straight up
    assert abs(tilt_from_vertical((0, 100), (100, 0)) - 45) < 1e-6


def test_all_exercise_files_load():
    for name in list_exercises():
        load_exercise(name)


def test_counter_ignores_jitter_near_one_line():
    counter = RepCounter("decrease", enter_angle=140, exit_angle=160, min_rep_seconds=0.8)
    for i in range(300):            # standing still, shaking around 160 deg
        counter.update(160 + rng.normal(0, 4), i / FPS)
    assert counter.count == 0


def test_squat_session():
    reps = [(95, 2.4, 30),    # good
            (122, 2.4, 25),   # not deep enough
            (95, 1.4, 30),    # too fast
            (95, 2.4, 62),    # leans forward too much
            (95, 2.4, 30)]    # good
    tracker, results = run_squats(reps)
    got = [sorted(r.errors) for r in results]
    assert got == [[], ["incomplete_rom"], ["too_fast"], ["trunk_lean"], []], got
    assert tracker.sides.side == "left"
    s = tracker.session.summary()
    assert s["reps"] == 5 and s["correct"] == 2
    assert results[1].score < 100 and results[0].score == 100


# ---------------------------------------------------------------- simulated shoulder abduction (front view)
def abduction_pose(arm_deg, shrug_px):
    xy = np.zeros((33, 2))
    pts = {"left": (360.0, 1), "right": (280.0, -1)}   # the person's left appears on the image right
    for side, (x, d) in pts.items():
        sh = np.array([x, 200.0 - (shrug_px if side == "left" else 0)])
        a = np.radians(arm_deg if side == "left" else 20)
        elbow = sh + 90 * np.array([d * np.sin(a), np.cos(a)])
        xy[NAMES[f"{side}_shoulder"]] = sh
        xy[NAMES[f"{side}_elbow"]] = elbow
        xy[NAMES[f"{side}_wrist"]] = elbow + 80 * np.array([d * np.sin(a), np.cos(a)])
        xy[NAMES[f"{side}_hip"]] = (x - 10 * d, 380.0)
        xy[NAMES[f"{side}_ear"]] = (x - 15 * d, 150.0)
        xy[NAMES[f"{side}_knee"]] = (x - 10 * d, 500.0)
        xy[NAMES[f"{side}_ankle"]] = (x - 10 * d, 610.0)
    xy[0] = (320.0, 140.0)
    return xy + rng.normal(0, 0.8, xy.shape)


def test_shoulder_abduction_session():
    tracker = ExerciseTracker(load_exercise("shoulder_abduction"), side="left")
    vis, t, results = np.full(33, 0.95), 0.0, []
    plan = [(150, 0), (120, 0), (150, 25)]     # good, too low, shrugging
    segments = [(1.0, lambda u: 20, lambda u: 0)]
    for top, shrug in plan:
        segments.append((2.6, lambda u, a=top: 20 + (a - 20) * bump(u), lambda u, s=shrug: s * bump(u)))
        segments.append((0.7, lambda u: 20, lambda u: 0))
    for seconds, arm, shrug in segments:
        n = int(seconds * FPS)
        for i in range(n):
            u = i / max(n - 1, 1)
            res = tracker.process(abduction_pose(arm(u), shrug(u)), vis, t)
            if res.rep:
                results.append(res.rep)
            t += 1 / FPS
    got = [sorted(r.errors) for r in results]
    assert got == [[], ["incomplete_rom"], ["shoulder_shrug"]], got


def test_feedback_priority_and_cooldown():
    from pt_demo.feedback import Feedback
    fb = Feedback()
    fb.offer([(0, "good", "Good rep!")], 0.0)
    fb.offer([(8, "error", "Keep your chest up.")], 1.0)     # more important: replaces at once
    assert fb.current(1.0)[0] == "Keep your chest up."
    fb.offer([(0, "good", "Great, keep going!")], 2.0)       # less important: waits for the cool-down
    assert fb.current(2.0)[0] == "Keep your chest up."
    fb.offer([], 3.6)                                         # cool-down over -> the waiting message appears
    assert fb.current(3.6)[0] == "Great, keep going!"
    fb.offer([(0, "good", "Great, keep going!")], 7.0)       # same sentence within 6 s is not repeated
    assert fb.current(7.0)[0] is None


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            print(f"PASS  {name}")
    print("All tests passed.")
