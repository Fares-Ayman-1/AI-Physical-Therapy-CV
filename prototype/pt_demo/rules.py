"""Error detection: live checks while a rep is in progress, and end-of-rep checks."""
import numpy as np

from .counter import RepStats
from .exercise import Exercise
from .geometry import joint_angle, trunk_tilt
from .landmarks import idx


# ---- metrics: each returns a number (or None when it cannot be measured) ----

def _trunk_tilt(xy, side, base):
    return trunk_tilt(xy, side)


def _trunk_tilt_change(xy, side, base):
    return abs(trunk_tilt(xy, side) - trunk_tilt(base, side))


def _shoulder_elevation(xy, side, base):
    """How much the shoulder moved up toward the ear since the rep started (0.3 = 30% closer)."""
    ear, sh = idx("ear", side), idx("shoulder", side)
    gap_now = xy[sh][1] - xy[ear][1]
    gap_base = base[sh][1] - base[ear][1]
    if gap_base < 5:  # ear not clearly above the shoulder: cannot judge
        return None
    return (gap_base - gap_now) / gap_base


def _upper_arm_drift(xy, side, base):
    """How much the upper arm moved away from its starting position (degrees)."""
    pts = [idx(j, side) for j in ("hip", "shoulder", "elbow")]
    return abs(joint_angle(*xy[pts]) - joint_angle(*base[pts]))


METRICS = {
    "trunk_tilt": _trunk_tilt,
    "trunk_tilt_change": _trunk_tilt_change,
    "shoulder_elevation": _shoulder_elevation,
    "upper_arm_drift": _upper_arm_drift,
}


class RepJudge:
    """Collects measurements during one rep and decides which errors happened."""

    def __init__(self, exercise: Exercise):
        self.ex = exercise
        self.live_rules = [e for e in exercise.errors if e.type == "metric_max"]
        for e in self.live_rules:
            if e.metric not in METRICS:
                raise ValueError(f"unknown metric '{e.metric}' in {exercise.id}")
        self.start(None, "left")

    def start(self, xy, side: str):
        self.baseline = None if xy is None else np.array(xy, copy=True)
        self.side = side
        self.maxima: dict = {}
        self.flagged: set = set()

    def update(self, xy) -> list:
        """Call every frame during a rep. Returns errors that just appeared (for instant feedback)."""
        fired = []
        if self.baseline is None:
            return fired
        for rule in self.live_rules:
            value = METRICS[rule.metric](xy, self.side, self.baseline)
            if value is None or np.isnan(value):
                continue
            self.maxima[rule.metric] = max(self.maxima.get(rule.metric, value), value)
            if value > rule.threshold and rule.id not in self.flagged:
                self.flagged.add(rule.id)
                fired.append(rule)
        return fired

    def finish(self, rep: RepStats) -> list:
        """Call when a rep ends. Returns all errors of the rep, most important first."""
        errors = [r for r in self.ex.errors if r.id in self.flagged]
        s = self.ex.sign
        for rule in self.ex.errors:
            if rule.type == "rom" and s * rep.peak_angle < s * self.ex.target_angle - self.ex.rom_tolerance:
                errors.append(rule)
            elif rule.type == "too_fast" and rep.duration < rule.min_seconds:
                errors.append(rule)
        return sorted(errors, key=lambda r: -r.weight)


def rep_score(exercise: Exercise, errors: list) -> float:
    """Penalty score (from the MyoMechanix idea): 100 minus the weight of the errors found."""
    lost = sum(e.weight for e in errors)
    return round(100.0 * (1 - lost / exercise.total_weight), 1)
