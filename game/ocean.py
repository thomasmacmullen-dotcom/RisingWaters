"""Forecastable seeded ocean conditions and simultaneous end-round drift."""
from collections import Counter
from dataclasses import dataclass
from enum import Enum
from random import Random
from typing import Callable, Mapping
from game.board import Board, Hex, Terrain, DIRECTIONS


class EventKind(Enum):
    CALM = "Calm seas"
    CURRENT = "Strong current"
    STORM = "Storm front"
    DEBRIS = "Floating debris"
    WHIRLPOOL = "Whirlpool"


DETAILS = {
    EventKind.CALM: "No ocean hazard.",
    EventKind.CURRENT: "Drifts one hex at round end.",
    EventKind.STORM: "+1 AP to enter by boat.",
    EventKind.DEBRIS: "Blocks boat and swim entry.",
    EventKind.WHIRLPOOL: "Pulls toward center at round end.",
}


@dataclass(frozen=True)
class OceanEvent:
    round: int
    kind: EventKind
    zone: frozenset[Hex]
    center: Hex | None = None
    direction: tuple[int, int] | None = None

    @property
    def detail(self) -> str:
        return DETAILS[self.kind]

    def blocks(self, coord: Hex) -> bool:
        return self.kind is EventKind.DEBRIS and coord in self.zone

    def vessel_surcharge(self, coord: Hex) -> int:
        return int(self.kind is EventKind.STORM and coord in self.zone)


@dataclass(frozen=True)
class Drift:
    actor_id: str
    origin: Hex
    destination: Hex


@dataclass(frozen=True)
class OceanOutcome:
    event: OceanEvent
    moves: tuple[Drift, ...]
    blocked: tuple[str, ...]
    anchored: tuple[str, ...] = ()


class Ocean:
    """First round calm, then shuffled complete five-event cycles.

    Zones are derived solely from the initial board and event round. Forecasts
    therefore match the condition that actually activates, even as land floods.
    Only currently navigable water inside a zone is affected.
    """

    def __init__(self, board: Board, *, enabled: bool = True):
        self.board = board
        self.enabled = enabled
        self._round = 1
        # Focus on the original coast and approaches rather than distant edges.
        land = tuple(t.coord for t in board.land)
        self._coastal_sea = tuple(sorted(h for h,t in board.tiles.items()
                                        if t.terrain is Terrain.SEA
                                        and any(h.distance(p) <= 2 for p in land)))
        self._current = self.event_for_round(1)
        self._forecast = self.event_for_round(2)

    def event_for_round(self, number: int) -> OceanEvent:
        if type(number) is not int or number < 1:
            raise ValueError("Event round must be a positive integer.")
        if number == 1 or not self.enabled:
            return OceanEvent(number, EventKind.CALM, frozenset())
        cycle, slot = divmod(number-2,len(EventKind))
        order = list(EventKind)
        Random(f"{self.board.seed}:ocean-cycle:{cycle}").shuffle(order)
        kind = order[slot]
        if kind is EventKind.CALM or not self._coastal_sea:
            return OceanEvent(number, EventKind.CALM, frozenset())
        rng = Random(f"{self.board.seed}:ocean-zone:{number}")
        center = rng.choice(self._coastal_sea)
        radius = 3 if kind is EventKind.STORM else 2
        # The original land inside a zone can become affected if subsequently
        # submerged. Stations cannot be part of any hazard zone.
        zone = sorted(h for h,t in self.board.tiles.items()
                      if h.distance(center) <= radius and t.terrain is not Terrain.STATION)
        if kind is EventKind.DEBRIS:
            options = [h for h in zone if h != center and self.board.tiles[h].terrain is Terrain.SEA]
            zone = sorted([center, *rng.sample(options,min(4,len(options)))])
        direction = rng.choice(DIRECTIONS) if kind is EventKind.CURRENT else None
        return OceanEvent(number,kind,frozenset(zone),center,direction)

    @property
    def current(self) -> OceanEvent:
        return self._current

    @property
    def forecast(self) -> OceanEvent:
        return self._forecast

    def advance(self) -> OceanEvent:
        self._round += 1
        self._current = self._forecast
        self._forecast = self.event_for_round(self._round+1)
        return self.current


def drift(event: OceanEvent, occupancy: Mapping[str,Hex],
          is_water: Callable[[Hex],bool], *, protected: frozenset[str] | set[str] = frozenset(),
          blocked_destinations: frozenset[Hex] | set[Hex] = frozenset()) -> OceanOutcome:
    """Plan simultaneous one-hex displacement against a fixed occupancy snapshot.

    Every destination must be navigable, originally vacant and uniquely claimed.
    Conflicting proposals all stay put; no actor ordering advantage or cascading.
    """
    if event.kind not in (EventKind.CURRENT, EventKind.WHIRLPOOL):
        return OceanOutcome(event,(),())
    occupied = set(occupancy.values())
    proposals = {}
    blocked = []
    anchored = []
    for actor, origin in sorted(occupancy.items()):
        if origin not in event.zone or not is_water(origin):
            continue
        if actor in protected:
            anchored.append(actor)
            continue
        if event.kind is EventKind.CURRENT:
            dq, dr = event.direction
            targets = [Hex(origin.q+dq,origin.r+dr)]
        else:
            if origin == event.center:
                continue
            targets = sorted(n for n in origin.neighbors()
                             if n.distance(event.center) < origin.distance(event.center))
        valid = [n for n in targets if is_water(n) and n not in occupied and n not in blocked_destinations]
        if valid:
            proposals[actor] = valid[0]
        else:
            blocked.append(actor)
    counts = Counter(proposals.values())
    moves=[]
    for actor,dest in sorted(proposals.items()):
        if counts[dest] == 1:
            moves.append(Drift(actor,occupancy[actor],dest))
        else:
            blocked.append(actor)
    return OceanOutcome(event,tuple(moves),tuple(sorted(blocked)),tuple(anchored))
