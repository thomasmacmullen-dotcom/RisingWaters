"""Engine-independent expedition setup for Rising Waters."""
from dataclasses import dataclass
from random import Random
from game.board import Board, Hex, Terrain
from game.balance import FLEET_BASELINE, FleetBalance

# Keep the original four slots stable for saved scenarios and regression fixtures.
# Additional Scouts use slots 5 and 6; every team has the same six-person roster.
CREW_ROLES = ("Scout", "Engineer", "Medic", "Researcher", "Scout", "Scout")
SCOUT_NUMBERS = {str(slot): number for number, slot in enumerate(
    (i for i, role in enumerate(CREW_ROLES, 1) if role == "Scout"), 1)}

CREW_PER_TEAM = len(CREW_ROLES)


@dataclass(frozen=True)
class Team:
    id: int
    name: str
    rgb: tuple[int, int, int]


TEAMS = (
    Team(1, "Coral", (238, 102, 91)),
    Team(2, "Azure", (92, 173, 255)),
    Team(3, "Gold", (255, 202, 65)),
    Team(4, "Violet", (193, 139, 240)),
)


@dataclass(frozen=True)
class Crew:
    id: str
    team: Team
    role: str

    @property
    def scout_number(self) -> int | None:
        return SCOUT_NUMBERS.get(self.id.rsplit("-", 1)[-1]) if self.role == "Scout" else None

    @property
    def display_role(self) -> str:
        return f"Scout {self.scout_number}" if self.scout_number is not None else self.role


@dataclass(frozen=True)
class Placement:
    crew: Crew
    coord: Hex


@dataclass(frozen=True)
class Vessel:
    id: str
    coord: Hex
    facing: Hex
    hull_strain: int = 0


class DeploymentError(ValueError):
    """A requested setup operation is not valid."""


def create_vessels(board: Board, player_count: int, fleet_balance: FleetBalance = FLEET_BASELINE) -> tuple[Vessel, ...]:
    """Choose neutral boats in spread-out coastal water, reproducibly from seed."""
    if type(player_count) is not int or not 2 <= player_count <= 4:
        raise ValueError("Choose 2, 3, or 4 teams.")
    candidates = sorted(h for h, tile in board.tiles.items()
                        if tile.terrain is Terrain.SEA
                        and any(neighbor.is_land for neighbor in board.neighbors(h)))
    count = player_count + 1
    if len(candidates) < fleet_balance.starting_boats(player_count):
        raise ValueError("Not enough coastal water for neutral rescue vessels.")
    rng = Random(f"{board.seed}:vessels:{player_count}")
    chosen = [rng.choice(candidates)]
    while len(chosen) < count:
        remaining = [h for h in candidates if h not in chosen]
        spacing = {h: min(h.distance(old) for old in chosen) for h in remaining}
        best = max(spacing.values())
        chosen.append(rng.choice([h for h in remaining if spacing[h] == best]))
    vessels = tuple(Vessel(f"V{i+1}", loc,
                        rng.choice(sorted(t.coord for t in board.neighbors(loc) if t.is_land)))
                 for i, loc in enumerate(chosen))
    # Add the reserve boat without moving or changing the facing of any original boat.
    if fleet_balance.starting_boats(player_count) > count:
        extra_rng = Random(f"{board.seed}:reserve-vessel:{player_count}")
        spacing = {h: min(h.distance(old) for old in chosen)
                   for h in candidates if h not in chosen}
        best = max(spacing.values())
        loc = extra_rng.choice(sorted(h for h, distance in spacing.items() if distance == best))
        facing = extra_rng.choice(sorted(t.coord for t in board.neighbors(loc) if t.is_land))
        vessels += (Vessel(f"V{count+1}", loc, facing),)
    return vessels


class Deployment:
    """Round-robin placement. No movement, boarding, hazards or turn rules yet."""

    def __init__(self, board: Board, player_count: int = 2, *, fleet_balance: FleetBalance = FLEET_BASELINE):
        if type(player_count) is not int or not 2 <= player_count <= 4:
            raise ValueError("Choose 2, 3, or 4 teams.")
        self.board = board
        self.teams = TEAMS[:player_count]
        self.crew = tuple(Crew(f"T{team.id}-{role_index+1}", team, role)
                          for role_index, role in enumerate(CREW_ROLES)
                          for team in self.teams)
        self.fleet_balance = fleet_balance
        self.vessels = create_vessels(board, player_count, fleet_balance)
        self._placements: list[Placement] = []
        self._occupied: dict[Hex, Placement] = {}
        self._locked = False

    @property
    def locked(self) -> bool:
        return self._locked

    @property
    def placements(self) -> tuple[Placement, ...]:
        return tuple(self._placements)

    @property
    def complete(self) -> bool:
        return len(self._placements) == len(self.crew)

    @property
    def active_crew(self) -> Crew | None:
        return None if self.complete or self.locked else self.crew[len(self._placements)]

    def placed_at(self, coord: Hex) -> Placement | None:
        return self._occupied.get(coord)

    def vessel_at(self, coord: Hex) -> Vessel | None:
        return next((v for v in self.vessels if v.coord == coord), None)

    def team_count(self, team: Team) -> int:
        return sum(p.crew.team == team for p in self._placements)

    def valid_target(self, coord: Hex) -> bool:
        tile = self.board.tiles.get(coord)
        return (self.active_crew is not None and tile is not None
                and tile.is_land and coord not in self._occupied)

    def deploy(self, coord: Hex) -> Placement:
        crew = self.active_crew
        if crew is None:
            raise DeploymentError("Deployment is locked." if self.locked else "All crew are deployed.")
        tile = self.board.tiles.get(coord)
        if tile is None or not tile.is_land:
            raise DeploymentError("Choose a land hex.")
        if coord in self._occupied:
            raise DeploymentError("That hex already has a crew member.")
        placement = Placement(crew, coord)
        self._placements.append(placement)
        self._occupied[coord] = placement
        return placement

    def undo(self) -> Placement:
        if self.locked:
            raise DeploymentError("Deployment is locked.")
        if not self._placements:
            raise DeploymentError("No placement to undo.")
        placement = self._placements.pop()
        del self._occupied[placement.coord]
        return placement

    def auto_fill(self) -> tuple[Placement, ...]:
        if self.locked:
            raise DeploymentError("Deployment is locked.")
        # Preserve manual choices. Seeded per slot, with spread between teammates
        # encouraged so the demo starts with teams dispersed around the island.
        result = []
        while self.active_crew is not None:
            crew = self.active_crew
            rng = Random(f"{self.board.seed}:crew:{len(self.teams)}:{crew.id}")
            candidates = sorted(t.coord for t in self.board.land if self.valid_target(t.coord))
            own = [p.coord for p in self._placements if p.crew.team == crew.team]
            if own:
                scores = {h: min(h.distance(p) for p in own) for h in candidates}
                cutoff = max(scores.values()) - 1
                candidates = [h for h in candidates if scores[h] >= cutoff]
            result.append(self.deploy(rng.choice(candidates)))
        return tuple(result)

    def lock(self) -> None:
        if not self.complete:
            raise DeploymentError("Deploy all crew before locking.")
        self._locked = True
