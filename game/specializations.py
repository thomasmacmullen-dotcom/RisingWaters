"""Crew specialization descriptions shared by rules and interface."""
from types import MappingProxyType

ROLE_HINTS = MappingProxyType({
    "Scout": ("Uphill walk: 1 AP", "K: survey adjacent land"),
    "Engineer": ("H: free repair once/turn aboard", "K: reinforce damaged land"),
    "Medic": ("+1 flotation on water entry", "K: aid adjacent teammate"),
    "Researcher": ("G: recover within 2 hexes", "Select researcher, not vessel"),
})

TARGET_ABILITIES = MappingProxyType({
    "Scout": "Survey",
    "Engineer": "Reinforce",
    "Medic": "Medical aid",
})
ABILITY_COST = 1
