"""Reproducible, headless scripted playtests. Not a human-equivalent AI.

The policy reads public state only and executes legal engine actions; it uses
simple shortest paths and prioritizes rescue. The treasure policy additionally
collects nearby visible artifacts when spare capacity permits. Both use the
same deployment, hazards, deterministic coastal policy and tie resolution.
"""
from collections import Counter, deque
from dataclasses import dataclass
from game.balance import ALPHA8, Pace, BASELINE, CrewBalance, FLEET_BASELINE, FleetBalance
from game.board import generate_board
from game.deployment import Deployment
from game.equipment import EquipmentKind
from game.maneuver import ActionKind, Match, VESSEL_CAPACITY


@dataclass(frozen=True)
class PlaytestResult:
    seed: int
    players: int
    pace: str
    strategy: str
    hazards: bool
    rounds: int
    turns: int
    rescued: int
    lost: int
    unresolved: int
    secured_artifacts: int
    artifact_points: int
    total_points: int
    surge: bool
    final_round: int | None
    actions: dict[str, int]
    team_scores: tuple[dict, ...]
    crew_balance: str
    roles: dict[str, dict[str, int]]
    fleet_balance: str
    starting_vessels: int
    marine_activations: int
    marine_effects: dict[str, int]


def _distances(goals, passable):
    """Unweighted reverse path distances in a snapshot of traversable hexes."""
    distances = {h: 0 for h in sorted(goals)}
    queue = deque(distances)
    while queue:
        h = queue.popleft()
        for n in h.neighbors():
            if n in passable and n not in distances:
                distances[n] = distances[h] + 1
                queue.append(n)
    return distances


def choose_move(match, treasure=False):
    """Return one legal action descriptor, or None if no useful move is found."""
    own = [s for s in match.crew.values() if match.owns_crew(s.crew.id)]
    if not own:
        return None
    crew_ids = [s.crew.id for s in own]
    actions = {a: match.legal_actions(a) for a in crew_ids + list(match.vessels)}
    options = []

    def offer(priority, actor, destination, kind="move"):
        options.append((priority, actor, destination, kind))

    # Immediate safety comes first. Load nearby teammates before sailing.
    for s in own:
        cid = s.crew.id
        for a in actions[cid]:
            if a.kind is ActionKind.EVACUATE:
                offer(100 + match.artifact_value(cid) + match.crew_balance.rescue_values[s.crew.role], cid, a.destination)
            elif a.kind is ActionKind.BOARD:
                boat = match.vessel_at(a.destination)
                count = match.passenger_counts(boat.id)
                mine = count.get(match.active_team, 0)
                # Avoid giving another expedition sole control of the helm.
                if mine + 1 >= max(count.values(), default=0):
                    offer(84 if s.water is not None else 76, cid, a.destination)
        if s.water is not None and s.flotation == 1 and not match.equipment_error(EquipmentKind.RAFT, cid):
            offer(79, cid, None, "raft")
        if treasure and match.round != match.surge.final_round:
            for h in match.artifact_targets(cid):
                offer(69 + match.artifact_point_value(match.artifact_sites[h].artifact.kind, cid), cid, h, "artifact")
        if match.actor_specialty(cid) == "Medic":
            for h in match.specialty_targets(cid):
                patient = match.crew_at(h)
                if patient.flotation == 1:
                    offer(80, cid, h, "aid")
    land_occupied = {s.land for s in match.crew.values() if s.land is not None}
    water_occupied = {s.water for s in match.crew.values() if s.water is not None}
    boat_coords = {v.coord for v in match.vessels.values()}
    blocked = set(match.wreckage) | match.marine.positions
    water = {h for h in match.board.tiles if match.tide.is_water(h)
             and h not in blocked and not match.ocean.current.blocks(h)}
    open_water = water - water_occupied - boat_coords
    open_land = {t.coord for t in match.board.land if match.tide.is_land(t.coord)} - land_occupied
    stations = {t.coord for t in match.board.stations}
    berths = {h for s in stations for h in s.neighbors() if h in water}
    pickup_crew = [s for s in own if s.land is not None or s.water is not None]
    eligible_boats = {v.coord for v in match.vessels.values()
                      if len(match.passengers(v.id)) < VESSEL_CAPACITY
                      and match.passenger_counts(v.id).get(match.active_team, 0) + 1
                      >= max(match.passenger_counts(v.id).values(), default=0)}

    # Staffed vessels make progress towards an offshore station.
    for vid, v in match.vessels.items():
        passengers = match.passengers(vid)
        mine = [s for s in passengers if s.crew.team == match.active_team]
        if mine:
            if v.hull_strain and not match.repair_error(vid):
                offer(75 if v.hull_strain >= 2 else 63, vid, None, "repair")
            if not match.can_command(vid):
                continue
            field = _distances(berths & (open_water | {v.coord}), open_water | {v.coord})
            current = field.get(v.coord, 1000)
            for a in actions[vid]:
                if a.kind is ActionKind.SAIL and field.get(a.destination, 1000) < current:
                    offer(60 + 2 * len(mine) - .2 * current - .2 * a.cost, vid, a.destination)
        elif not passengers and pickup_crew:
            goals = {h for s in pickup_crew for h in match.location(s.crew.id).neighbors()
                     if h in open_water or h == v.coord}
            field = _distances(goals, open_water | {v.coord})
            current = field.get(v.coord, 1000)
            for a in actions[vid]:
                if a.kind is ActionKind.DISPATCH and field.get(a.destination, 1000) < current:
                    offer(78 if match.emergency_dispatch(vid, a.destination) else 32 - .1 * current, vid, a.destination)

    # Walk to boarding positions; swim toward a boat, shore, or nearby station.
    boarding_land = {h for b in eligible_boats for h in b.neighbors() if h in open_land or h in land_occupied}
    boarding_water = {h for b in eligible_boats for h in b.neighbors() if h in water}
    for s in pickup_crew:
        cid = s.crew.id
        origin = match.location(cid)
        if s.land is not None:
            field = _distances(boarding_land & (open_land | {origin}), open_land | {origin})
            current = field.get(origin, 1000)
            # If no boat is accessible, move towards a safe potential pickup shore.
            if current == 1000:
                shore = {h for h in open_land | {origin}
                         if any(n in open_water for n in h.neighbors())}
                field = _distances(shore, open_land | {origin})
                current = field.get(origin, 1000)
            swim_field = _distances(berths & open_water, open_water)
            for a in actions[cid]:
                if a.kind is ActionKind.WALK and field.get(a.destination, 1000) < current:
                    offer(45 - .1 * current - .2 * a.cost, cid, a.destination)
                elif a.kind is ActionKind.ENTER_WATER and swim_field.get(a.destination, 1000) <= 1:
                    offer(48, cid, a.destination)
        else:
            goals = (boarding_water | berths) & (open_water | {origin})
            field = _distances(goals, open_water | {origin})
            current = field.get(origin, 1000)
            for a in actions[cid]:
                if a.kind is ActionKind.SWIM and field.get(a.destination, 1000) < current:
                    offer(70 - .2 * current, cid, a.destination)
                elif a.kind is ActionKind.CLAMBER:
                    offer(52 if s.flotation == 1 else 34, cid, a.destination)
    if not options:
        return None
    _, actor, destination, kind = sorted(options, key=lambda o: (-o[0], o[1], str(o[2]), o[3]))[0]
    return kind, actor, destination


