"""Turn phase names shared by the rule engine and board view."""
from enum import Enum


class TurnPhase(Enum):
    PREPARATION = "Preparation"
    MANEUVER = "Maneuver"
    COASTAL_COLLAPSE = "Coastal collapse"
    OCEAN_ACTIVITY = "Ocean activity"
    COMPLETE = "Complete"


PHASE_ORDER = (TurnPhase.PREPARATION, TurnPhase.MANEUVER,
               TurnPhase.COASTAL_COLLAPSE, TurnPhase.OCEAN_ACTIVITY)
