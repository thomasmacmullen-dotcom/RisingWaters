"""Original action-point movement and rescue rules, independent of Ursina.

The deployment is a completed starting snapshot. Match owns the mutable
positions and action-point state, leaving the board and deployment untouched.
"""
from dataclasses import dataclass, replace
from enum import Enum
from types import MappingProxyType
from game.board import Hex, Terrain
from game.deployment import Crew, Deployment, Team, Vessel
from game.tide import Tide, FloodReport, CoastalStress
from game.phases import TurnPhase
from game.ocean import Ocean, OceanOutcome, EventKind, drift
from game.equipment import EquipmentKind, STARTING_STOCK, EQUIPMENT_COST, MAX_FLOTATION
from game.discoveries import (DiscoveryDeck, DiscoveryKind, DiscoveryOutcome, MAX_STOCK, RECOVERY_COST)
from game.marine import Marine, MarineOutcome, CreatureKind, MAX_HULL_STRAIN, REPAIR_COST
from game.tactics import (TacticKind, PREPARATION_TACTICS, DEFENSIVE_TACTICS, HAND_LIMIT, DefenseOutcome)
from game.specializations import TARGET_ABILITIES, ABILITY_COST
from game.artifacts import ArtifactLedger, ARTIFACT_COST, DEPOSIT_COST, DEFAULT_CAPACITY, RESEARCHER_CAPACITY
from game.catastrophe import GreatSurge, SurgeOutcome
from game.balance import ALPHA8, Pace, BASELINE, CrewBalance
from game.scoring import TeamScore, Standing, MatchResults, score_team, rank_scores, final_results

TURN_POINTS = ALPHA8.action_points  # Historical engine default.
VESSEL_CAPACITY = 4
FLOTATION_ROUNDS = 2


class ManeuverError(ValueError):
    """An illegal action was requested."""


class ActionKind(Enum):
    WALK = "Walk"
    BOARD = "Board"
    DISEMBARK = "Disembark"
    TRANSFER = "Transfer"
    ABANDON = "Abandon vessel"
    ENTER_WATER = "Enter water"
    SAIL = "Sail"
    DISPATCH = "Dispatch"
    EVACUATE = "Evacuate"
    SWIM = "Swim"
    CLAMBER = "Clamber ashore"


@dataclass(frozen=True)
class CrewState:
    crew: Crew
    land: Hex | None = None
    vessel_id: str | None = None
    evacuated_at: Hex | None = None
    water: Hex | None = None
    flotation: int | None = None
    lost_at: Hex | None = None

    def __post_init__(self):
        if sum(value is not None for value in
               (self.land, self.vessel_id, self.evacuated_at, self.water, self.lost_at)) != 1:
            raise ValueError("Crew must have exactly one location.")
        if self.water is not None:
            if type(self.flotation) is not int or not 1 <= self.flotation <= MAX_FLOTATION:
                raise ValueError("Stranded crew require positive flotation reserve.")
        elif self.flotation is not None:
            raise ValueError("Only crew in water have a flotation reserve.")

    @property
    def rescued(self) -> bool:
        return self.evacuated_at is not None

    @property
    def lost(self) -> bool:
        return self.lost_at is not None

    @property
    def resolved(self) -> bool:
        return self.rescued or self.lost


@dataclass(frozen=True)
class TideOutcome:
    flood: FloodReport
    stranded: tuple[str, ...]
    lost: tuple[str, ...]


@dataclass(frozen=True)
class CoastalOutcome:
    team: Team
    stress: CoastalStress
    stranded: tuple[str, ...]


@dataclass(frozen=True)
class Maneuver:
    actor_id: str
    destination: Hex
    kind: ActionKind
    cost: int
    discount: bool = False