def simulate(seed, players, pace: Pace = ALPHA8, *, strategy="treasure", hazards=True,
             max_rounds=40, crew_balance: CrewBalance = BASELINE, fleet_balance: FleetBalance = FLEET_BASELINE):
    """Run a complete match with no GUI. Capped runs are reported, never fabricated."""
    if strategy not in ("rescue", "treasure", "mixed"):
        raise ValueError("Choose rescue, treasure or mixed.")
    if type(max_rounds) is not int or max_rounds < 1:
        raise ValueError("Maximum rounds must be positive.")
    deployment = Deployment(generate_board(seed), players, fleet_balance=fleet_balance)
    deployment.auto_fill()
    deployment.lock()
    m = Match(deployment, pace=pace, ocean_events=hazards, creatures=hazards, crew_balance=crew_balance)
    policies = {team: ("treasure" if (seed + i) % 2 == 0 else "rescue")
                if strategy == "mixed" else strategy for i, team in enumerate(m.teams)}
    turns = 0
    last_round = 0
    counts = Counter()
    marine_effects = Counter()
    while not m.finished and m.round <= max_rounds:
        turns += 1
        last_round = m.round
        m.advance_phase()
        while m.points and not m.finished:
            action = choose_move(m, treasure=policies[m.active_team] == "treasure")
            if action is None:
                break
            kind, actor, h = action
            if kind == "move":
                emergency = m.emergency_dispatch(actor, h)
                result = m.perform(actor, h)
                counts[result.kind.value] += 1
                if result.kind is ActionKind.DISPATCH and emergency:
                    counts["Emergency dispatch"] += 1
            elif kind == "artifact":
                m.recover_artifact(actor, h)
                counts["Recover artifact"] += 1
            elif kind == "aid":
                m.use_specialty(actor, h)
                counts["Medical aid"] += 1
            elif kind == "repair":
                m.repair(actor)
                counts["Repair"] += 1
            else:
                m.use_equipment(EquipmentKind.RAFT, actor)
                counts["Emergency raft"] += 1
        if m.finished:
            break
        m.advance_phase()
        if m.collapse_targets:
            # Deterministic pressure policy: weakest exposed hex; prefer no own crew.
            target = min(m.collapse_targets, key=lambda h: (
                bool(m.crew_at(h) and m.crew_at(h).crew.team == m.active_team),
                m.tide.integrity[h], h))
            m.collapse(target)
        else:
            m.advance_phase()
        if not m.finished:
            m.advance_phase()
            if m.last_marine:
                marine_effects[m.last_marine.effect] += 1
    scores = [m.score(team) for team in m.teams]
    roles = {}
    for state in m.crew.values():
        cid = state.crew.id
        role = state.crew.role
        row = roles.setdefault(role, dict(deployed=0, rescued=0, lost=0, secured_artifacts=0, artifact_points=0))
        row["deployed"] += 1
        row["rescued"] += int(state.rescued)
        row["lost"] += int(state.lost)
        items = m.artifact_secured(cid)
        row["secured_artifacts"] += len(items)
        row["artifact_points"] += sum(m.artifact_point_value(a.kind, cid) for a in items)
    return PlaytestResult(seed, players, m.pace.key, strategy, hazards, last_round, turns,
                          m.rescued_count(), m.lost_count(), sum(not s.resolved for s in m.crew.values()),
                          sum(s.secured_artifacts for s in scores), sum(s.artifact_points for s in scores),
                          sum(s.total for s in scores), m.last_surge is not None, m.surge.final_round,
                          dict(sorted(counts.items())), tuple(
                              {"team": s.team.name, "strategy": policies[s.team], "rescued": s.rescued, "lost": s.lost,
                               "artifact_points": s.artifact_points, "total": s.total}
                              for s in scores), m.crew_balance.key, roles, m.fleet_balance.key,
                          len(deployment.vessels), m.marine.activations, dict(sorted(marine_effects.items())))
