"""Strict turn phases, selected erosion, immediate flooding and round resolution."""
import unittest
from random import Random
from game.board import Hex, Terrain, generate_board
from game.deployment import Deployment
from game.equipment import EquipmentKind as Gear
from game.maneuver import Match, ManeuverError, ActionKind, TURN_POINTS, FLOTATION_ROUNDS
from game.phases import TurnPhase as Phase
from game.tide import Tide
from test_maneuver import path


def fixture(seed=2026, count=2, *, weak_owner=1, near_boat=False, events=False, tide=True):
    # Place the selected team Scout on an exposed fragile lowland.
    for s in range(seed,seed+60):
        dep=Deployment(generate_board(s),count)
        b=dep.board
        weak=next((t.coord for t in b.land
                   if t.terrain is Terrain.LOWLAND and t.stability==1
                   and Tide(b).exposed(t.coord)
                   and (not near_boat or any(v.coord.distance(t.coord)==1 for v in dep.vessels))),None)
        if weak is None:continue
        inland=iter(t.coord for t in sorted(b.land,key=lambda t:-t.elevation)
                    if t.coord!=weak)
        for c in dep.crew:
            dep.deploy(weak if c.id==f"T{weak_owner}-1" else next(inland))
        dep.lock()
        return Match(dep,rising_tide=tide,ocean_events=events,discoveries=False,creatures=False,shared_vessels=False,tactics=False,specializations=False,catastrophe=False),weak
    raise AssertionError("Could not find fragile coast")


def start_maneuver(m):
    assert m.phase is Phase.PREPARATION
    m.advance_phase()
    assert m.phase is Phase.MANEUVER


def finish_turn(m,target=None):
    """Use the actual phase APIs; choose a legal target when required."""
    if m.finished:return
    if m.phase is Phase.PREPARATION:start_maneuver(m)
    if m.phase is Phase.MANEUVER:m.advance_phase()
    if m.phase is Phase.COASTAL_COLLAPSE:
        targets=m.collapse_targets
        if targets:
            m.collapse(target if target is not None else max(targets,key=lambda h:m.tide.integrity[h]))
        else:m.advance_phase()
    assert m.phase is Phase.OCEAN_ACTIVITY
    m.advance_phase()


def complete_round(m):
    round_no=m.round
    while not m.finished and m.round==round_no:
        finish_turn(m)


