"""Shared helm, passenger independence, transfers, service, deliberate water entry."""
from dataclasses import replace
from random import Random
import unittest

from game.board import generate_board
from game.deployment import Deployment
from game.discoveries import Discovery, DiscoveryKind
from game.equipment import EquipmentKind as Gear
from game.maneuver import Match, ManeuverError, ActionKind, VESSEL_CAPACITY, FLOTATION_ROUNDS
from game.ocean import EventKind, OceanEvent
from game.phases import TurnPhase
from test_phases import start_maneuver, finish_turn, complete_round


def fixture(count=4, **options):
    dep=Deployment(generate_board(2026),count)
    dep.auto_fill();dep.lock()
    return Match(dep,**{"specializations":False,"ocean_events":False,"creatures":False,"discoveries":False,**options})


def aboard(m, vid, *ids):
    for cid in ids:
        m._crew[cid]=replace(m.crew[cid],land=None,vessel_id=vid)


def adjacent_boats(m):
    a,b=list(m.vessels.values())[:2]
    occupied={v.coord for v in m.vessels.values()} | m.marine.positions
    origin,dest=next((h,n) for h in sorted(m.board.tiles) if m.tide.is_water(h)
                     and h not in occupied for n in sorted(h.neighbors())
                     if m.tide.is_water(n) and n not in occupied and any(
                         m.tide.is_water(w) and w not in occupied and w!=h for w in n.neighbors()))
    m._vessels[a.id]=replace(a,coord=origin,facing=dest)
    m._vessels[b.id]=replace(b,coord=dest,facing=origin)
    return a.id,b.id


def available_water(m, vid):
    return next(h for h in sorted(m.location(vid).neighbors()) if m.tide.is_water(h)
                and m.vessel_at(h) is None and m.crew_at(h) is None and not m._water_entry_blocked(h))


