"""Original seeded Great Surge forecast and fair final-round scheduling."""
from dataclasses import dataclass
from enum import Enum
from random import Random

UNSTABLE_PERCENT = 35
CRITICAL_PERCENT = 45
MAX_TRIGGER_PERCENT = 60

class SurgeStage(Enum):
    DISABLED = "Disabled"
    STABLE = "Stable"
    UNSTABLE = "Unstable"
    CRITICAL = "Critical"
    WARNING = "Warning"
    FINAL_ROUND = "Final round"
    STRUCK = "Great Surge"

@dataclass(frozen=True)
class SurgeOutcome:
    round: int
    lost: tuple[str, ...]
    vessels: tuple[str, ...]
    submerged: tuple

class GreatSurge:
    """Only risk stages are public; the seed-dependent threshold stays private."""
    def __init__(self, seed, land_count, enabled=True):
        self.enabled = enabled
        self.land_count = land_count
        self._threshold = Random(f"rising-waters-great-surge:{seed}").randint(
            CRITICAL_PERCENT, MAX_TRIGGER_PERCENT)
        self.final_round = None
        self.outcome = None

    def percent(self, flooded):
        return 100 * len(flooded) // self.land_count

    def observe(self, flooded, round_number):
        # If reached mid-round, let this round finish, then give every
        # unresolved expedition one whole round. Never move the deadline.
        if self.enabled and self.final_round is None and self.percent(flooded) >= self._threshold:
            self.final_round = round_number + 1

    def stage(self, flooded, round_number):
        if not self.enabled:
            return SurgeStage.DISABLED
        if self.outcome is not None:
            return SurgeStage.STRUCK
        if self.final_round is not None:
            return SurgeStage.FINAL_ROUND if round_number >= self.final_round else SurgeStage.WARNING
        percent = self.percent(flooded)
        if percent >= CRITICAL_PERCENT:
            return SurgeStage.CRITICAL
        if percent >= UNSTABLE_PERCENT:
            return SurgeStage.UNSTABLE
        return SurgeStage.STABLE

    def due(self, round_number):
        return self.enabled and self.final_round == round_number and self.outcome is None
