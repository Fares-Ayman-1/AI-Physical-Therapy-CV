"""
ExerciseTracker: everything between the pose model and the screen.

pose landmarks -> smoothing -> side choice -> joint angle -> rep counter -> error rules -> results
It has no camera or drawing code, so it can be tested with synthetic poses (see tests/).
"""
from dataclasses import dataclass, field

import numpy as np

from .counter import ACTIVE, RepCounter
from .exercise import Exercise
from .filters import OneEuroFilter
from .geometry import joint_angle
from .landmarks import idx
from .rules import RepJudge
from .session import RepResult, Session

VISIBLE = 0.5            # landmarks below this visibility are not trusted
MISSING_GRACE_S = 1.0    # how long key joints may be hidden before we warn the patient


@dataclass
class FrameResult:
    xy: np.ndarray | None = None
    vis: np.ndarray | None = None
    visible: bool = False
    side: str = "left"
    angle: float | None = None
    state: str = "REST"
    count: int = 0
    live_errors: set = field(default_factory=set)
    messages: list = field(default_factory=list)   # (priority, kind, text) candidates for the feedback manager
    rep: RepResult | None = None


class SidePicker:
    """Picks the body side the camera sees best, and avoids flipping back and forth."""

    def __init__(self, joints: list, fixed: str = "auto"):
        self.joints = joints
        self.fixed = fixed
        self.score = {"left": 0.0, "right": 0.0}
        self.side = "left" if fixed == "auto" else fixed

    def update(self, vis: np.ndarray) -> str:
        if self.fixed != "auto":
            return self.fixed
        for s in ("left", "right"):
            v = float(np.mean([vis[idx(j, s)] for j in self.joints]))
            self.score[s] = 0.9 * self.score[s] + 0.1 * v
        other = "right" if self.side == "left" else "left"
        if self.score[other] > self.score[self.side] + 0.15:
            self.side = other
        return self.side


class ExerciseTracker:
    def __init__(self, exercise: Exercise, side: str = "auto", lang: str = "en", smooth: bool = True):
        self.ex = exercise
        self.lang = lang
        self.filter = OneEuroFilter() if smooth else None
        self.sides = SidePicker(list(exercise.angle_points), side)
        self.counter = RepCounter(exercise.direction, exercise.enter_angle, exercise.exit_angle,
                                  exercise.min_rep_seconds)
        self.judge = RepJudge(exercise)
        self.session = Session(exercise)
        self._missing_since = None
        self._correct_streak = 0

    def reset(self):
        self.counter.reset()
        self.session = Session(self.ex, self.sides.side)
        self._correct_streak = 0

    def _smooth(self, xy, t):
        xy = np.array(xy, dtype=float)
        return self.filter(xy, t) if self.filter is not None else xy

    def process(self, xy, vis, t: float) -> FrameResult:
        """Process one frame. `xy` is (33, 2) pixels or None when no person was found."""
        res = FrameResult(side=self.sides.side, state=self.counter.state, count=self.counter.count,
                          live_errors=set(self.judge.flagged) if self.counter.state == ACTIVE else set())
        if xy is None:
            return self._missing(res, t)

        vis = np.asarray(vis, dtype=float)
        side = self.sides.update(vis)
        self.session.side = side
        xy = self._smooth(xy, t)
        res.xy, res.vis, res.side = xy, vis, side

        needed = [idx(j, side) for j in self.ex.required]
        if np.min(vis[needed]) < VISIBLE:
            return self._missing(res, t)
        self._missing_since = None
        res.visible = True

        a, b, c = (xy[idx(j, side)] for j in self.ex.angle_points)
        angle = joint_angle(a, b, c)
        res.angle = angle
        event = self.counter.update(angle, t)

        if event and event.kind == "started":
            self.judge.start(xy, side)
        if self.counter.state == ACTIVE:
            for rule in self.judge.update(xy):
                res.messages.append((rule.weight, "error", rule.text(self.lang)))
            res.live_errors = set(self.judge.flagged)

        if event and event.kind == "completed":
            errors = self.judge.finish(event.rep)
            res.rep = self.session.add(event.rep, errors)
            if errors:
                self._correct_streak = 0
                top = errors[0]
                if top.id not in self.judge.flagged:   # live errors were already announced
                    res.messages.append((top.weight, "error", top.text(self.lang)))
            else:
                self._correct_streak += 1
                if self._correct_streak % 3 == 0:
                    res.messages.append((0, "good", "Great, keep going!" if self.lang == "en" else "رائع، استمر!"))
                else:
                    res.messages.append((0, "good", "Good rep!" if self.lang == "en" else "تكرار ممتاز!"))
            res.live_errors = set(r.id for r in errors)

        res.state, res.count = self.counter.state, self.counter.count
        return res

    def _missing(self, res: FrameResult, t: float) -> FrameResult:
        if self._missing_since is None:
            self._missing_since = t
        if t - self._missing_since > MISSING_GRACE_S:
            res.messages.append((1, "info", "Make sure your whole body is visible."))
        return res