class SharedVesselTests(unittest.TestCase):
    def test_empty_vessels_remain_neutral(self):
        m=fixture()
        vid=next(iter(m.vessels))
        self.assertEqual(m.helm_teams(vid),())
        self.assertEqual(dict(m.passenger_counts(vid)),{})
        for _ in range(len(m.teams)):
            start_maneuver(m)
            self.assertTrue(m.can_command(vid))
            self.assertTrue(all(a.kind is ActionKind.DISPATCH and a.cost==2 for a in m.legal_actions(vid)))
            finish_turn(m)

    def test_plurality_four_passengers_two_one_one(self):
        m=fixture()
        vid=next(iter(m.vessels))
        aboard(m,vid,"T1-1","T1-2","T2-1","T3-1")
        self.assertEqual(m.helm_teams(vid),(m.teams[0],))
        self.assertEqual(dict(m.passenger_counts(vid)),{m.teams[0]:2,m.teams[1]:1,m.teams[2]:1})
        with self.assertRaises(TypeError):m.passenger_counts(vid)[m.teams[0]]=3
        start_maneuver(m)
        self.assertTrue(m.legal_actions(vid))
        finish_turn(m)
        start_maneuver(m)
        self.assertFalse(m.can_command(vid))
        self.assertTrue(m.can_service(vid))
        self.assertEqual(m.actors_at(m.location(vid)),("T2-1",vid))
        self.assertFalse(m.legal_actions(vid))
        with self.assertRaises(ManeuverError):m.perform(vid,available_water(m,vid))
        self.assertEqual(m.points,4)

    def test_ties_allow_only_top_represented_teams(self):
        for occupants in (("T1-1","T2-1"),("T1-1","T1-2","T2-1","T2-2"),
                          ("T1-1","T2-1","T3-1","T4-1")):
            m=fixture()
            vid=next(iter(m.vessels))
            aboard(m,vid,*occupants)
            expected=tuple(t for t in m.teams if any(c.startswith(f"T{t.id}-") for c in occupants))
            self.assertEqual(m.helm_teams(vid),expected)
            for team in m.teams:
                start_maneuver(m)
                self.assertEqual(m.can_command(vid),team in expected)
                self.assertEqual(m.can_service(vid),team in expected)
                if team not in expected:self.assertFalse(m.actors_at(m.location(vid)))
                finish_turn(m)

    def test_boarding_recomputes_helm_immediately(self):
        m=fixture()
        vid=next(iter(m.vessels))
        shore=next(h for h in sorted(m.location(vid).neighbors()) if m.tide.is_land(h) and m.crew_at(h) is None)
        m._crew["T1-1"]=replace(m.crew["T1-1"],land=shore)
        aboard(m,vid,"T2-1")
        self.assertEqual(m.helm_teams(vid),(m.teams[1],))
        start_maneuver(m)
        m.perform("T1-1",m.location(vid))
        self.assertEqual(m.helm_teams(vid),(m.teams[0],m.teams[1]))
        self.assertTrue(m.can_command(vid))
        self.assertEqual(m.points,3)

    def test_disembarking_breaks_tied_helm(self):
        m=fixture()
        vid=next(iter(m.vessels))
        aboard(m,vid,"T1-1","T2-1")
        shore=next(h for h in m.location(vid).neighbors() if m.tide.is_land(h) and m.crew_at(h) is None)
        start_maneuver(m)
        self.assertTrue(m.can_command(vid))
        self.assertEqual(m.perform("T1-1",shore).kind,ActionKind.DISEMBARK)
        self.assertEqual(m.helm_teams(vid),(m.teams[1],))
        self.assertFalse(m.can_command(vid))
        self.assertEqual(m.crew["T1-1"].land,shore)

    def test_transfers_recompute_both_rosters_even_for_minority(self):
        m=fixture()
        a,b=adjacent_boats(m)
        aboard(m,a,"T1-1","T2-1","T2-2")
        aboard(m,b,"T3-1")
        start_maneuver(m)
        self.assertFalse(m.can_command(a))
        self.assertFalse(m.can_command(b))
        action=m.perform("T1-1",m.location(b))
        self.assertIs(action.kind,ActionKind.TRANSFER)
        self.assertEqual(action.cost,1)
        self.assertEqual(m.helm_teams(a),(m.teams[1],))
        self.assertEqual(m.helm_teams(b),(m.teams[0],m.teams[2]))
        self.assertTrue(m.can_command(b))
        self.assertEqual(m.points,3)

    def test_transfer_from_tie_breaks_source_and_empty_destination(self):
        m=fixture()
        a,b=adjacent_boats(m)
        aboard(m,a,"T1-1","T2-1")
        start_maneuver(m)
        self.assertEqual(m.helm_teams(a),m.teams[:2])
        m.perform("T1-1",m.location(b))
        self.assertEqual(m.helm_teams(a),(m.teams[1],))
        self.assertEqual(m.helm_teams(b),(m.teams[0],))
        self.assertFalse(m.can_command(a))

    def test_transfer_from_disabled_boat_preserves_gear_and_hull(self):
        m=fixture()
        a,b=adjacent_boats(m)
        aboard(m,a,"T1-1")
        m._vessels[a]=replace(m.vessels[a],hull_strain=2)
        start_maneuver(m)
        m.use_equipment(Gear.JACKET,"T1-1")
        m.perform("T1-1",m.location(b))
        self.assertEqual(m.crew["T1-1"].vessel_id,b)
        self.assertIn(Gear.JACKET,m.equipment_status("T1-1"))
        self.assertEqual(m.vessels[a].hull_strain,2)
        self.assertEqual(m.helm_teams(a),())
        self.assertEqual(m.points,2)

    def test_full_destination_and_invalid_phase_actor_ap_rejected(self):
        m=fixture()
        a,b=adjacent_boats(m)
        aboard(m,a,"T1-1","T2-1")
        aboard(m,b,"T3-1","T3-2","T4-1","T4-2")
        with self.assertRaises(ManeuverError):m.perform("T1-1",m.location(b))
        start_maneuver(m)
        self.assertFalse(any(x.destination==m.location(b) for x in m.legal_actions("T1-1")))
        with self.assertRaises(ManeuverError):m.perform("T1-1",m.location(b))
        with self.assertRaises(ManeuverError):m.perform("T2-1",available_water(m,a))
        self.assertEqual(m.points,4)
        self.assertEqual(len(m.passengers(b)),VESSEL_CAPACITY)
        m._points=0
        with self.assertRaises(ManeuverError):m.perform("T1-1",available_water(m,a))
        self.assertEqual(m.crew["T1-1"].vessel_id,a)

    def test_abandonment_grants_flotation_consumes_jacket_and_removes_helm(self):
        m=fixture(count=2)
        a,b=adjacent_boats(m)
        aboard(m,a,"T1-1","T2-1")
        start_maneuver(m)
        m.use_equipment(Gear.JACKET,"T1-1")
        dest=available_water(m,a)
        result=m.perform("T1-1",dest)
        self.assertIs(result.kind,ActionKind.ABANDON)
        self.assertEqual(result.cost,1)
        self.assertEqual(m.crew["T1-1"].water,dest)
        self.assertEqual(m.crew["T1-1"].flotation,FLOTATION_ROUNDS+1)
        self.assertNotIn(Gear.JACKET,m.equipment_status("T1-1"))
        self.assertEqual(m.helm_teams(a),(m.teams[1],))
        self.assertEqual(m.points,2)
        finish_turn(m);finish_turn(m)
        self.assertEqual(m.crew["T1-1"].flotation,3)
        complete_round(m)
        self.assertEqual(m.crew["T1-1"].flotation,2)

    def test_abandonment_to_vacant_water_only(self):
        m=fixture()
        a,b=adjacent_boats(m)
        aboard(m,a,"T1-1")
        start_maneuver(m)
        clear=available_water(m,a)
        m._wreckage[clear]=99
        self.assertNotIn(clear,[x.destination for x in m.legal_actions("T1-1")])
        del m._wreckage[clear]
        m.ocean._current=OceanEvent(1,EventKind.DEBRIS,frozenset({clear}))
        self.assertNotIn(clear,[x.destination for x in m.legal_actions("T1-1")])
        m.ocean._current=OceanEvent(1,EventKind.CALM,frozenset())
        m._crew["T3-1"]=replace(m.crew["T3-1"],land=None,water=clear,flotation=2)
        self.assertNotIn(clear,[x.destination for x in m.legal_actions("T1-1")])
        self.assertEqual(next(x.kind for x in m.legal_actions("T1-1") if x.destination==m.location(b)),ActionKind.TRANSFER)

    def test_abandonment_respects_creature_positions(self):
        m=fixture(creatures=True)
        vid=next(iter(m.vessels))
        aboard(m,vid,"T1-1")
        dest=available_water(m,vid)
        c=m.next_creature
        m.marine._creatures[c.id]=replace(c,coord=dest)
        start_maneuver(m)
        self.assertNotIn(dest,[a.destination for a in m.legal_actions("T1-1")])

    def test_minority_may_repair_recover_and_use_gear_not_sail(self):
        m=fixture(discoveries=True,ocean_events=True)
        a,b=adjacent_boats(m)
        aboard(m,a,"T1-1","T2-1","T2-2")
        m._vessels[a]=replace(m.vessels[a],hull_strain=1)
        m.ocean._current=OceanEvent(1,EventKind.STORM,frozenset(m.location(a).neighbors()))
        start_maneuver(m)
        self.assertFalse(m.can_command(a))
        self.assertTrue(m.can_service(a))
        m.repair(a)
        self.assertEqual(m.vessels[a].hull_strain,0)
        m.use_equipment(Gear.STORM_KIT,a)
        self.assertIn(Gear.STORM_KIT,m.equipment_status(a))
        h=available_water(m,a)
        m._pickups[h]=Discovery(DiscoveryKind.CACHE,Gear.JACKET)
        m.recover(a,h)
        self.assertEqual(m.inventory()[Gear.JACKET],2)
        self.assertEqual(m.points,1)
        self.assertFalse(m.legal_actions(a))

    def test_rival_only_boat_does_not_allow_service_or_gear(self):
        m=fixture(ocean_events=True,discoveries=True)
        a,b=adjacent_boats(m)
        aboard(m,a,"T2-1")
        m._vessels[a]=replace(m.vessels[a],hull_strain=1)
        m.ocean._current=OceanEvent(1,EventKind.STORM,frozenset())
        h=available_water(m,a)
        m._pickups[h]=Discovery(DiscoveryKind.CACHE,Gear.JACKET)
        start_maneuver(m)
        self.assertFalse(m.can_service(a))
        for operation in (lambda:m.repair(a),lambda:m.use_equipment(Gear.STORM_KIT,a),lambda:m.recover(a,h)):
            with self.assertRaises(ManeuverError):operation()
        self.assertEqual(m.points,4)
        self.assertEqual(m.vessels[a].hull_strain,1)

    def test_evacuation_changes_helm_without_permission(self):
        m=fixture()
        a=next(iter(m.vessels))
        station=m.board.stations[0].coord
        location=next(h for h in station.neighbors() if m.tide.is_water(h) and m.vessel_at(h) is None)
        m._vessels[a]=replace(m.vessels[a],coord=location)
        aboard(m,a,"T1-1","T2-1","T2-2")
        start_maneuver(m)
        self.assertFalse(m.can_command(a))
        result=m.perform("T1-1",station)
        self.assertIs(result.kind,ActionKind.EVACUATE)
        self.assertTrue(m.crew["T1-1"].rescued)
        self.assertEqual(m.score(m.teams[0]).total,3)
        self.assertFalse(m.can_service(a))

    def test_legacy_rules_keep_open_helm_and_previous_actions(self):
        for options in ({"shared_vessels":False},{"structured_turns":False}):
            m=fixture(**options)
            a,b=adjacent_boats(m)
            aboard(m,a,"T1-1","T2-1","T2-2")
            if m.phase is TurnPhase.PREPARATION:start_maneuver(m)
            self.assertTrue(m.can_command(a))
            self.assertFalse(any(act.kind in (ActionKind.TRANSFER,ActionKind.ABANDON)
                                 for act in m.legal_actions("T1-1")))

    def test_all_passengers_follow_authorized_sailing(self):
        m=fixture()
        a,b=adjacent_boats(m)
        aboard(m,a,"T1-1","T1-2","T2-1")
        start_maneuver(m)
        dest=available_water(m,a)
        m.perform(a,dest)
        self.assertEqual(m.points,3)
        self.assertTrue(all(m.location(cid)==dest for cid in ("T1-1","T1-2","T2-1")))
        self.assertEqual(m.helm_teams(a),(m.teams[0],))

    def test_mixed_play_keeps_unique_occupancy_and_dynamic_helm(self):
        for seed,count in ((42,2),(2026,3),(123,4)):
            dep=Deployment(generate_board(seed),count);dep.auto_fill();dep.lock()
            m=Match(dep)
            rng=Random(seed)
            for _ in range(count*12):
                if m.finished:break
                start_maneuver(m)
                for _ in range(4):
                    actions=[a for aid in (*m.crew,*m.vessels) for a in m.legal_actions(aid)]
                    if not actions:break
                    a=rng.choice(actions);m.perform(a.actor_id,a.destination)
                    if m.finished:break
                if not m.finished:finish_turn(m)
                for v in m.vessels.values():
                    counts=m.passenger_counts(v.id)
                    self.assertLessEqual(sum(counts.values()),VESSEL_CAPACITY)
                    expected=tuple(t for t,n in counts.items() if n==max(counts.values())) if counts else ()
                    self.assertEqual(m.helm_teams(v.id),expected)
                occ=[v.coord for v in m.vessels.values()]+[c.coord for c in m.creatures.values()]
                occ.extend(c.water for c in m.crew.values() if c.water is not None)
                self.assertEqual(len(occ),len(set(occ)))
                self.assertTrue(all(m.tide.is_water(h) for h in occ))

if __name__ == "__main__":
    unittest.main()
