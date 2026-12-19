"""Deterministic progressive flooding, independent of rendering and crew state."""
from dataclasses import dataclass
from types import MappingProxyType
from game.board import Board, Hex, Terrain
from game.balance import ALPHA8

TIDE_INTERVAL = ALPHA8.tide_interval  # Historical default for engine callers.


@dataclass(frozen=True)
class FloodReport:
    completed_round: int
    level: int
    increased: bool
    eroded: tuple[Hex, ...]
    submerged: tuple[Hex, ...]


@dataclass(frozen=True)
class CoastalStress:
    coord: Hex
    before: int
    after: int

    @property
    def submerged(self) -> bool:
        return self.after == 0


class Tide:
    """Erosion affects only exposed land; exposure is snapshotted each round."""

    def __init__(self, board: Board, *, enabled: bool = True, interval: int = TIDE_INTERVAL):
        if type(interval) is not int or interval < 1:
            raise ValueError("Tide interval must be a positive integer.")
        self.interval = interval
        self.board = board
        self.enabled = enabled
        self._rounds = 0
        self._level = 0
        self._integrity = {t.coord: t.stability for t in board.land}
        self._flooded: set[Hex] = set()

    @property
    def completed_rounds(self) -> int:
        return self._rounds

    @property
    def rounds_until_rise(self) -> int:
        return self.interval - self._rounds % self.interval

    @property
    def level(self) -> int:
        return self._level

    @property
    def integrity(self):
        return MappingProxyType(self._integrity)

    @property
    def flooded(self) -> frozenset[Hex]:
        return frozenset(self._flooded)

    def is_land(self, coord: Hex) -> bool:
        tile = self.board.tiles.get(coord)
        return tile is not None and tile.is_land and coord not in self._flooded

    def is_water(self, coord: Hex) -> bool:
        tile = self.board.tiles.get(coord)
        return tile is not None and (tile.terrain is Terrain.SEA or coord in self._flooded)

    def exposed(self, coord: Hex) -> bool:
        return self.is_land(coord) and any(self.is_water(n) for n in coord.neighbors())

    def coastal_targets(self) -> tuple[Hex, ...]:
        """Exposed land in the current or immediately next elevation band.

        At tide zero, only the low coast can be stressed. Interior tiles are
        protected until water actually reaches a neighboring hex.
        """
        if not self.enabled:
            return ()
        return tuple(h for h in sorted(self._integrity)
                     if self.exposed(h) and self.board.tiles[h].elevation <= self.level+1)

    def stress_coast(self, coord: Hex) -> CoastalStress:
        """Apply one point of structural stress, without advancing the tide."""
        if coord not in self.coastal_targets():
            raise ValueError("Choose exposed land at or below the next tide level.")
        before=self._integrity[coord]
        self._integrity[coord]=before-1
        if before==1:
            self._flooded.add(coord)
        return CoastalStress(coord,before,before-1)

    def reinforce(self, coord: Hex) -> CoastalStress:
        """Restore one point of damaged, still-dry land, up to original stability."""
        if not self.enabled or not self.is_land(coord):
            raise ValueError("Only dry land can be reinforced.")
        before=self._integrity[coord]
        if before>=self.board.tiles[coord].stability:
            raise ValueError("Land is already at full integrity.")
        self._integrity[coord]=before+1
        return CoastalStress(coord,before,before+1)

    def next_pressure(self, coord: Hex) -> int:
        """Erosion forecast for next tide phase, assuming no state changes."""
        if not self.enabled or not self.exposed(coord):
            return 0
        next_level = (self._rounds + 1) // self.interval
        elevation = self.board.tiles[coord].elevation
        return max(0, next_level - elevation + 1) if next_level >= elevation else 0

    def advance(self) -> FloodReport:
        self._rounds += 1
        previous = self._level
        if not self.enabled:
            return FloodReport(self._rounds, 0, False, (), ())
        self._level = self._rounds // self.interval
        # Calculate all pressure before changing the coastline. Newly exposed
        # cells cannot cascade within the same tide phase.
        affected = []
        for coord in sorted(self._integrity):
            if not self.exposed(coord):
                continue
            elevation = self.board.tiles[coord].elevation
            if elevation <= self._level:
                affected.append((coord, self._level - elevation + 1))
        submerged = []
        for coord, pressure in affected:
            self._integrity[coord] = max(0, self._integrity[coord] - pressure)
            if self._integrity[coord] == 0:
                submerged.append(coord)
        self._flooded.update(submerged)
        return FloodReport(self._rounds, self._level, self._level > previous,
                           tuple(c for c, _ in affected), tuple(submerged))


    def surge(self) -> FloodReport:
        """A terminal flood, rather than another ordinary erosion step."""
        if not self.enabled:
            raise ValueError("Flooding is disabled.")
        self._rounds += 1
        previous = self._level
        self._level = max(self._level, max(t.elevation for t in self.board.land))
        submerged = tuple(sorted(set(self._integrity) - self._flooded))
        for coord in submerged:
            self._integrity[coord] = 0
        self._flooded.update(submerged)
        return FloodReport(self._rounds, self._level, self._level > previous,
                           submerged, submerged)
