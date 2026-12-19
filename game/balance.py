"""Explicit pacing rules, independent of graphics and random generation.

Alpha 8 remains available for reproducible comparisons. Standard is the
provisional Beta 1 desktop default, not a claim of final competitive balance.
"""
from dataclasses import dataclass
from types import MappingProxyType


@dataclass(frozen=True)
class Pace:
    key: str
    label: str
    action_points: int
    tide_interval: int

    def __post_init__(self):
        if (type(self.action_points) is not int or self.action_points < 1
                or type(self.tide_interval) is not int or self.tide_interval < 1):
            raise ValueError("Pacing requires positive integer points and tide interval.")


ALPHA8 = Pace("alpha8", "Alpha 8", 4, 3)
STANDARD = Pace("standard", "Standard", 5, 4)
PACES = MappingProxyType({p.key: p for p in (ALPHA8, STANDARD)})


@dataclass(frozen=True)
class CrewBalance:
    """Rescue rewards, artifact prices and medical aid, independent of pacing."""
    key: str
    label: str
    rescue: tuple[int, int, int, int]
    relic_points: int
    researcher_bonus: int
    medical_aid: int

    @property
    def rescue_values(self):
        return MappingProxyType(dict(zip(("Scout", "Engineer", "Medic", "Researcher"), self.rescue)))

    def artifact_points(self, kind, *, researcher=False):
        base = self.relic_points if kind.name == "OBSERVATORY_RELIC" else kind.points
        return base + (self.researcher_bonus if researcher else 0)


BASELINE = CrewBalance("beta1", "Beta 1", (3, 4, 5, 6), 4, 1, 1)
TUNED = CrewBalance("tuned", "Tuned crew", (4, 4, 5, 5), 5, 0, 2)
CREW_BALANCES = MappingProxyType({b.key: b for b in (BASELINE, TUNED)})
