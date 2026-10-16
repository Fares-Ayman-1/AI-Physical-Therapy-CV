"""Repetition counter: a two-state machine with two threshold lines (hysteresis)."""
from dataclasses import dataclass

REST, ACTIVE = "REST", "ACTIVE"


@dataclass
class RepStats:
    start_t: float
    start_angle: float
    peak_t: float
    peak_angle: float
    end_t: float = 0.0

    @property
    def duration(self) -> float:
        return self.end_t - self.start_t

    @property
    def rom(self) -> float:
        return abs(self.peak_angle - self.start_angle)

    @property
    def going_s(self) -> float:
        """Time from the start to the deepest/highest point (e.g. going down in a squat)."""
        return self.peak_t - self.start_t

    @property
    def returning_s(self) -> float:
        return self.end_t - self.peak_t


@dataclass
class RepEvent:
    kind: str                 # "started" | "completed" | "ignored"
    rep: RepStats


class RepCounter:
    """
    REST --(angle passes the enter line)--> ACTIVE --(angle passes back over the exit line)--> REST (+1 rep)

    Between the two lines nothing changes, so jitter near one line cannot create fake reps.
    The rep's start time is the last moment the body was fully at rest, so the measured
    duration covers the whole movement, not just the part between the two lines.
    """

    def __init__(self, direction: str, enter_angle: float, exit_angle: float, min_rep_seconds: float):
        self.sign = 1 if direction == "increase" else -1
        self.enter = self.sign * enter_angle
        self.exit = self.sign * exit_angle
        self.min_rep_seconds = min_rep_seconds
        self.reset()

    def reset(self):
        self.state = REST
        self.count = 0
        self.current: RepStats | None = None
        self._rest_t = None
        self._rest_angle = None

    def update(self, angle: float, t: float) -> RepEvent | None:
        x = self.sign * angle
        if self.state == REST:
            if x <= self.exit:
                self._rest_t, self._rest_angle = t, angle
            if x > self.enter:
                self.state = ACTIVE
                start_t = self._rest_t if self._rest_t is not None else t
                start_angle = self._rest_angle if self._rest_angle is not None else angle
                self.current = RepStats(start_t, start_angle, t, angle)
                return RepEvent("started", self.current)
            return None

        rep = self.current
        if x > self.sign * rep.peak_angle:
            rep.peak_angle, rep.peak_t = angle, t
        if x < self.exit:
            self.state = REST
            self.current = None
            rep.end_t = t
            self._rest_t, self._rest_angle = t, angle
            if rep.duration < self.min_rep_seconds:
                return RepEvent("ignored", rep)
            self.count += 1
            return RepEvent("completed", rep)
        return None