class PhaseTests(unittest.TestCase):
    def test_default_strict_order_and_rejects_skipping(self):
        m,h=fixture()
        self.assertIs(m.phase,Phase.PREPARATION)
        self.assertEqual((m.points,m.round,m.tide.completed_rounds),(4,1,0))
        self.assertFalse(m.legal_actions("T1-1"))
        with self.assertRaises(ManeuverError):m.perform("T1-1",h)
        with self.assertRaises(ManeuverError):m.use_equipment(Gear.JACKET,"T1-1")
        with self.assertRaises(ManeuverError):m.collapse(h)
        with self.assertRaises(ManeuverError):m.end_turn()
        self.assertEqual(m.points,TURN_POINTS)
        start_maneuver(m)
        self.assertTrue(m.legal_actions("T1-1"))
        self.assertTrue(m.owns_crew("T1-1"))
        self.assertIs(m.advance_phase(),Phase.COASTAL_COLLAPSE)
        self.assertEqual(m.points,0)
        self.assertTrue(m.collapse_targets)
        with self.assertRaises(ManeuverError):m.advance_phase()
        with self.assertRaises(ManeuverError):m.end_turn()
        with self.assertRaises(ManeuverError):m.use_equipment(Gear.JACKET,"T1-1")
        self.assertFalse(m.legal_actions("T1-1",affordable_only=False))
        outcome=m.collapse(h)
        self.assertEqual(outcome.team,m.teams[0])
        self.assertIs(m.phase,Phase.OCEAN_ACTIVITY)
        self.assertFalse(m.collapse_targets)
        with self.assertRaises(ManeuverError):m.collapse(h)
        self.assertIs(m.advance_phase(),Phase.PREPARATION)
        self.assertEqual((m.active_team,m.round,m.points,m.tide.completed_rounds),
                         (m.teams[1],1,TURN_POINTS,0))
        self.assertIsNone(m.last_collapse)

    def test_phase_change_discards_unused_ap_only_at_maneuver_end(self):
        m,h=fixture()
        start_maneuver(m)
        m.use_equipment(Gear.JACKET,"T1-1")
        self.assertEqual(m.points,3)
        m.advance_phase()
        self.assertEqual(m.points,0)
        m.collapse(h)
        self.assertEqual(m.points,0)
        m.advance_phase()
        self.assertEqual(m.points,4)
        self.assertEqual(m.inventory(m.teams[0])[Gear.JACKET],0)

    def test_coast_targets_obey_exposure_elevation_and_stations(self):
        for seed in range(8):
            tide=Tide(generate_board(seed))
            self.assertTrue(tide.coastal_targets())
            for _ in range(18):
                wanted=tuple(sorted(t.coord for t in tide.board.land
                                    if tide.exposed(t.coord) and t.elevation<=tide.level+1))
                self.assertEqual(tide.coastal_targets(),wanted)
                self.assertTrue(all(tide.is_land(h) for h in wanted))
                tide.advance()
            self.assertFalse(any(t.coord in tide.coastal_targets() for t in tide.board.stations))

    def test_invalid_coastal_targets_do_not_mutate_or_advance(self):
        m,h=fixture()
        start_maneuver(m);m.advance_phase()
        interior=next(t.coord for t in m.board.land if not m.tide.exposed(t.coord))
        sea=next(t.coord for t in m.board.tiles.values() if t.terrain is Terrain.SEA)
        initial=dict(m.tide.integrity)
        for bad in (interior,sea,m.board.stations[0].coord,Hex(99,99)):
            with self.assertRaises(ManeuverError):m.collapse(bad)
            self.assertIs(m.phase,Phase.COASTAL_COLLAPSE)
            self.assertEqual(dict(m.tide.integrity),initial)
        m.collapse(h);m.advance_phase();start_maneuver(m);m.advance_phase()
        with self.assertRaises(ManeuverError):m.collapse(h)

    def test_stress_weakens_intact_coast_without_immediate_flood(self):
        m,_=fixture()
        start_maneuver(m);m.advance_phase()
        target=next(h for h in m.collapse_targets if m.tide.integrity[h]>1)
        old=dict(m.tide.integrity)
        result=m.collapse(target)
        self.assertFalse(result.stress.submerged)
        self.assertEqual(result.stress.before,old[target])
        self.assertEqual(result.stress.after,old[target]-1)
        self.assertEqual(m.tide.integrity[target],old[target]-1)
        self.assertTrue(m.tide.is_land(target))
        self.assertEqual(m.tide.completed_rounds,0)
        self.assertEqual(result.stranded,())

    def test_rival_crew_stranded_and_grace_until_next_round(self):
        m,h=fixture(weak_owner=2)
        finish_turn(m,h)
        self.assertTrue(m.tide.is_water(h))
        self.assertEqual(m.crew["T2-1"].water,h)
        self.assertEqual(m.crew["T2-1"].flotation,FLOTATION_ROUNDS)
        self.assertEqual(m.active_team,m.teams[1])
        self.assertEqual(m.round,1)
        finish_turn(m)
        self.assertEqual(m.round,2)
        self.assertEqual(m.crew["T2-1"].flotation,FLOTATION_ROUNDS)
        complete_round(m)
        self.assertEqual(m.crew["T2-1"].flotation,1)
        complete_round(m)
        self.assertTrue(m.crew["T2-1"].lost)
        self.assertEqual(m.score(m.teams[1]).total,0)

    def test_prepared_jacket_works_on_player_collapsed_tile(self):
        m,h=fixture()
        start_maneuver(m)
        m.use_equipment(Gear.JACKET,"T1-1")
        m.advance_phase()
        out=m.collapse(h)
        self.assertEqual(out.stranded,("T1-1",))
        self.assertEqual(m.crew["T1-1"].flotation,3)
        self.assertNotIn(Gear.JACKET,m.equipment_status("T1-1"))
        m.advance_phase();finish_turn(m)
        self.assertEqual(m.crew["T1-1"].flotation,3)
        complete_round(m)
        self.assertEqual(m.crew["T1-1"].flotation,2)

    def test_midround_stranding_can_board_before_tide(self):
        m,h=fixture(weak_owner=2,near_boat=True)
        finish_turn(m,h)
        start_maneuver(m)
        boat=next(v for v in m.vessels.values() if v.coord.distance(h)==1)
        self.assertIs(m.perform("T2-1",boat.coord).kind,ActionKind.BOARD)
        self.assertIsNone(m.crew["T2-1"].flotation)
        finish_turn(m)
        self.assertEqual(m.crew["T2-1"].vessel_id,boat.id)
        self.assertFalse(m.crew["T2-1"].lost)

    def test_same_hex_can_be_stressed_by_later_team_but_not_twice_same_turn(self):
        m,_=fixture()
        start_maneuver(m);m.advance_phase()
        target=next(h for h in m.collapse_targets if m.tide.integrity[h]>=2)
        original=m.tide.integrity[target]
        m.collapse(target)
        with self.assertRaises(ManeuverError):m.collapse(target)
        m.advance_phase()
        finish_turn(m,target)
        self.assertEqual(m.tide.integrity[target],original-2)
        self.assertEqual(m.tide.is_water(target),original==2)

    def test_calm_mode_skips_collapse_but_retains_phase_order(self):
        m,_=fixture(tide=False)
        start_maneuver(m)
        self.assertIs(m.advance_phase(),Phase.COASTAL_COLLAPSE)
        self.assertFalse(m.collapse_targets)
        self.assertIs(m.advance_phase(),Phase.OCEAN_ACTIVITY)
        self.assertIs(m.advance_phase(),Phase.PREPARATION)
        finish_turn(m)
        self.assertEqual(m.round,2)
        self.assertFalse(m.tide.flooded)

    def test_round_end_happens_only_after_last_ocean_phase(self):
        m,_=fixture(events=True,count=4)
        expected=m.ocean.forecast
        for i in range(3):
            finish_turn(m)
            self.assertEqual(m.tide.completed_rounds,0)
            self.assertIsNone(m.last_tide)
            self.assertEqual(m.round,1)
            self.assertEqual(m.active_team,m.teams[i+1])
        start_maneuver(m);m.advance_phase();m.collapse(m.collapse_targets[0])
        self.assertEqual(m.tide.completed_rounds,0)
        self.assertIsNone(m.last_ocean)
        m.advance_phase()
        self.assertEqual(m.round,2)
        self.assertEqual(m.tide.completed_rounds,1)
        self.assertEqual(m.ocean.current,expected)
        self.assertIsNotNone(m.last_ocean)
        self.assertEqual(m.last_ocean.event.round,1)
        self.assertIs(m.phase,Phase.PREPARATION)

    def test_no_coast_remaining_does_not_block_turns(self):
        m,h=fixture(near_boat=True)
        start_maneuver(m)
        adjacent=next(v for v in m.vessels.values() if v.coord.distance(h)==1)
        m.perform("T1-1",adjacent.coord)
        finish_turn(m)
        for _ in range(80):
            if len(m.tide.flooded)==len(m.board.land):break
            finish_turn(m)
        self.assertEqual(len(m.tide.flooded),len(m.board.land))
        self.assertFalse(m.finished)
        if m.phase is Phase.PREPARATION:start_maneuver(m)
        m.advance_phase()
        self.assertFalse(m.collapse_targets)
        self.assertIs(m.advance_phase(),Phase.OCEAN_ACTIVITY)
        m.advance_phase()
        self.assertIs(m.phase,Phase.PREPARATION)

    def test_full_structured_match_final_rescue(self):
        m,h=fixture(near_boat=True)
        start_maneuver(m)
        vid=next(v.id for v in m.vessels.values() if v.coord.distance(h)==1)
        m.perform("T1-1",m.location(vid))
        finish_turn(m)
        for _ in range(100):
            if m.lost_count()==len(m.crew)-1:break
            finish_turn(m)
        self.assertEqual(m.lost_count(),len(m.crew)-1)
        self.assertIs(m.active_team,m.teams[0])
        stations={s.coord for s in m.board.stations}
        route=path(m.location(vid),lambda h:any(n in stations for n in h.neighbors()),
                   lambda h:[n for n in h.neighbors() if m.tide.is_water(n) and
                             m.vessel_at(n) is None and m.crew_at(n) is None])
        self.assertIsNotNone(route)
        start_maneuver(m)
        for dest in route:
            if m.points==0:finish_turn(m);start_maneuver(m)
            m.perform(vid,dest)
        if m.points==0:finish_turn(m);start_maneuver(m)
        station=next(n for n in m.location(vid).neighbors() if n in stations)
        m.perform("T1-1",station)
        self.assertIs(m.phase,Phase.COMPLETE)
        self.assertEqual(m.results.winners,(m.teams[0],))
        self.assertEqual(m.score(m.teams[0]).total,3)
        self.assertFalse(m.collapse_targets)
        with self.assertRaises(ManeuverError):m.advance_phase()
        with self.assertRaises(ManeuverError):m.collapse(h)

    def test_mixed_playthrough_invariants(self):
        for seed,count in ((12,2),(42,3),(2026,4)):
            rng=Random(seed)
            dep=Deployment(generate_board(seed),count);dep.auto_fill();dep.lock()
            m=Match(dep,creatures=False,shared_vessels=False,tactics=False,specializations=False)
            for _ in range(count*12):
                if m.finished:break
                start_maneuver(m)
                for _ in range(4):
                    actions=[a for aid in (*m.crew,*m.vessels) for a in m.legal_actions(aid)]
                    if not actions:break
                    a=rng.choice(actions)
                    m.perform(a.actor_id,a.destination)
                    if m.finished:break
                if m.finished:break
                before=dict(m.tide.integrity)
                m.advance_phase()
                if m.collapse_targets:m.collapse(rng.choice(m.collapse_targets))
                else:m.advance_phase()
                m.advance_phase()
                self.assertTrue(all(m.tide.integrity[h]<=v for h,v in before.items()))
                self.assertTrue(all((m.tide.integrity[h]==0)==(h in m.tide.flooded) for h in before))
                occupied=[v.coord for v in m.vessels.values()]
                for c in m.crew.values():
                    if c.water is not None:
                        self.assertTrue(m.tide.is_water(c.water));occupied.append(c.water)
                    elif c.land is not None:
                        self.assertTrue(m.tide.is_land(c.land));occupied.append(c.land)
                self.assertEqual(len(occupied),len(set(occupied)))
                self.assertEqual(m.ocean.current.round,m.round)
                self.assertEqual(m.tide.completed_rounds,m.round-1)


if __name__=="__main__":
    unittest.main()
