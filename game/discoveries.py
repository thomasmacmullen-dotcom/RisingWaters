"""Seeded, hidden discoveries revealed once when a land hex submerges."""
from dataclasses import dataclass
from enum import Enum
from random import Random
from game.board import Board, Hex
from game.equipment import EquipmentKind
from game.tactics import TacticKind, COPIES_PER_TACTIC

class DiscoveryKind(Enum):
    CACHE = "Supply cache"
    VESSEL = "Abandoned vessel"
    PROVISIONS = "Emergency provisions"
    WRECKAGE = "Floating wreckage"
    SALVAGE = "Equipment salvage"
    NOTHING = "Nothing"
    TACTIC = "Field notes"

MAX_STOCK = 2
RECOVERY_COST = 1
DISTRIBUTION = (
    (DiscoveryKind.CACHE, 18),
    (DiscoveryKind.VESSEL, 3),
    (DiscoveryKind.PROVISIONS, 10),
    (DiscoveryKind.WRECKAGE, 9),
    (DiscoveryKind.SALVAGE, 8),
    (DiscoveryKind.NOTHING, 13),
)

@dataclass(frozen=True)
class Discovery:
    kind: DiscoveryKind
    gear: EquipmentKind | None = None
    tactic: TacticKind | None = None

@dataclass(frozen=True)
class DiscoveryOutcome:
    coord: Hex
    discovery: Discovery
    round: int
    detail: str

class DiscoveryDeck:
    def __init__(self, board: Board, *, tactics: bool = False):
        rng = Random(f"rising-waters-discovery:{board.seed}")
        bag = [kind for kind, count in DISTRIBUTION for _ in range(count)]
        coords = sorted(tile.coord for tile in board.land)
        cards = (bag * ((len(coords) + len(bag) - 1) // len(bag)))[:len(coords)]
        rng.shuffle(cards)
        self._hidden = {
            coord: Discovery(kind, rng.choice(tuple(EquipmentKind))
                             if kind is DiscoveryKind.CACHE else None)
            for coord, kind in zip(coords, cards)
        }
        if tactics:
            # Replace only previously empty discoveries using an independent
            # deterministic shuffle; old caches, boats and hazards stay put.
            notes_rng=Random(f"rising-waters-field-notes:{board.seed}")
            empty=sorted(h for h,card in self._hidden.items() if card.kind is DiscoveryKind.NOTHING)
            notes=[kind for kind in TacticKind for _ in range(COPIES_PER_TACTIC)]
            notes_rng.shuffle(empty)
            notes_rng.shuffle(notes)
            for h,kind in zip(empty,notes):
                self._hidden[h]=Discovery(DiscoveryKind.TACTIC,tactic=kind)

    def peek(self, coord: Hex) -> Discovery | None:
        """Inspect without consuming; Match controls team access."""
        return self._hidden.get(coord)

    def reveal(self, coord: Hex) -> Discovery | None:
        return self._hidden.pop(coord, None)
