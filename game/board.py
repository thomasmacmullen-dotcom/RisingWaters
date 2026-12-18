"""Deterministic axial-hex island generation, with no graphics dependencies."""
from collections import deque
from dataclasses import dataclass
from enum import Enum
from math import atan2, cos, sin, sqrt
from random import Random
from types import MappingProxyType
from typing import Mapping

DIRECTIONS = ((1, 0), (1, -1), (0, -1), (-1, 0), (-1, 1), (0, 1))
DEFAULT_SEED = 2026
BOARD_RADIUS = 8
LAND_COUNT = 61


@dataclass(frozen=True, order=True)
class Hex:
    q: int
    r: int

    @property
    def s(self) -> int:
        return -self.q - self.r

    def neighbors(self) -> tuple["Hex", ...]:
        return tuple(Hex(self.q + dq, self.r + dr) for dq, dr in DIRECTIONS)

    def distance(self, other: "Hex" = None) -> int:
        other = other if other is not None else Hex(0, 0)
        return max(abs(self.q - other.q), abs(self.r - other.r), abs(self.s - other.s))

    def world_xz(self, size: float = 1.0) -> tuple[float, float]:
        """Pointy-topped axial hexes projected into the horizontal XZ plane."""
        return size * sqrt(3) * (self.q + self.r / 2), size * 1.5 * self.r


class Terrain(Enum):
    SEA = ("Ocean", 0, False)
    LOWLAND = ("Coastal lowlands", 1, True)
    GRASSLAND = ("Grasslands", 2, True)
    HIGHLAND = ("Highlands", 3, True)
    PEAK = ("Rocky peaks", 4, True)
    STATION = ("Rescue station", 0, False)

    def __init__(self, label: str, elevation: int, land: bool):
        self.label = label
        self.elevation = elevation
        self.land = land


@dataclass(frozen=True)
class Tile:
    coord: Hex
    terrain: Terrain
    coastal_depth: int = 0
    stability: int | None = None
    station_name: str | None = None

    @property
    def elevation(self) -> int:
        return self.terrain.elevation

    @property
    def is_land(self) -> bool:
        return self.terrain.land


@dataclass(frozen=True)
class Board:
    seed: int
    tiles: Mapping[Hex, Tile]
    radius: int = BOARD_RADIUS

    def neighbors(self, coord: Hex) -> tuple[Tile, ...]:
        return tuple(self.tiles[n] for n in coord.neighbors() if n in self.tiles)

    @property
    def land(self) -> tuple[Tile, ...]:
        return tuple(tile for tile in self.tiles.values() if tile.is_land)

    @property
    def stations(self) -> tuple[Tile, ...]:
        return tuple(tile for tile in self.tiles.values() if tile.terrain is Terrain.STATION)


def hex_disk(radius: int) -> tuple[Hex, ...]:
    if radius < 0:
        raise ValueError("Radius must be nonnegative.")
    return tuple(Hex(q, r) for q in range(-radius, radius + 1)
                 for r in range(-radius, radius + 1)
                 if abs(q + r) <= radius)


def coastal_depths(land: set[Hex]) -> dict[Hex, int]:
    """Breadth-first distance from coastline; exposed land has depth 1."""
    depths = {h: 1 for h in land if any(n not in land for n in h.neighbors())}
    queue = deque(sorted(depths))
    while queue:
        current = queue.popleft()
        for neighbor in current.neighbors():
            if neighbor in land and neighbor not in depths:
                depths[neighbor] = depths[current] + 1
                queue.append(neighbor)
    return depths


def generate_board(seed: int = DEFAULT_SEED) -> Board:
    """Grow connected land from a core using seeded, directional shoreline noise."""
    if not isinstance(seed, int) or isinstance(seed, bool):
        raise TypeError("Island seed must be an integer.")
    rng = Random(seed)
    land = set(hex_disk(3))
    phase_a, phase_b = rng.uniform(0, 6.283), rng.uniform(0, 6.283)
    # Seeded radial lobes vary the shoreline without creating disconnected land.
    while len(land) < LAND_COUNT:
        frontier = sorted({n for h in land for n in h.neighbors()
                           if n not in land and n.distance() <= 5})
        scores = []
        for h in frontier:
            x, z = h.world_xz()
            theta = atan2(z, x)
            distance = sqrt(x*x + z*z) / sqrt(3)
            score = distance + .85 * sin(3*theta + phase_a) + .48 * cos(5*theta + phase_b)
            score += rng.uniform(-.70, .70)
            scores.append(score)
        land.add(frontier[min(range(len(frontier)), key=scores.__getitem__)])

    depth = coastal_depths(land)
    stations = {Hex(0, -7): "Cove Station", Hex(7, 0): "Beacon Station",
                Hex(-7, 7): "Harbor Station"}
    result = {}
    for h in hex_disk(BOARD_RADIUS):
        if h in land:
            d = depth[h]
            terrain = (Terrain.LOWLAND if d == 1 else Terrain.GRASSLAND if d == 2
                       else Terrain.HIGHLAND if d == 3 else Terrain.PEAK)
            # Stability is a future flooding input, not a functioning rule yet.
            stability = min(5, max(1, terrain.elevation + rng.choice((-1, 0, 1))))
            result[h] = Tile(h, terrain, d, stability)
        elif h in stations:
            result[h] = Tile(h, Terrain.STATION, station_name=stations[h])
        else:
            result[h] = Tile(h, Terrain.SEA)
    return Board(seed, MappingProxyType(result))
