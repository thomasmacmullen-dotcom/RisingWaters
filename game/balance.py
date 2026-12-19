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
