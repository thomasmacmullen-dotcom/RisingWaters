"""Seeded roaming marine threats and deterministic water-only path planning."""
from collections import deque
from dataclasses import dataclass, replace
from enum import Enum
from random import Random
from types import MappingProxyType
from typing import Callable, Mapping
from game.board import Board, Hex, Terrain


class CreatureKind(Enum):
    STALKER = "Reef Stalker"
    LEVIATHAN = "Great Leviathan"
    MANTA = "Giant Manta"


SPEED = MappingProxyType({
    CreatureKind.STALKER: 2, CreatureKind.LEVIATHAN: 1, CreatureKind.MANTA: 3,
})
SENSE_RANGE = 5
MAX_HULL_STRAIN = 2
REPAIR_COST = 1
CREATURE_HINTS = MappingProxyType({
    CreatureKind.STALKER: "Drains swimmer flotation",
    CreatureKind.LEVIATHAN: "Damages vessel hulls",
    CreatureKind.MANTA: "Pushes boats and swimmers",
})


@dataclass(frozen=True)
class Creature:
    id: str
    kind: CreatureKind
    coord: Hex
    facing: Hex

    @property
    def speed(self):
        return SPEED[self.kind]


@dataclass(frozen=True)
class MarinePlan:
    creature: Creature
    path: tuple[Hex, ...]
    target: str | None = None
    mode: str = "patrol"

    @property
    def destination(self):
        return self.path[-1] if self.path else self.creature.coord


@dataclass(frozen=True)
class MarineOutcome:
    kind: CreatureKind
    creature_id: str
    round: int
    path: tuple[Hex, ...]
    target: str | None
    effect: str
    detail: str


def reachable_paths(origin: Hex, passable: Callable[[Hex], bool], limit: int):
    """Shortest deterministic paths (excluding origin), including staying put."""
    paths = {origin: ()}
    queue = deque([origin])
    while queue:
        current = queue.popleft()
        if len(paths[current]) == limit:
            continue
        for h in sorted(current.neighbors()):
            if h not in paths and passable(h):
                paths[h] = (*paths[current], h)
                queue.append(h)
    return paths


class Marine:
    def __init__(self, board: Board, vessel_positions=(), *, enabled=True):
        self.enabled = enabled
        self.seed = board.seed
        self._creatures = {}
        self._order = list(CreatureKind)
        self._index = 0
        rng = Random(f"rising-waters-marine:{board.seed}")
        rng.shuffle(self._order)
        if not enabled:
            return
        occupied = set(vessel_positions)
        stations = {s.coord for s in board.stations}
        land = {t.coord for t in board.land}
        sea = sorted(h for h,t in board.tiles.items() if t.terrain is Terrain.SEA)
        for i,kind in enumerate(CreatureKind,1):
            preferred = [h for h in sea if h not in occupied
                         and min(h.distance(n) for n in land) in (1,2)
                         and all(h.distance(n)>=2 for n in occupied|stations)]
            candidates = preferred or [h for h in sea if h not in occupied]
            coord = rng.choice(candidates)
            cid = f"M{i}"
            self._creatures[cid] = Creature(cid,kind,coord,rng.choice(coord.neighbors()))
            occupied.add(coord)

    def clear_after_surge(self):
        self._creatures.clear()
        self.enabled=False

    @property
    def creatures(self):
        return MappingProxyType(self._creatures)

    @property
    def positions(self):
        return frozenset(c.coord for c in self._creatures.values())

    @property
    def next_creature(self):
        if not self.enabled:
            return None
        kind = self._order[self._index % len(self._order)]
        return next(c for c in self._creatures.values() if c.kind is kind)

    @property
    def activations(self):
        return self._index

    def paths(self, is_water, occupied, blocked=(), *, limit=None):
        creature = self.next_creature
        if creature is None:
            return {}
        excluded = set(occupied) | set(blocked) | (self.positions - {creature.coord})
        return reachable_paths(creature.coord, lambda h: is_water(h) and h not in excluded,
                               creature.speed if limit is None else limit)

    def plan(self, is_water, swimmers: Mapping[str, Hex], vessels: Mapping[str, Hex],
             staffed: set[str], *, blocked=(), flood_site=None):
        """Choose a reachable target, follow water paths and stop adjacent.

        Stalker pursues swimmers; Leviathan pursues vessels (staffed first),
        falling back to swimmers; Manta pursues swimmers or staffed vessels.
        No target means investigate the latest flood, then use seeded patrols.
        """
        creature = self.next_creature
        if creature is None:
            return None
        paths = self.paths(is_water, (*swimmers.values(), *vessels.values()),
                           blocked, limit=SENSE_RANGE)
        kind = creature.kind
        if kind is CreatureKind.STALKER:
            groups = (swimmers,)
        elif kind is CreatureKind.LEVIATHAN:
            groups = ({k:v for k,v in vessels.items() if k in staffed},
                      {k:v for k,v in vessels.items() if k not in staffed}, swimmers)
        else:
            groups = ({**swimmers, **{k:v for k,v in vessels.items() if k in staffed}},)
        for group in groups:
            choices = []
            for actor,target in group.items():
                if creature.coord.distance(target)>SENSE_RANGE:
                    continue
                for point,path in paths.items():
                    if point.distance(target)==1:
                        choices.append((len(path), actor, point, path))
            if choices:
                _,actor,_,path = min(choices)
                return MarinePlan(creature, path[:creature.speed], actor, "pursuit")
        if flood_site is not None:
            choices = [(len(p), h, p) for h,p in paths.items() if h.distance(flood_site)<=1]
            if choices:
                _,_,path = min(choices)
                return MarinePlan(creature, path[:creature.speed], mode="investigate")
        # Untargeted animals move a single seeded step rather than rushing
        # across open water. The active animal and full range are public.
        neighbors = sorted(h for h,p in paths.items() if len(p)==1)
        rng = Random(f"{self.seed}:marine-patrol:{self._index}")
        return MarinePlan(creature, (rng.choice(neighbors),) if neighbors else ())

    def commit(self, plan: MarinePlan):
        if plan.creature != self.next_creature:
            raise ValueError("Stale marine activation plan.")
        creature = plan.creature
        if plan.path:
            old = plan.path[-2] if len(plan.path)>1 else creature.coord
            dest = plan.destination
            facing = Hex(2*dest.q-old.q,2*dest.r-old.r)
            self._creatures[creature.id] = replace(creature, coord=dest, facing=facing)
        self._index += 1
