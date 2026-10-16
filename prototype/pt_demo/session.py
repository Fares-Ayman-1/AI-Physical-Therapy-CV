"""Per-rep results, the session score, and the saved session report."""
import json
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path

import numpy as np

from .counter import RepStats
from .exercise import Exercise
from .rules import rep_score


@dataclass
class RepResult:
    number: int
    start_angle: float
    peak_angle: float
    rom: float
    duration_s: float
    errors: list = field(default_factory=list)
    score: float = 100.0

    @property
    def correct(self) -> bool:
        return not self.errors


class Session:
    def __init__(self, exercise: Exercise, side: str = ""):
        self.ex = exercise
        self.side = side
        self.reps: list = []
        self.started = time.time()

    def add(self, rep: RepStats, errors: list) -> RepResult:
        result = RepResult(
            number=len(self.reps) + 1,
            start_angle=round(rep.start_angle, 1),
            peak_angle=round(rep.peak_angle, 1),
            rom=round(rep.rom, 1),
            duration_s=round(rep.duration, 2),
            errors=[e.id for e in errors],
            score=rep_score(self.ex, errors),
        )
        self.reps.append(result)
        return result

    @property
    def correct_count(self) -> int:
        return sum(r.correct for r in self.reps)

    def summary(self) -> dict:
        n = len(self.reps)
        if n == 0:
            return {"exercise": self.ex.id, "reps": 0}
        rom_achievement = float(np.mean([min(1.0, r.rom / self.ex.target_rom) for r in self.reps]))
        correct_ratio = self.correct_count / n
        durations = np.array([r.duration_s for r in self.reps])
        tempo = float(np.clip(1 - durations.std() / durations.mean(), 0, 1)) if n > 1 else 1.0
        live_ids = {e.id for e in self.ex.errors if e.type == "metric_max"}
        stability = sum(not (set(r.errors) & live_ids) for r in self.reps) / n
        score = 100 * (0.35 * rom_achievement + 0.35 * correct_ratio + 0.15 * tempo + 0.15 * stability)
        best = max(self.reps, key=lambda r: r.rom)
        error_counts: dict = {}
        for r in self.reps:
            for e in r.errors:
                error_counts[e] = error_counts.get(e, 0) + 1
        return {
            "exercise": self.ex.id,
            "side": self.side,
            "duration_s": round(time.time() - self.started, 1),
            "reps": n,
            "correct": self.correct_count,
            "incorrect": n - self.correct_count,
            "best_rom_deg": best.rom,
            "best_peak_angle_deg": best.peak_angle,
            "target_angle_deg": self.ex.target_angle,
            "errors": error_counts,
            "parts": {
                "rom_achievement": round(rom_achievement, 3),
                "correct_ratio": round(correct_ratio, 3),
                "tempo_consistency": round(tempo, 3),
                "stability": round(stability, 3),
            },
            "session_score": round(score, 1),
        }

    def save(self, folder: Path) -> Path:
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / f"session_{self.ex.id}_{time.strftime('%Y%m%d_%H%M%S')}.json"
        data = {"summary": self.summary(), "reps": [asdict(r) for r in self.reps]}
        path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
        return path
