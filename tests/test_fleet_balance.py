"""Independent fleet profile, affordable rescue dispatch and scheduled marine phases."""
import unittest
from collections import Counter
from dataclasses import replace

from game.balance import FLEET_BASELINE, FLEET_TUNED, STANDARD, TUNED
from game.board import generate_board
from game.deployment import Deployment
from game.maneuver import ActionKind, Match, CrewState, ManeuverError, VESSEL_CAPACITY
from game.ocean import OceanEvent, EventKind
from game.playtest import simulate
from test_marine import swimmer
from test_phases import finish_turn, start_maneuver


def fixture(players=2, fleet=FLEET_TUNED, *, hazards=False, **options):
    d=Deployment(generate_board(2026),players,fleet_balance=fleet)
    d.auto_fill();d.lock()
    return Match(d,pace=STANDARD,crew_balance=TUNED,creatures=hazards,
                 ocean_events=hazards,catastrophe=False,**options)


def water_route(m):
    """Unoccupied two-step approach with endpoints exactly two hexes apart."""
    v=next(iter(m.vessels.values()))
    blocked={x.coord for x in m.vessels.values()} | m.marine.positions
    clear={h for h in m.board.tiles if m.tide.is_water(h)
           and h not in blocked and m.crew_at(h) is None and not m._water_entry_blocked(h)}
    for origin in sorted(clear):
        for dest in sorted(set(origin.neighbors()) & clear):
            for target in sorted(set(dest.neighbors()) & clear):
                if origin.distance(target)==2:
                    m._vessels[v.id]=replace(v,coord=origin)
                    return v.id,origin,dest,target
    raise AssertionError("No clear rescue approach")


def cost(m,vid,dest):
    return next(a.cost for a in m.legal_actions(vid,affordable_only=False) if a.destination==dest)