class Match:
    """Round-robin, shared-fleet evacuation sandbox."""

    def __init__(self, deployment: Deployment, *, rising_tide: bool = True, ocean_events: bool = True,
                 structured_turns: bool = True, discoveries: bool = True, creatures: bool = True,
                 shared_vessels: bool = True, tactics: bool = True, specializations: bool = True, artifacts: bool = True, catastrophe: bool = True, pace: Pace = ALPHA8, crew_balance: CrewBalance = BASELINE):
        if not deployment.locked or not deployment.complete:
            raise ManeuverError("Complete and lock deployment before starting.")
        self.board = deployment.board
        self.teams = deployment.teams
        self._crew = {p.crew.id: CrewState(p.crew, land=p.coord)
                      for p in deployment.placements}
        self._vessels = {v.id: v for v in deployment.vessels}
        self._team_index = 0
        self._round = 1
        # Classic turns intentionally preserve their historical timing.
        self.pace = pace if structured_turns else ALPHA8
        self.crew_balance = crew_balance if structured_turns else BASELINE
        self.fleet_balance = deployment.fleet_balance
        self._points = self.pace.action_points
        self._turn_budget = self.pace.action_points
        self.structured_turns = structured_turns
        self.shared_vessels = bool(shared_vessels and structured_turns)
        self.specializations_enabled=bool(specializations and structured_turns)
        self.artifacts_enabled=bool(artifacts and structured_turns)
        self._artifacts=ArtifactLedger(self.board,self.artifacts_enabled)
        self.last_expired_artifacts=()
        self._surveyed={team:{} for team in self.teams}
        self._free_repair_used=False
        self._phase = TurnPhase.PREPARATION if structured_turns else TurnPhase.MANEUVER
        self.last_collapse: CoastalOutcome | None = None
        self._coastal_grace: set[str] = set()
        self.tide = Tide(self.board, enabled=rising_tide, interval=self.pace.tide_interval)
        self.surge = GreatSurge(self.board.seed,len(self.board.land),
                               catastrophe and structured_turns and rising_tide)
        self.last_tide: TideOutcome | None = None
        self.ocean=Ocean(self.board,enabled=ocean_events)
        self.last_ocean: OceanOutcome | None = None
        self._inventory = {team: dict(STARTING_STOCK) for team in self.teams}
        self._jackets: set[str] = set()
        self._fins: set[str] = set()
        self._anchors: set[str] = set()
        self._storm_kits: set[str] = set()
        self.discoveries_enabled = bool(discoveries and structured_turns and rising_tide)
        self.tactics_enabled = bool(tactics and self.discoveries_enabled)
        self._deck = DiscoveryDeck(self.board,tactics=self.tactics_enabled) if self.discoveries_enabled else None
        self._tactics = {team:{kind:0 for kind in TacticKind} for team in self.teams}
        self._armed = {team:set(DEFENSIVE_TACTICS) for team in self.teams}
        self._tactic_played = False
        self._route_target: str | None = None
        self.last_defense: DefenseOutcome | None = None
        self._discoveries = {}
        self._pickups = {}
        self._wreckage = {}
        self.last_discoveries: tuple[DiscoveryOutcome, ...] = ()
        self.marine = Marine(self.board, (v.coord for v in self._vessels.values()),
                             enabled=bool(creatures and structured_turns and rising_tide))
        self.last_marine: MarineOutcome | None = None
        self._latest_flood: Hex | None = None
        # Deployment itself is secret. Once the match starts, all placed crew
        # simultaneously explore their starting locations.
        self._discover_artifacts()

    @property
    def crew(self):
        return MappingProxyType(self._crew)

    @property
    def vessels(self):
        return MappingProxyType(self._vessels)

    @property
    def active_team(self) -> Team | None:
        return None if self.finished else self.teams[self._team_index]

    @property
    def round(self) -> int:
        return self._round

    @property
    def points(self) -> int:
        return self._points

    @property
    def turn_budget(self) -> int:
        return self._turn_budget

    @property
    def tactic_played(self) -> bool:
        return self._tactic_played

    @property
    def route_target(self) -> str | None:
        return self._route_target

    def tactics_hand(self, team: Team | None = None):
        return MappingProxyType(self._tactics.get(team if team is not None else self.active_team,{}))

    def defense_armed(self, kind, team=None):
        team = team if team is not None else self.active_team
        return kind in self._armed.get(team, set())

    def toggle_defense(self, kind):
        if not self.tactics_enabled or self.phase is not TurnPhase.PREPARATION:
            raise ManeuverError("Arm or hold defenses during your Preparation.")
        if kind not in DEFENSIVE_TACTICS or not self.tactics_hand().get(kind,0):
            raise ManeuverError("No defensive note of that type in your hand.")
        armed=self._armed[self.active_team]
        if kind in armed:
            armed.remove(kind)
        else:
            armed.add(kind)
        return f"{kind.value}: {'armed' if kind in armed else 'held'}."

    def _consume_defense(self, kind, teams, target):
        if self.tactics_enabled:
            for team in teams:
                if self._tactics[team][kind]>0 and self.defense_armed(kind,team):
                    self._tactics[team][kind]-=1
                    self.last_defense=DefenseOutcome(team,kind,target)
                    return True
        return False

    def _raw_tactic_targets(self, kind):
        own=tuple(state for state in self._crew.values() if self.owns_crew(state.crew.id))
        if kind is TacticKind.ROUTE:
            return tuple(sorted(s.land if s.land is not None else s.water
                                for s in own if s.land is not None or s.water is not None))
        if kind is TacticKind.CLEARANCE:
            coords=[self.location(s.crew.id) for s in own]
            return tuple(h for h in sorted(self._wreckage) if any(h.distance(c)<=2 for c in coords))
        return ()

    def tactic_error(self, kind, target=None, *, choosing=False):
        if not self.tactics_enabled:
            return "Tactical field notes are disabled."
        if self.phase is not TurnPhase.PREPARATION:
            return "Play field notes during Preparation."
        if kind not in PREPARATION_TACTICS:
            return "Defensive notes trigger automatically if armed."
        if self._tactic_played:
            return "One Preparation note per turn."
        if not self.tactics_hand().get(kind,0):
            return "No copy of that field note."
        if kind is TacticKind.RALLY:
            return None if target is None else "Rally Orders does not need a target."
        targets=self._raw_tactic_targets(kind)
        if not targets:
            return "No eligible target."
        if choosing:
            return None
        if target not in targets:
            return "Choose a highlighted eligible target."
        return None

    def tactic_targets(self, kind):
        return self._raw_tactic_targets(kind) if not self.tactic_error(kind,choosing=True) else ()

    def play_tactic(self, kind, target=None):
        error=self.tactic_error(kind,target)
        if error:
            raise ManeuverError(error)
        if kind is TacticKind.RALLY:
            self._points+=1
            self._turn_budget+=1
            detail=f"{self.turn_budget} AP for this Maneuver"
        elif kind is TacticKind.ROUTE:
            state=self.crew_at(target)
            self._route_target=state.crew.id
            detail=f"{state.crew.role}: next costly move -1 AP"
        else:
            del self._wreckage[target]
            detail="Wreckage cleared"
        self._tactics[self.active_team][kind]-=1
        self._tactic_played=True
        return f"{kind.value}: {detail}."

    @property
    def finished(self) -> bool:
        return all(c.resolved for c in self._crew.values())

    @property
    def phase(self) -> TurnPhase:
        return TurnPhase.COMPLETE if self.finished else self._phase

    @property
    def surge_stage(self):
        return self.surge.stage(self.tide.flooded,self.round)

    @property
    def flooded_percent(self):
        return self.surge.percent(self.tide.flooded)

    @property
    def last_surge(self):
        return self.surge.outcome

    @property
    def collapse_targets(self) -> tuple[Hex, ...]:
        """Only the active collapse phase authorizes a player erosion choice."""
        if not self.structured_turns or self.phase is not TurnPhase.COASTAL_COLLAPSE:
            return ()
        return self.tide.coastal_targets()

    def advance_phase(self) -> TurnPhase:
        """Advance exactly one phase. A valid coastal choice cannot be skipped."""
        if self.finished:
            raise ManeuverError("The match is finished.")
        if not self.structured_turns:
            self.end_turn()
            return self.phase
        if self.phase is TurnPhase.PREPARATION:
            self._phase=TurnPhase.MANEUVER
        elif self.phase is TurnPhase.MANEUVER:
            self._points=0
            self._phase=TurnPhase.COASTAL_COLLAPSE
        elif self.phase is TurnPhase.COASTAL_COLLAPSE:
            if self.collapse_targets:
                raise ManeuverError("Select and confirm an eligible coastal hex.")
            self._phase=TurnPhase.OCEAN_ACTIVITY
        elif self.phase is TurnPhase.OCEAN_ACTIVITY:
            self.end_turn()
        return self.phase

    def collapse(self, coord: Hex) -> CoastalOutcome:
        """One integrity loss to eligible land; immediately strand its occupant."""
        if self.phase is not TurnPhase.COASTAL_COLLAPSE or not self.structured_turns:
            raise ManeuverError("Coastal stress is only possible in the collapse phase.")
        if coord not in self.collapse_targets:
            raise ManeuverError("Choose a highlighted exposed coastal hex.")
        stress=self.tide.stress_coast(coord)
        stranded=[]
        if stress.submerged:
            self._latest_flood=coord
            self._artifacts.flood((coord,),self.round)
            state=self.crew_at(coord)
            if state is not None:
                cid=state.crew.id
                self._strand(cid,state)
                # Mid-round flooding grants the same full two-phase reserve as
                # normal flooding. The imminent round's tide does not drain it.
                self._coastal_grace.add(cid)
                stranded.append(cid)
        self.last_discoveries=self._reveal_discoveries((coord,)) if stress.submerged else ()
        self.last_collapse=CoastalOutcome(self.active_team,stress,tuple(stranded))
        self.surge.observe(self.tide.flooded,self.round)
        self._phase=TurnPhase.OCEAN_ACTIVITY
        return self.last_collapse

    def _strand(self, cid: str, state: CrewState) -> None:
        self._enter_water(cid, state, state.land)

    def _enter_water(self, cid: str, state: CrewState, coord: Hex) -> None:
        reserve=min(MAX_FLOTATION,FLOTATION_ROUNDS+int(cid in self._jackets)
                    +int(self.specializations_enabled and state.crew.role=="Medic"))
        self._jackets.discard(cid)
        self._fins.discard(cid)
        self._crew[cid]=CrewState(state.crew,water=coord,flotation=reserve)

    @property
    def discovery_history(self):
        return MappingProxyType(self._discoveries)

    @property
    def pickups(self):
        return MappingProxyType(self._pickups)

    @property
    def wreckage(self):
        """Water entry blocked through the indicated round's ocean resolution."""
        return MappingProxyType(self._wreckage)

    def _reveal_discoveries(self, coords):
        outcomes = []
        if self._deck is None:
            return ()
        for coord in sorted(coords):
            card = self._deck.reveal(coord)
            if card is None:
                continue
            kind = card.kind
            detail = kind.value
            if kind in (DiscoveryKind.CACHE, DiscoveryKind.SALVAGE, DiscoveryKind.TACTIC):
                self._pickups[coord] = card
                if card.gear is not None:
                    detail = f"Cache: {card.gear.value}"
                elif card.tactic is not None:
                    detail = f"Field notes: {card.tactic.value}"
            elif kind is DiscoveryKind.PROVISIONS:
                state = self.crew_at(coord)
                if state is not None and state.water == coord and state.flotation < MAX_FLOTATION:
                    self._crew[state.crew.id] = replace(state, flotation=state.flotation + 1)
                    detail = "Provisions: +1 flotation"
                else:
                    self._pickups[coord] = card
            elif kind is DiscoveryKind.VESSEL:
                landing = next((h for h in (coord, *sorted(coord.neighbors()))
                                if self.tide.is_water(h) and self.vessel_at(h) is None
                                and self.crew_at(h) is None and h not in self._wreckage
                                and not self._water_entry_blocked(h)), None)
                if landing is not None:
                    vid = f"V{len(self._vessels)+1}"
                    facing = next(iter(landing.neighbors()))
                    self._vessels[vid] = Vessel(vid, landing, facing)
                    detail = f"Abandoned vessel: {vid}"
                else:
                    detail = "Abandoned vessel: no clear water"
            elif kind is DiscoveryKind.WRECKAGE:
                self._wreckage[coord] = self.round + 1
                detail = f"Wreckage through R{self.round+1}"
            elif kind is DiscoveryKind.NOTHING:
                detail = "Nothing recovered"
            outcome = DiscoveryOutcome(coord, card, self.round, detail)
            self._discoveries[coord] = outcome
            outcomes.append(outcome)
        return tuple(outcomes)

    def _water_entry_blocked(self, coord):
        return coord in self._wreckage or coord in self.marine.positions or self.ocean.current.blocks(coord)

    @property
    def creatures(self):
        return self.marine.creatures

    def creature_at(self, coord):
        return next((c for c in self.creatures.values() if c.coord == coord), None)

    @property
    def marine_due(self):
        """A creature acts only on this turn's scheduled ocean phase."""
        return (not self.finished and self.marine.enabled and
                self._team_index in self.fleet_balance.marine_slots(len(self.teams), self.round))

    @property
    def next_creature(self):
        return self.marine.next_creature if self.marine_due else None

    @property
    def marine_upcoming(self):
        """The next animal in rotation, including during quiet turns."""
        return None if self.finished else self.marine.next_creature

    def _marine_blocked(self):
        return set(self._wreckage) | {h for h in self.ocean.current.zone if self.ocean.current.blocks(h)}

    def marine_range(self):
        occupied = [v.coord for v in self._vessels.values()]
        occupied.extend(s.water for s in self._crew.values() if s.water is not None)
        return tuple(sorted(self.marine.paths(self.tide.is_water,occupied,self._marine_blocked()))) if self.next_creature else ()

    def actor_specialty(self, actor_id):
        """Only the active team's unresolved crew can activate specialties."""
        if self.specializations_enabled and self.owns_crew(actor_id):
            return self._crew[actor_id].crew.role
        return None

    def surveyed_discovery(self, coord):
        """Private to the currently active team; flooded results are public separately."""
        if not self.specializations_enabled or not self.tide.is_land(coord):
            return None
        return self._surveyed.get(self.active_team,{}).get(coord)

    def specialty_name(self, actor_id):
        return TARGET_ABILITIES.get(self.actor_specialty(actor_id))

    def _raw_specialty_targets(self, actor_id):
        role=self.actor_specialty(actor_id)
        origin=self.location(actor_id)
        if role not in TARGET_ABILITIES or origin is None:
            return ()
        state=self._crew[actor_id]
        neighbors=tuple(sorted(origin.neighbors()))
        if role=="Scout":
            return tuple(h for h in neighbors if state.land is not None and self._deck is not None
                         and self.tide.is_land(h) and self._deck.peek(h) is not None
                         and h not in self._surveyed[self.active_team])
        if role=="Engineer":
            return tuple(h for h in neighbors if state.land is not None and self.tide.enabled
                         and self.tide.is_land(h)
                         and self.tide.integrity[h]<self.board.tiles[h].stability)
        return tuple(h for h in neighbors if (patient:=self.crew_at(h)) is not None
                     and patient.water==h and patient.crew.team==self.active_team
                     and patient.flotation<MAX_FLOTATION)

    def specialty_error(self, actor_id, coord=None, *, choosing=False):
        if not self.specializations_enabled:
            return "Crew specialties are disabled."
        if self.phase is not TurnPhase.MANEUVER:
            return "Crew specialties are available during Maneuver."
        if not self.owns_crew(actor_id):
            return "Select your own crew. Tab cycles passengers."
        role=self.actor_specialty(actor_id)
        if role=="Researcher":
            return "Researcher: use G to recover supplies within 2 hexes."
        if role not in TARGET_ABILITIES:
            return "Crew member has no targeted specialty."
        if self.points<ABILITY_COST:
            return "Specialty action costs 1 AP."
        targets=self._raw_specialty_targets(actor_id)
        if not targets:
            return {"Scout":"Scout needs adjacent unsurveyed dry land and discoveries.",
                    "Engineer":"Engineer needs adjacent damaged dry land.",
                    "Medic":"Medic needs an adjacent friendly swimmer below full reserve."}[role]
        if not choosing and coord not in targets:
            return "Choose a highlighted specialty target."
        return None

    def specialty_targets(self, actor_id):
        return () if self.specialty_error(actor_id,choosing=True) else self._raw_specialty_targets(actor_id)

    def use_specialty(self, actor_id, coord):
        error=self.specialty_error(actor_id,coord)
        if error:
            raise ManeuverError(error)
        role=self.actor_specialty(actor_id)
        if role=="Scout":
            card=self._deck.peek(coord)
            self._surveyed[self.active_team][coord]=card
            detail="Survey complete; private result in inspector."
        elif role=="Engineer":
            outcome=self.tide.reinforce(coord)
            detail=f"Land reinforced: {outcome.before} to {outcome.after} integrity."
        else:
            patient=self.crew_at(coord)
            reserve=min(MAX_FLOTATION, patient.flotation+self.crew_balance.medical_aid)
            self._crew[patient.crew.id]=replace(patient,flotation=reserve)
            detail=f"{patient.crew.role}: flotation increased to {reserve}."
        self._points-=ABILITY_COST
        return detail+" (1 AP)"

    def repair_cost(self, vessel_id):
        """Engineer aboard can cover one repair for the active team each turn."""
        if vessel_id in self._vessels and self.specializations_enabled and not self._free_repair_used and any(
            p.crew.role=="Engineer" and p.crew.team==self.active_team
            for p in self.passengers(vessel_id)):
            return 0
        return REPAIR_COST

    def recovery_range(self, actor_id):
        return 2 if self.actor_specialty(actor_id)=="Researcher" else 1

    def repair_error(self, actor_id):
        if self.phase is not TurnPhase.MANEUVER:
            return "Repair is only available during Maneuver."
        if not self.can_service(actor_id) or not self.passengers(actor_id):
            return "Select a vessel carrying your crew."
        if not self._vessels[actor_id].hull_strain:
            return "Hull is already sound."
        if self.points < self.repair_cost(actor_id):
            return "Repair costs 1 AP."
        return None

    def repair(self, actor_id):
        error = self.repair_error(actor_id)
        if error:
            raise ManeuverError(error)
        vessel=self._vessels[actor_id]
        cost=self.repair_cost(actor_id)
        self._vessels[actor_id]=replace(vessel,hull_strain=vessel.hull_strain-1)
        self._points -= cost
        if cost==0:
            self._free_repair_used=True
        return f"{actor_id} repaired: hull strain {vessel.hull_strain-1}/2 ({cost} AP)."

    def _push_from_creature(self, actor_id, origin, threat):
        if actor_id in self._anchors:
            return False, "anchored"
        dest=next((h for h in sorted(origin.neighbors())
                   if h.distance(threat)>origin.distance(threat)
                   and self.tide.is_water(h) and not self._water_entry_blocked(h)
                   and self.crew_at(h) is None and self.vessel_at(h) is None),None)
        if dest is None:
            return False, "no clear water"
        if actor_id in self._vessels:
            vessel=self._vessels[actor_id]
            facing=Hex(2*dest.q-origin.q,2*dest.r-origin.r)
            self._vessels[actor_id]=replace(vessel,coord=dest,facing=facing)
        else:
            self._crew[actor_id]=replace(self._crew[actor_id],water=dest)
        return True, "pushed 1 hex"

    def _resolve_marine(self):
        swimmers={cid:s.water for cid,s in self._crew.items() if s.water is not None}
        vessels={v.id:v.coord for v in self._vessels.values()}
        staffed={vid for vid in vessels if self.passengers(vid)}
        plan=self.marine.plan(self.tide.is_water,swimmers,vessels,staffed,
                              blocked=self._marine_blocked(),flood_site=self._latest_flood)
        if plan is None:
            return None
        self.marine.commit(plan)
        kind=plan.creature.kind
        target=plan.target
        effect=plan.mode
        detail=f"{kind.value}: {plan.mode}, {len(plan.path)} hex"
        loc=self.location(target)
        if target is not None and loc is not None and loc.distance(plan.destination)==1:
            if kind is CreatureKind.STALKER and target in swimmers:
                state=self._crew[target]
                if self._consume_defense(TacticKind.BEACON,(state.crew.team,),target):
                    effect="protected"
                    detail=f"{target}: Rescue Beacon"
                else:
                    remaining=state.flotation-1
                    if remaining:
                        self._crew[target]=replace(state,flotation=remaining)
                        effect="flotation"
                        detail=f"{target}: -1 flotation"
                    else:
                        self._crew[target]=CrewState(state.crew,lost_at=state.water)
                        self._coastal_grace.discard(target)
                        self._fins.discard(target)
                        effect="lost"
                        detail=f"{target} lost to Reef Stalker"
            elif kind is CreatureKind.LEVIATHAN and target in vessels:
                if target in self._storm_kits:
                    self._storm_kits.discard(target)
                    effect="protected"
                    detail=f"{target}: Storm Kit held"
                else:
                    vessel=self._vessels[target]
                    represented=self.passenger_counts(target)
                    helm=self.helm_teams(target)
                    eligible=(*helm,*(team for team in represented if team not in helm))
                    if vessel.hull_strain<MAX_HULL_STRAIN and self._consume_defense(TacticKind.BRACE,eligible,target):
                        effect="protected"
                        detail=f"{target}: Hull Brace"
                    else:
                        strain=min(MAX_HULL_STRAIN,vessel.hull_strain+1)
                        self._vessels[target]=replace(vessel,hull_strain=strain)
                        effect="hull"
                        detail=f"{target}: hull strain {strain}/2"
            else:
                pushed,why=self._push_from_creature(target,loc,plan.destination)
                effect="push" if pushed else "protected" if why=="anchored" else "blocked"
                detail=f"{target}: {why}"
        self._discover_artifacts()
        return MarineOutcome(kind,plan.creature.id,self.round,plan.path,target,effect,detail)

    def recovery_error(self, actor_id, coord):
        if self.phase is not TurnPhase.MANEUVER:
            return "Recovery is only available during Maneuver."
        card = self._pickups.get(coord)
        if card is None:
            return "No recoverable supplies at that hex."
        if self.points < RECOVERY_COST:
            return "Recovery costs 1 AP."
        own_crew = self.owns_crew(actor_id)
        staffed = (self.can_service(actor_id) and any(
            p.crew.team == self.active_team for p in self.passengers(actor_id)))
        if not (own_crew or staffed):
            return "Select your crew or a staffed vessel."
        if self.location(actor_id).distance(coord) > self.recovery_range(actor_id):
            return f"Supplies must be within {self.recovery_range(actor_id)} hex(es)."
        if card.kind is DiscoveryKind.PROVISIONS:
            state = self._crew.get(actor_id)
            if not own_crew or state.water is None or state.flotation >= MAX_FLOTATION:
                return "Provisions need a swimmer with room for flotation."
        elif card.kind is DiscoveryKind.CACHE:
            if self.inventory()[card.gear] >= MAX_STOCK:
                return "Equipment stock is full (2 per type)."
        elif card.kind is DiscoveryKind.TACTIC:
            if not self.tactics_enabled or card.tactic is None:
                return "Field notes are disabled."
            if sum(self.tactics_hand().values())>=HAND_LIMIT:
                return "Tactical hand is full (4 notes)."
        elif not any(self.inventory()[kind] == 0 for kind in EquipmentKind):
            return "Salvage requires a depleted equipment type."
        return None

    def recoverable(self, actor_id):
        return tuple(h for h in sorted(self._pickups) if not self.recovery_error(actor_id, h))

    def recover(self, actor_id, coord):
        error = self.recovery_error(actor_id, coord)
        if error:
            raise ManeuverError(error)
        card = self._pickups[coord]
        if card.kind is DiscoveryKind.PROVISIONS:
            state = self._crew[actor_id]
            self._crew[actor_id] = replace(state, flotation=state.flotation + 1)
            detail = "+1 flotation"
        elif card.kind is DiscoveryKind.TACTIC:
            self._tactics[self.active_team][card.tactic]+=1
            detail=card.tactic.value+" note"
        else:
            kind = card.gear if card.kind is DiscoveryKind.CACHE else next(
                k for k in EquipmentKind if self.inventory()[k] == 0)
            self._inventory[self.active_team][kind] += 1
            detail = kind.value
        del self._pickups[coord]
        self._points -= RECOVERY_COST
        return f"Recovered {detail} (1 AP)."

    def _discover_artifacts(self):
        """Reveal treasure from actual unresolved crew positions, not inspection."""
        if not self.artifacts_enabled:
            return
        explored=set()
        for cid,state in self._crew.items():
            h=self.location(cid)
            if h is None:
                continue
            explored.add(h)
            if self.specializations_enabled and state.crew.role=="Researcher":
                explored.update(h.neighbors())
        self._artifacts.reveal(explored)

    @property
    def artifact_sites(self):
        """Public unclaimed treasures; hidden sites cannot leak through targets."""
        return self._artifacts.visible_sites

    @property
    def expired_artifacts(self):
        return self._artifacts.expired

    def artifact_cargo(self, actor_id):
        return self._artifacts.cargo.get(actor_id,())

    def artifact_capacity(self, actor_id):
        state=self._crew.get(actor_id)
        if state is None:
            return 0
        return RESEARCHER_CAPACITY if self.specializations_enabled and state.crew.role=="Researcher" else DEFAULT_CAPACITY

    def artifact_point_value(self, kind, actor_id=None):
        state=self._crew.get(actor_id)
        return self.crew_balance.artifact_points(
            kind, researcher=bool(state and self.specializations_enabled and state.crew.role=="Researcher"))

    def artifact_value(self, actor_id):
        return sum(self.artifact_point_value(a.kind, actor_id) for a in self.artifact_cargo(actor_id))

    def artifact_secured(self, actor_id):
        """Permanent deposits plus cargo carried to safety; never counts unsecured cargo."""
        state=self._crew[actor_id]
        return self._artifacts.deposited.get(actor_id,()) + (self.artifact_cargo(actor_id) if state.rescued else ())

    def artifact_error(self, actor_id, coord=None, *, choosing=False):
        if not self.artifacts_enabled:
            return "Artifact recovery is disabled."
        if self.phase is not TurnPhase.MANEUVER:
            return "Artifact recovery is available during Maneuver."
        if not self.owns_crew(actor_id):
            return "Select your own crew member; Tab selects boat passengers."
        if self.points<ARTIFACT_COST:
            return "Artifact recovery costs 1 AP."
        if len(self.artifact_cargo(actor_id))>=self.artifact_capacity(actor_id):
            return "This crew member's artifact cargo is full."
        if choosing:
            return None
        site=self.artifact_sites.get(coord)
        if site is None:
            return "No recoverable artifact at that hex."
        state=self._crew[actor_id]
        researcher=self.actor_specialty(actor_id)=="Researcher"
        distance=self.location(actor_id).distance(coord)
        if site.floating:
            if not self.tide.is_water(coord) or distance>(2 if researcher else 1):
                return "Floating artifacts are out of recovery range."
        elif state.land is None or not self.tide.is_land(coord) or distance>(1 if researcher else 0):
            return "Dry excavation requires standing on the site (Researcher: adjacent land)."
        return None

    def artifact_targets(self, actor_id):
        if self.artifact_error(actor_id,choosing=True):
            return ()
        return tuple(h for h in sorted(self.artifact_sites) if not self.artifact_error(actor_id,h))

    def recover_artifact(self, actor_id, coord):
        error=self.artifact_error(actor_id,coord)
        if error:
            raise ManeuverError(error)
        item=self._artifacts.collect(actor_id,coord)
        self._points-=ARTIFACT_COST
        return f"Recovered {item.kind.label} (1 AP). Deposit at a station (P) or evacuate to score."

    def _deposit_stations(self, actor_id):
        # Deposit and permanent evacuation share the same physical approach.
        # Depositing never moves the crew, changes helm or resets flotation.
        return tuple(a.destination for a in self.legal_actions(actor_id, affordable_only=False)
                     if a.kind is ActionKind.EVACUATE)

    def deposit_error(self, actor_id, station=None):
        if not self.artifacts_enabled:
            return "Artifact deposits are disabled."
        if self.phase is not TurnPhase.MANEUVER:
            return "Deposit treasure during Maneuver."
        if not self.owns_crew(actor_id):
            return "Select your own crew member; Tab selects boat passengers."
        if not self.artifact_cargo(actor_id):
            return "This crew member has no treasure to deposit."
        if self.points<DEPOSIT_COST:
            return "Depositing treasure costs 1 AP."
        targets=self._deposit_stations(actor_id)
        if not targets or (station is not None and station not in targets):
            return "Bring the carrier by boat or swimming beside a rescue station."
        return None

    def deposit_targets(self, actor_id):
        return () if self.deposit_error(actor_id) else self._deposit_stations(actor_id)

    def deposit_artifacts(self, actor_id, station):
        """Deposit all of one selected carrier's cargo; remain in play."""
        error=self.deposit_error(actor_id,station)
        if error or station is None:
            raise ManeuverError(error or "Choose an adjacent rescue station.")
        value=self.artifact_value(actor_id)
        items=self._artifacts.deposit(actor_id)
        self._points-=DEPOSIT_COST
        return f"Deposited {len(items)} artifact(s): +{value} pts. Crew stays in play (1 AP)."

    def rescued_count(self, team: Team | None = None) -> int:
        return sum(c.rescued for c in self._crew.values()
                   if team is None or c.crew.team == team)

    def lost_count(self, team: Team | None = None) -> int:
        return sum(c.lost for c in self._crew.values()
                   if team is None or c.crew.team == team)

    def score(self, team: Team) -> TeamScore:
        """Live score from rescued crew, safe cargo, and permanent deposits."""
        if team not in self.teams:
            raise ManeuverError("Team is not participating in this match.")
        return score_team(team, self._crew.values(),self._artifacts.cargo,self.specializations_enabled,self._artifacts.deposited,crew_balance=self.crew_balance)

    @property
    def standings(self) -> tuple[Standing, ...]:
        return rank_scores(self.score(team) for team in self.teams)

    @property
    def results(self) -> MatchResults | None:
        """Only a completed match has winners; live rankings are provisional."""
        return final_results(self.standings) if self.finished else None

    def crew_at(self, coord: Hex) -> CrewState | None:
        return next((c for c in self._crew.values() if c.land == coord or c.water == coord), None)

    def vessel_at(self, coord: Hex) -> Vessel | None:
        return next((v for v in self._vessels.values() if v.coord == coord), None)

    def passengers(self, vessel_id: str) -> tuple[CrewState, ...]:
        return tuple(c for c in self._crew.values() if c.vessel_id == vessel_id)

    def location(self, actor_id: str) -> Hex | None:
        if actor_id in self._vessels:
            return self._vessels[actor_id].coord
        state = self._crew.get(actor_id)
        if state is None or state.resolved:
            return None
        if state.land is not None:
            return state.land
        if state.water is not None:
            return state.water
        return self._vessels[state.vessel_id].coord

    def owns_crew(self, actor_id: str) -> bool:
        state = self._crew.get(actor_id)
        return state is not None and not state.resolved and state.crew.team == self.active_team

    def passenger_counts(self, vessel_id: str):
        """Read-only team counts derived from the current passenger roster."""
        counts = {}
        for passenger in self.passengers(vessel_id):
            team=passenger.crew.team
            counts[team]=counts.get(team,0)+1
        return MappingProxyType({team:counts[team] for team in self.teams if team in counts})

    def helm_teams(self, vessel_id: str) -> tuple[Team, ...]:
        """Most seats wins; tied leading teams share the helm.
        
        Empty craft are neutral. can_command grants any active expedition
        empty dispatch rights. Legacy practice grants all represented teams helm rights.
        """
        counts=self.passenger_counts(vessel_id)
        if not counts:
            return ()
        if not self.shared_vessels:
            return tuple(counts)
        leading=max(counts.values())
        return tuple(team for team,count in counts.items() if count==leading)

    def can_command(self, vessel_id: str) -> bool:
        if self.finished or vessel_id not in self._vessels:
            return False
        return not self.passengers(vessel_id) or self.active_team in self.helm_teams(vessel_id)

    def can_service(self, vessel_id: str) -> bool:
        """Any represented team may maintain/protect the craft.

        Empty craft retain neutral equipment eligibility; repair and salvage
        still require a passenger belonging to the active team.
        """
        if self.finished or vessel_id not in self._vessels:
            return False
        passengers=self.passengers(vessel_id)
        return not passengers or any(p.crew.team == self.active_team for p in passengers)

    def inventory(self, team: Team | None = None):
        """Read-only stock for the specified team (active team by default)."""
        return MappingProxyType(self._inventory.get(team if team is not None else
                                                    self.active_team, {}))

    def equipment_status(self, actor_id: str) -> tuple[EquipmentKind, ...]:
        """Persistent and temporary protection currently attached to an actor."""
        return tuple(kind for kind, targets in (
            (EquipmentKind.JACKET, self._jackets),
            (EquipmentKind.FINS, self._fins),
            (EquipmentKind.ANCHOR, self._anchors),
            (EquipmentKind.STORM_KIT, self._storm_kits),
        ) if actor_id in targets)

    def equipment_error(self, kind: EquipmentKind, actor_id: str | None) -> str | None:
        """Return the first reason an activation is illegal, without changing state."""
        if self.finished:
            return "The match is finished."
        if self.phase is not TurnPhase.MANEUVER:
            return "Equipment can only be used during Maneuver."
        if not isinstance(kind, EquipmentKind):
            return "Unknown equipment."
        if not self.inventory().get(kind, 0):
            return f"No {kind.value} remaining."
        if self.points < EQUIPMENT_COST:
            return "Equipment costs 1 AP."
        if kind in (EquipmentKind.JACKET, EquipmentKind.FINS, EquipmentKind.RAFT):
            if not self.owns_crew(actor_id):
                return "Select one of your own crew."
            state = self._crew[actor_id]
            if kind is EquipmentKind.JACKET:
                if not self.tide.enabled:
                    return "Flotation equipment needs rising tide."
                if actor_id in self._jackets:
                    return "Crew already has a life jacket."
                if state.water is not None and state.flotation >= MAX_FLOTATION:
                    return "Flotation reserve is already full."
            elif kind is EquipmentKind.FINS:
                if state.water is None:
                    return "Select a stranded swimmer."
                if actor_id in self._fins:
                    return "Swim fins are already active."
            elif state.water is None:
                return "Select a stranded swimmer."
            elif state.flotation >= MAX_FLOTATION:
                return "Flotation reserve is already full."
        else:
            if not self.can_service(actor_id):
                return "Select a neutral vessel or one carrying your crew."
            if kind is EquipmentKind.ANCHOR:
                if (self.ocean.current.kind not in (EventKind.CURRENT, EventKind.WHIRLPOOL)
                        and not (self.next_creature and self.next_creature.kind is CreatureKind.MANTA)):
                    return "Sea anchor needs current, whirlpool or next Manta."
                if actor_id in self._anchors:
                    return "Vessel already has a sea anchor."
            else:
                if (self.ocean.current.kind is not EventKind.STORM
                        and not (self.next_creature and self.next_creature.kind is CreatureKind.LEVIATHAN)):
                    return "Storm kit needs storm or next Leviathan."
                if actor_id in self._storm_kits:
                    return "Storm kit is already active."
        return None

    def use_equipment(self, kind: EquipmentKind, actor_id: str | None) -> str:
        """Spend an item and 1 AP only after validating ownership and conditions."""
        error = self.equipment_error(kind, actor_id)
        if error:
            raise ManeuverError(error)
        if kind is EquipmentKind.JACKET:
            state = self._crew[actor_id]
            if state.water is None:
                self._jackets.add(actor_id)
                detail = "ready for future flooding"
            else:
                self._crew[actor_id] = replace(state, flotation=state.flotation + 1)
                detail = f"{state.flotation + 1} tides left"
        elif kind is EquipmentKind.RAFT:
            state = self._crew[actor_id]
            reserve = min(MAX_FLOTATION, state.flotation + 2)
            self._crew[actor_id] = replace(state, flotation=reserve)
            detail = f"{reserve} tides left"
        elif kind is EquipmentKind.FINS:
            self._fins.add(actor_id)
            detail = "1 AP swimming this turn"
        elif kind is EquipmentKind.ANCHOR:
            self._anchors.add(actor_id)
            detail = "holds against drift or Manta"
        else:
            self._storm_kits.add(actor_id)
            detail = "storm surcharge waived; hull protection"
        self._inventory[self.active_team][kind] -= 1
        self._points -= EQUIPMENT_COST
        return f"{kind.value}: {detail}. (1 AP)"

    def actors_at(self, coord: Hex) -> tuple[str, ...]:
        """Selectable actors: commandable vessel first, otherwise own passengers."""
        if self.phase is not TurnPhase.MANEUVER:
            return ()
        crew = self.crew_at(coord)
        if crew is not None:
            return (crew.crew.id,) if self.owns_crew(crew.crew.id) else ()
        vessel = self.vessel_at(coord)
        if vessel is None or not self.can_service(vessel.id):
            return ()
        own=tuple(p.crew.id for p in self.passengers(vessel.id) if self.owns_crew(p.crew.id))
        # Minority teams select their own passenger first and can Tab to the
        # vessel for repair or equipment, not voluntary steering.
        return (vessel.id,*own) if self.can_command(vessel.id) else (*own,vessel.id)

    def emergency_dispatch(self, actor_id, destination) -> bool:
        """Empty rescue craft can approach a friendly swimmer for 1 base AP.
        
        Only a final adjacent approach is discounted, not general repositioning.
        The destination must still pass all ordinary movement checks.
        """
        if not self.fleet_balance.emergency_dispatch or not self.shared_vessels:
            return False
        vessel = self._vessels.get(actor_id)
        if vessel is None or self.passengers(actor_id) or vessel.coord.distance(destination) != 1:
            return False
        friendly = [s.water for s in self._crew.values()
                    if s.water is not None and s.crew.team == self.active_team]
        return (not any(vessel.coord.distance(h) == 1 for h in friendly) and
                any(vessel.coord.distance(h) == 2 and destination.distance(h) == 1 for h in friendly))

    def legal_actions(self, actor_id: str, *, affordable_only: bool = True) -> tuple[Maneuver, ...]:
        """Adjacent valid destinations with their exact cost; no side effects."""
        if self.phase is not TurnPhase.MANEUVER:
            return ()
        actions = []
        if self.owns_crew(actor_id):
            state = self._crew[actor_id]
            origin = self.location(actor_id)
            for tile in self.board.neighbors(origin):
                dest = tile.coord
                if state.land is not None:
                    if self.tide.is_land(dest) and self.crew_at(dest) is None:
                        cost = 2 if tile.elevation > self.board.tiles[origin].elevation and self.actor_specialty(actor_id)!="Scout" else 1
                        actions.append(Maneuver(actor_id, dest, ActionKind.WALK, cost))
                    elif self.tide.is_water(dest):
                        vessel = self.vessel_at(dest)
                        if vessel is not None and len(self.passengers(vessel.id)) < VESSEL_CAPACITY:
                            actions.append(Maneuver(actor_id, dest, ActionKind.BOARD, 1))
                        elif (self.specializations_enabled and vessel is None and
                              self.crew_at(dest) is None and not self._water_entry_blocked(dest)):
                            actions.append(Maneuver(actor_id,dest,ActionKind.ENTER_WATER,2))
                elif state.water is not None:
                    if self.tide.is_land(dest) and self.crew_at(dest) is None:
                        actions.append(Maneuver(actor_id, dest, ActionKind.CLAMBER, 2))
                    elif self.tide.is_water(dest):
                        vessel = self.vessel_at(dest)
                        if vessel is not None and len(self.passengers(vessel.id)) < VESSEL_CAPACITY:
                            actions.append(Maneuver(actor_id, dest, ActionKind.BOARD, 1))
                        elif vessel is None and self.crew_at(dest) is None and not self._water_entry_blocked(dest):
                            actions.append(Maneuver(actor_id, dest, ActionKind.SWIM, 1 if actor_id in self._fins else 2))
                    elif tile.terrain is Terrain.STATION:
                        actions.append(Maneuver(actor_id, dest, ActionKind.EVACUATE, 1))
                else:
                    if self.tide.is_land(dest) and self.crew_at(dest) is None:
                        actions.append(Maneuver(actor_id, dest, ActionKind.DISEMBARK, 1))
                    elif tile.terrain is Terrain.STATION:
                        actions.append(Maneuver(actor_id, dest, ActionKind.EVACUATE, 1))
                    elif self.shared_vessels and self.tide.is_water(dest):
                        vessel=self.vessel_at(dest)
                        if vessel is not None:
                            if len(self.passengers(vessel.id)) < VESSEL_CAPACITY:
                                actions.append(Maneuver(actor_id,dest,ActionKind.TRANSFER,1))
                        elif self.crew_at(dest) is None and not self._water_entry_blocked(dest):
                            actions.append(Maneuver(actor_id,dest,ActionKind.ABANDON,1))
        elif self.can_command(actor_id):
            vessel = self._vessels[actor_id]
            staffed = bool(self.passengers(actor_id))
            kind = ActionKind.SAIL if staffed else ActionKind.DISPATCH
            if vessel.hull_strain >= MAX_HULL_STRAIN:
                return ()
            for tile in self.board.neighbors(vessel.coord):
                dest = tile.coord
                if (self.tide.is_water(dest) and self.vessel_at(dest) is None
                        and self.crew_at(dest) is None and not self._water_entry_blocked(dest)):
                    cost = (1 if staffed or self.emergency_dispatch(actor_id, dest) else 2) + int(vessel.hull_strain>0)
                    actions.append(Maneuver(actor_id, dest, kind,
                                            cost+(0 if actor_id in self._storm_kits else
                                                  self.ocean.current.vessel_surcharge(dest))))
        if actor_id==self._route_target:
            actions=[replace(a,cost=a.cost-1,discount=True) if a.cost>1 and a.kind in (ActionKind.WALK,ActionKind.SWIM,ActionKind.CLAMBER) else a for a in actions]
        return tuple(a for a in actions if not affordable_only or a.cost <= self.points)

    def perform(self, actor_id: str, destination: Hex) -> Maneuver:
        """Validate again at execution time; rejected actions spend nothing."""
        if self.phase is not TurnPhase.MANEUVER:
            raise ManeuverError("Movement is only allowed during Maneuver.")
        action = next((a for a in self.legal_actions(actor_id, affordable_only=False)
                       if a.destination == destination), None)
        if action is None:
            raise ManeuverError("That destination is not legal for the selected actor.")
        if action.cost > self.points:
            raise ManeuverError("Not enough action points.")
        if action.kind in (ActionKind.SAIL, ActionKind.DISPATCH):
            vessel = self._vessels[actor_id]
            facing = Hex(2*destination.q-vessel.coord.q, 2*destination.r-vessel.coord.r)
            self._vessels[actor_id] = replace(vessel, coord=destination, facing=facing)
        else:
            state = self._crew[actor_id]
            if action.kind in (ActionKind.BOARD, ActionKind.TRANSFER):
                vessel = self.vessel_at(destination)
                self._crew[actor_id] = CrewState(state.crew, vessel_id=vessel.id)
                self._fins.discard(actor_id)
                self._coastal_grace.discard(actor_id)
            elif action.kind == ActionKind.EVACUATE:
                self._crew[actor_id] = CrewState(state.crew, evacuated_at=destination)
                self._jackets.discard(actor_id)
                self._fins.discard(actor_id)
                self._coastal_grace.discard(actor_id)
            elif action.kind == ActionKind.SWIM:
                self._crew[actor_id] = CrewState(state.crew, water=destination, flotation=state.flotation)
            elif action.kind in (ActionKind.ABANDON,ActionKind.ENTER_WATER):
                self._enter_water(actor_id,state,destination)
                # Mid-round entry gets full reserve through the imminent tide.
                self._coastal_grace.add(actor_id)
            else:
                self._crew[actor_id] = CrewState(state.crew, land=destination)
                self._fins.discard(actor_id)
                self._coastal_grace.discard(actor_id)
        self._discover_artifacts()
        self._points -= action.cost
        if action.discount:
            self._route_target=None
        if self.finished:
            self._points = 0
        return action

    def _resolve_tide(self) -> TideOutcome:
        # Existing swimmers use flotation; newly stranded crew have two full
        # future tide phases to recover. Safe, lost and aboard crew are unaffected.
        report = self.tide.advance()
        lost, stranded = [], []
        flooded = set(report.submerged)
        for cid, state in list(self._crew.items()):
            if state.water is not None:
                if cid in self._coastal_grace:
                    continue
                remaining = state.flotation - 1
                if remaining == 0:
                    self._crew[cid] = CrewState(state.crew, lost_at=state.water)
                    lost.append(cid)
                else:
                    self._crew[cid] = replace(state, flotation=remaining)
            elif state.land in flooded:
                self._strand(cid,state)
                stranded.append(cid)
        self._coastal_grace.clear()
        self._latest_flood=sorted(report.submerged)[-1] if report.submerged else None
        self._artifacts.flood(report.submerged,self.round)
        self.last_discoveries = self._reveal_discoveries(report.submerged)
        return TideOutcome(report, tuple(stranded), tuple(lost))

    def _resolve_ocean(self) -> OceanOutcome:
        occupancy={v.id:v.coord for v in self._vessels.values()}
        occupancy.update({cid:s.water for cid,s in self._crew.items() if s.water is not None})
        result=drift(self.ocean.current,occupancy,self.tide.is_water,protected=self._anchors, blocked_destinations=set(self._wreckage) | self.marine.positions)
        for move in result.moves:
            if move.actor_id in self._vessels:
                vessel=self._vessels[move.actor_id]
                facing=Hex(2*move.destination.q-vessel.coord.q,
                           2*move.destination.r-vessel.coord.r)
                self._vessels[move.actor_id]=replace(vessel,coord=move.destination,facing=facing)
            else:
                state=self._crew[move.actor_id]
                self._crew[move.actor_id]=replace(state,water=move.destination)
        self._discover_artifacts()
        return result

    def _resolve_surge(self):
        """Terminal loss of unresolved crew and all remaining island/fleet assets."""
        lost=[]
        for cid,state in self._crew.items():
            if not state.resolved:
                self._crew[cid]=CrewState(state.crew,lost_at=self.location(cid))
                lost.append(cid)
        vessels=tuple(self._vessels)
        self._vessels.clear()
        report=self.tide.surge()
        self.last_tide=TideOutcome(report,(),tuple(lost))
        self.last_expired_artifacts=self._artifacts.sink_remaining()
        self._pickups.clear()
        self._wreckage.clear()
        self._coastal_grace.clear()
        self._jackets.clear()
        self._anchors.clear()
        self.marine.clear_after_surge()
        self.surge.outcome=SurgeOutcome(self.round,tuple(lost),vessels,report.submerged)
        self.ocean.advance()
        self._round+=1
        self._phase=TurnPhase.COMPLETE
        self._points=0

    def end_turn(self) -> Team | None:
        """Advance to an unresolved team; run the tide exactly at round wrap."""
        if self.finished:
            self._points=0
            return None
        if self.structured_turns and self.phase is not TurnPhase.OCEAN_ACTIVITY:
            raise ManeuverError("Complete the current turn phase first.")
        self.last_tide = None
        self.last_ocean = None
        self.last_collapse = None
        self.last_discoveries = ()
        self.last_marine = None
        self.last_defense = None
        self.last_expired_artifacts=()
        if self.marine_due:
            self.last_marine = self._resolve_marine()
        self._fins.clear()
        self._storm_kits.clear()
        self._route_target=None
        self._free_repair_used=False
        self._tactic_played=False
        self._turn_budget=self.pace.action_points
        if self.finished:
            self._points = 0
            return None
        # At most one additional wrap is needed after resolving the tide:
        # if any crew survives, their team occurs in the remaining cycle.
        for _ in self.teams:
            self._team_index = (self._team_index + 1) % len(self.teams)
            if self._team_index == 0:
                if self.surge.due(self.round):
                    self._resolve_surge()
                    return None
                self.last_tide = self._resolve_tide()
                self.surge.observe(self.tide.flooded,self.round)
                if not self.finished and self.ocean.enabled:
                    self.last_ocean = self._resolve_ocean()
                self._anchors.clear()
                for coord, expiry in list(self._wreckage.items()):
                    if expiry <= self.round:
                        del self._wreckage[coord]
                self.last_expired_artifacts=self._artifacts.expire(self.round)
                self.ocean.advance()
                self._round += 1
                if self.finished:
                    self._points = 0
                    return None
            if any(c.crew.team == self.teams[self._team_index] and not c.resolved
                   for c in self._crew.values()):
                self._points = self.pace.action_points
                self._phase=TurnPhase.PREPARATION if self.structured_turns else TurnPhase.MANEUVER
                return self.active_team
        raise RuntimeError("Active crew exist but no playable team was found.")
