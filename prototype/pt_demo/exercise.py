"""Exercise definitions (the knowledge base) loaded from exercises/*.json."""
import json
from dataclasses import dataclass
from pathlib import Path

EXERCISE_DIR = Path(__file__).resolve().parent.parent / "exercises"


@dataclass
class ErrorRule:
    id: str
    type: str                 # "rom" | "too_fast" | "metric_max"
    weight: float
    message: dict
    dimension: str = ""
    metric: str = ""          # for metric_max
    threshold: float = 0.0    # for metric_max
    min_seconds: float = 0.0  # for too_fast

    def text(self, lang: str = "en") -> str:
        return self.message.get(lang) or self.message["en"]


@dataclass
class Exercise:
    id: str
    name: str
    camera_view: str
    setup_hint: str
    angle_points: tuple       # e.g. ("hip", "knee", "ankle"); the angle is measured at the middle point
    angle_label: str
    direction: str            # "decrease" (squat) or "increase" (arm raise)
    rest_angle: float
    enter_angle: float        # crossing this line starts a rep
    exit_angle: float         # crossing back over this line ends the rep (hysteresis)
    target_angle: float
    rom_tolerance: float
    min_rep_seconds: float
    required: list
    errors: list

    @property
    def sign(self) -> int:
        return 1 if self.direction == "increase" else -1

    @property
    def target_rom(self) -> float:
        return abs(self.target_angle - self.rest_angle)

    def progress(self, angle: float) -> float:
        """0 at rest, 1 at the target angle."""
        return (self.sign * (angle - self.rest_angle)) / self.target_rom

    @property
    def total_weight(self) -> float:
        return sum(e.weight for e in self.errors)


def load_exercise(name_or_path: str) -> Exercise:
    path = Path(name_or_path)
    if path.suffix != ".json":
        path = EXERCISE_DIR / f"{name_or_path}.json"
    d = json.loads(path.read_text(encoding="utf-8"))
    errors = [ErrorRule(**{k: v for k, v in e.items() if not k.startswith("_")}) for e in d["errors"]]
    ex = Exercise(
        id=d["id"], name=d["name"], camera_view=d["camera_view"], setup_hint=d["setup_hint"],
        angle_points=tuple(d["angle"]["points"]), angle_label=d["angle"]["label"],
        direction=d["direction"], rest_angle=d["rest_angle"], enter_angle=d["enter_angle"],
        exit_angle=d["exit_angle"], target_angle=d["target_angle"], rom_tolerance=d["rom_tolerance"],
        min_rep_seconds=d["min_rep_seconds"], required=d["required"], errors=errors,
    )
    if ex.sign * ex.enter_angle <= ex.sign * ex.exit_angle:
        raise ValueError(f"{path.name}: enter_angle must be further into the movement than exit_angle")
    return ex


def list_exercises() -> list:
    return sorted(p.stem for p in EXERCISE_DIR.glob("*.json"))
