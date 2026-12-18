"""Consumable expedition field notes, with preparation and reactive effects."""
from dataclasses import dataclass
from enum import Enum
from types import MappingProxyType
from game.deployment import Team


class TacticKind(Enum):
    RALLY = "Rally Orders"
    ROUTE = "Route Plan"
    CLEARANCE = "Wreckage Clearance"
    BEACON = "Rescue Beacon"
    BRACE = "Hull Brace"


PREPARATION_TACTICS = (TacticKind.RALLY, TacticKind.ROUTE, TacticKind.CLEARANCE)
DEFENSIVE_TACTICS = (TacticKind.BEACON, TacticKind.BRACE)
HAND_LIMIT = 4
COPIES_PER_TACTIC = 2
TACTIC_HINTS = MappingProxyType({
    TacticKind.RALLY: "+1 AP for this Maneuver (5 total).",
    TacticKind.ROUTE: "Own crew on land/water: next costly move is 1 AP cheaper.",
    TacticKind.CLEARANCE: "Clear wreckage within 2 hexes of your crew.",
    TacticKind.BEACON: "Automatically cancel one Stalker hit on your swimmer.",
    TacticKind.BRACE: "Automatically cancel one Leviathan hull hit on your staffed boat.",
})


@dataclass(frozen=True)
class DefenseOutcome:
    team: Team
    tactic: TacticKind
    target: str