class FleetBalanceTests(unittest.TestCase):
    def test_extra_boat_preserves_seeded_original_and_crew(self):
        for seed in (7,42,2026):
            for players in (2,3,4):
                b=generate_board(seed)
                old=Deployment(b,players,fleet_balance=FLEET_BASELINE)
                new=Deployment(b,players,fleet_balance=FLEET_TUNED)
                self.assertEqual(len(new.vessels),(3,5,6)[players-2])
                self.assertEqual(new.vessels[:len(old.vessels)],old.vessels)
                self.assertEqual(new.vessels,Deployment(b,players,fleet_balance=FLEET_TUNED).vessels)
                self.assertEqual(len({v.coord for v in new.vessels}),len(new.vessels))
                self.assertTrue(all(not b.tiles[v.coord].is_land and b.tiles[v.facing].is_land for v in new.vessels))
                old.auto_fill();new.auto_fill()
                self.assertEqual(old.placements,new.placements)

    def test_slots_rotate_fairly(self):
        for players in (2,3,4):
            counts=Counter()
            for r in range(1,players+1):
                slots=FLEET_TUNED.marine_slots(players,r)
                self.assertEqual(len(slots),2)
                counts.update(slots)
                self.assertEqual(FLEET_BASELINE.marine_slots(players,r),tuple(range(players)))
            self.assertEqual(counts,Counter({slot:2 for slot in range(players)}))

    def test_actual_phases_respect_slots_and_round_wrap(self):
        for n in (2,3,4):
            m=fixture(n,hazards=True)
            for r in (1,2):
                for slot in range(n):
                    due=slot in FLEET_TUNED.marine_slots(n,r)
                    self.assertEqual(m.active_team.id,slot+1)
                    self.assertEqual(m.marine_due,due)
                    self.assertEqual(m.next_creature is not None,due)
                    self.assertEqual(bool(m.marine_range()),due)
                    upcoming=m.marine_upcoming
                    before=m.marine.activations
                    finish_turn(m)
                    self.assertEqual(m.marine.activations,before+int(due))
                    self.assertEqual(m.last_marine is not None,due)
                    if not due:self.assertEqual(m.marine_upcoming.kind,upcoming.kind)
                self.assertEqual(m.round,r+1)
                self.assertEqual(m.ocean.current.round,r+1)
                self.assertEqual(m.tide.interval,4)
            self.assertEqual(m.marine.activations,4)

    def test_resolved_team_slot_not_redistributed(self):
        m=fixture(4,hazards=True)
        station=m.board.stations[0].coord
        for cid,s in tuple(m.crew.items()):
            if s.crew.team.id==3:m._crew[cid]=CrewState(s.crew,evacuated_at=station)
        for team in (1,2,4):
            self.assertEqual(m.active_team.id,team)
            finish_turn(m)
        self.assertEqual(m.round,2)
        self.assertEqual(m.marine.activations,1)

    def test_emergency_dispatch_requires_friendly_stranded_crew(self):
        for profile,cid,expected in ((FLEET_BASELINE,"T1-1",2),
                                     (FLEET_TUNED,"T2-1",2),
                                     (FLEET_TUNED,"T1-1",1)):
            m=fixture(fleet=profile)
            vid,origin,dest,target=water_route(m)
            swimmer(m,target,cid)
            start_maneuver(m)
            self.assertEqual(cost(m,vid,dest),expected)
            m._points=1
            if expected==1:
                self.assertEqual(m.perform(vid,dest).cost,1)
                self.assertEqual(m.points,0)
                self.assertEqual(m.location(vid),dest)
                self.assertTrue(m.can_command(vid))
            else:
                with self.assertRaises(ManeuverError):m.perform(vid,dest)
                self.assertEqual(m.location(vid),origin)
                self.assertEqual(m.points,1)

    def test_dispatch_not_discounted_when_already_adjacent(self):
        m=fixture()
        vid,origin,dest,target=water_route(m)
        swimmer(m,target,"T1-1")
        extra=next(h for h in origin.neighbors() if m.tide.is_water(h) and h!=dest
                   and h!=target and m.vessel_at(h) is None and m.crew_at(h) is None)
        swimmer(m,extra,"T1-2")
        start_maneuver(m)
        self.assertEqual(cost(m,vid,dest),2)

    def test_dispatch_surcharges_and_blocking_preserved(self):
        m=fixture();vid,_,dest,target=water_route(m);swimmer(m,target,"T1-1")
        start_maneuver(m)
        m._vessels[vid]=replace(m.vessels[vid],hull_strain=1)
        m.ocean._current=OceanEvent(1,EventKind.STORM,frozenset({dest}))
        self.assertEqual(cost(m,vid,dest),3)
        m._vessels[vid]=replace(m.vessels[vid],hull_strain=2)
        self.assertFalse(m.legal_actions(vid))
        m._vessels[vid]=replace(m.vessels[vid],hull_strain=0)
        m.ocean._current=OceanEvent(1,EventKind.DEBRIS,frozenset({dest}))
        self.assertNotIn(dest,{a.destination for a in m.legal_actions(vid)})

    def test_simulation_reports_fleet_and_hazard_counts(self):
        r=simulate(42,4,STANDARD,crew_balance=TUNED,fleet_balance=FLEET_TUNED,max_rounds=2)
        self.assertEqual(r.starting_vessels,6)
        self.assertEqual(r.fleet_balance,"tuned")
        self.assertLessEqual(r.marine_activations,4)
        self.assertEqual(sum(r.marine_effects.values()),r.marine_activations)
        self.assertEqual(VESSEL_CAPACITY,4)
        self.assertEqual(r.rescued+r.lost+r.unresolved,24)

    def test_disabled_hazards_and_classic(self):
        m=fixture(4)
        self.assertFalse(m.marine_due)
        self.assertIsNone(m.marine_upcoming)
        classic=fixture(4,structured_turns=False,hazards=True)
        self.assertFalse(classic.marine_due)
        self.assertFalse(classic.shared_vessels)
