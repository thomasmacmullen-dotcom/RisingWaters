"""Public, deterministic expedition scoring from rescues and permanent treasure deposits.

No score is stored or incremented by UI events. A rescue is worth points only
when the member reaches an offshore station. Every team pursues the same
objective menu, so seed, team color and player order never change potential score.
"""
from dataclasses import dataclass
from typing import Iterable, TYPE_CHECKING
from game.deployment import Team, CREW_PER_TEAM, CREW_ROLES
from game.balance import BASELINE, CrewBalance

if TYPE_CHECKING:
    from game.maneuver import CrewState

RESCUE_VALUES = BASELINE.rescue_values


@dataclass(frozen=True)
class Objective:
    name: str
    short: str
    description: str
    target: int
    reward: int


OBJECTIVES = (
    Objective("Field Survey", "Survey", "Rescue Scout and Researcher", 2, 3),
    Objective("Response Team", "Response", "Rescue Engineer and Medic", 2, 3),
    Objective("Rescue Network", "Network", "Use two different rescue stations", 2, 2),
    Objective("Full Evacuation", "Full crew", f"Rescue all {CREW_PER_TEAM} crew", CREW_PER_TEAM, 4),
)
def max_rescue_score(balance: CrewBalance = BASELINE):
    return sum(balance.rescue_values[role] for role in CREW_ROLES) + sum(o.reward for o in OBJECTIVES)


MAX_SCORE = max_rescue_score()


@dataclass(frozen=True)
class ObjectiveProgress:
    objective: Objective
    progress: int

    @property
    def complete(self) -> bool:
        return self.progress >= self.objective.target

    @property
    def awarded(self) -> int:
        return self.objective.reward if self.complete else 0


@dataclass(frozen=True)
class TeamScore:
    team: Team
    rescued: int
    lost: int
    base: int
    objectives: tuple[ObjectiveProgress, ...]
    artifact_points: int = 0
    secured_artifacts: int = 0
    carried_artifacts: int = 0

    @property
    def bonus(self) -> int:
        return sum(o.awarded for o in self.objectives)

    @property
    def total(self) -> int:
        return self.base + self.bonus + self.artifact_points

    @property
    def rank_key(self) -> tuple[int, int]:
        return self.total, self.rescued


@dataclass(frozen=True)
class Standing:
    rank: int
    score: TeamScore


@dataclass(frozen=True)
class MatchResults:
    standings: tuple[Standing, ...]
    winners: tuple[Team, ...]


def score_team(team: Team, states: Iterable["CrewState"], cargo=None, researcher_bonus=False, deposited=None, *, crew_balance: CrewBalance = BASELINE) -> TeamScore:
    own = tuple(s for s in states if s.crew.team == team)
    safe = tuple(s for s in own if s.rescued)
    roles = {s.crew.role for s in safe}
    stations = {s.evacuated_at for s in safe}
    counts = (
        len(roles & {"Scout", "Researcher"}),
        len(roles & {"Engineer", "Medic"}),
        len(stations),
        len(safe),
    )
    objectives = tuple(ObjectiveProgress(o, min(count, o.target))
                       for o, count in zip(OBJECTIVES, counts))
    cargo=cargo if cargo is not None else {}
    deposited=deposited if deposited is not None else {}
    secured_by_crew=[(s, deposited.get(s.crew.id,())+
                      (cargo.get(s.crew.id,()) if s.rescued else ())) for s in own]
    secured=sum(len(items) for s,items in secured_by_crew)
    artifact_points=sum(crew_balance.artifact_points(a.kind, researcher=researcher_bonus and s.crew.role=="Researcher")
                        for s,items in secured_by_crew for a in items)
    carried=sum(len(cargo.get(s.crew.id,())) for s in own if not s.resolved)
    return TeamScore(team, len(safe), sum(s.lost for s in own),
                     sum(crew_balance.rescue_values[s.crew.role] for s in safe), objectives,
                     artifact_points,secured,carried)


def rank_scores(scores: Iterable[TeamScore]) -> tuple[Standing, ...]:
    """Competition ranking: equal score and rescue count share the same rank."""
    ordered = sorted(scores, key=lambda s: (-s.total, -s.rescued, s.team.id))
    rows = []
    previous = None
    rank = 0
    for index, score in enumerate(ordered, start=1):
        if score.rank_key != previous:
            rank = index
            previous = score.rank_key
        rows.append(Standing(rank, score))
    return tuple(rows)


def final_results(standings: tuple[Standing, ...]) -> MatchResults:
    # Zero-point all-lost games fail; permanently banked treasure can win even without survivors.
    winners = tuple(row.score.team for row in standings
                    if row.rank == 1 and row.score.total > 0)
    return MatchResults(standings, winners)
