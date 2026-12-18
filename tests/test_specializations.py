"""Crew-role rules, private surveys, repair and explicit water entry."""
import unittest
from dataclasses import replace
from game.board import generate_board
from game.deployment import Deployment
from game.discoveries import Discovery, DiscoveryKind
from game.equipment import EquipmentKind as Gear, MAX_FLOTATION
from game.maneuver import ActionKind, Match, ManeuverError, FLOTATION_ROUNDS
from game.tactics import TacticKind
from test_phases import start_maneuver, finish_turn
from test_marine import crew_aboard, swimmer


def fixture(**options):
    d=Deployment(generate_board(2026),2)
    d.auto_fill();d.lock()
    return Match(d,**{"ocean_events":False,"creatures":False,**options})


def move_to_land(m,cid,h):
    m._crew[cid]=replace(m.crew[cid],land=h,water=None,flotation=None,vessel_id=None)


def clear_land_pair(m,*,uphill=False,damaged=False):
    for t in m.board.land:
        if m.crew_at(t.coord):continue
        for tile in m.board.neighbors(t.coord):
            if not m.tide.is_land(tile.coord) or m.crew_at(tile.coord):continue
            if uphill and tile.elevation<=t.elevation:continue
            if damaged and tile.stability<2:continue
            return t.coord,tile.coord
    raise AssertionError("No clear land pair")


def clear_coast(m):
    for tile in m.board.land:
        if m.crew_at(tile.coord):continue
        for h in tile.coord.neighbors():
            if m.tide.is_water(h) and m.vessel_at(h) is None and m.crew_at(h) is None and not m._water_entry_blocked(h):
                return tile.coord,h
    raise AssertionError("No clear coast")


class SpecializationTests(unittest.TestCase):
    def test_scout_uphill_cost(self):
        for cid,cost in (("T1-1",1),("T1-2",2)):
            m=fixture();origin,h=clear_land_pair(m,uphill=True)
            move_to_land(m,cid,origin);start_maneuver(m)
            a=m.perform(cid,h)
            self.assertEqual((a.kind,a.cost,m.points),(ActionKind.WALK,cost,4-cost))

    def test_scout_discount_does_not_consume_route_on_uphill(self):
        m=fixture();origin,h=clear_land_pair(m,uphill=True)
        move_to_land(m,"T1-1",origin)
        m._tactics[m.active_team][TacticKind.ROUTE]=1
        m.play_tactic(TacticKind.ROUTE,origin);start_maneuver(m)
        result=m.perform("T1-1",h)
        self.assertFalse(result.discount)
        self.assertEqual(m.route_target,"T1-1")

    def test_survey_private_persistent_and_nonconsuming(self):
        m=fixture();origin,h=clear_land_pair(m)
        move_to_land(m,"T1-1",origin)
        expected=m._deck.peek(h)
        self.assertIsNone(m.surveyed_discovery(h))
        start_maneuver(m)
        m.use_specialty("T1-1",h)
        self.assertEqual(m.points,3)
        self.assertEqual(m.surveyed_discovery(h),expected)
        self.assertEqual(m._deck.peek(h),expected)
        self.assertNotIn(h,m.discovery_history)
        self.assertNotIn(h,m.specialty_targets("T1-1"))
        finish_turn(m)
        self.assertIsNone(m.surveyed_discovery(h))
        finish_turn(m)
        if m.tide.is_land(h):self.assertEqual(m.surveyed_discovery(h),expected)

    def test_survey_invalid_no_ap_and_wrong_phase(self):
        m=fixture();origin,h=clear_land_pair(m)
        move_to_land(m,"T1-1",origin)
        with self.assertRaises(ManeuverError):m.use_specialty("T1-1",h)
        start_maneuver(m)
        far=next(t.coord for t in m.board.land if t.coord.distance(origin)>1)
        for cid,target in (("T2-1",h),("T1-1",far),("T1-4",h)):
            with self.assertRaises(ManeuverError):m.use_specialty(cid,target)
        self.assertEqual(m.points,4)
        self.assertIsNone(m.surveyed_discovery(h))
        m._points=0
        with self.assertRaises(ManeuverError):m.use_specialty("T1-1",h)

    def test_survey_discovery_not_changed_when_submerged(self):
        m=fixture()
        h=next(h for h in m.tide.coastal_targets() if m.tide.integrity[h]==1)
        origin=next(n for n in h.neighbors() if m.tide.is_land(n) and m.crew_at(n) is None)
        move_to_land(m,"T1-1",origin)
        expected=m._deck.peek(h)
        start_maneuver(m);m.use_specialty("T1-1",h)
        finish_turn(m,h)
        self.assertEqual(m.discovery_history[h].discovery,expected)
        self.assertIsNone(m.surveyed_discovery(h))

    def test_survey_disabled_without_discoveries(self):
        m=fixture(discoveries=False);start_maneuver(m)
        self.assertFalse(m.specialty_targets("T1-1"))

    def test_reinforce_integrity_cap_and_cost(self):
        m=fixture();origin,h=clear_land_pair(m,damaged=True)
        move_to_land(m,"T1-2",origin)
        start_maneuver(m)
        self.assertNotIn(h,m.specialty_targets("T1-2"))
        max_integrity=m.tide.integrity[h]
        m.tide._integrity[h]-=1
        self.assertIn(h,m.specialty_targets("T1-2"))
        m.use_specialty("T1-2",h)
        self.assertEqual(m.tide.integrity[h],max_integrity)
        self.assertEqual(m.points,3)
        self.assertNotIn(h,m.specialty_targets("T1-2"))
        with self.assertRaises(ManeuverError):m.use_specialty("T1-2",h)
        self.assertEqual(m.points,3)

    def test_reinforce_never_restores_flooded_land(self):
        m=fixture();origin,h=clear_land_pair(m,damaged=True)
        move_to_land(m,"T1-2",origin)
        m.tide._integrity[h]=0;m.tide._flooded.add(h)
        start_maneuver(m)
        with self.assertRaises(ManeuverError):m.use_specialty("T1-2",h)
        self.assertTrue(m.tide.is_water(h))

    def test_repair_free_once_and_paid_then_resets(self):
        m=fixture();v=next(iter(m.vessels.values()))
        crew_aboard(m,v.id,"T1-2")
        m._vessels[v.id]=replace(v,hull_strain=2)
        start_maneuver(m)
        self.assertEqual(m.repair_cost(v.id),0)
        m.repair(v.id)
        self.assertEqual(m.points,4)
        self.assertEqual(m.repair_cost(v.id),1)
        m.repair(v.id)
        self.assertEqual(m.points,3)
        self.assertEqual(m.vessels[v.id].hull_strain,0)
        finish_turn(m);finish_turn(m)
        self.assertEqual(m.repair_cost(v.id),0)

    def test_free_repair_at_zero_ap_with_minority_helm(self):
        m=fixture();v=next(iter(m.vessels.values()))
        for cid in ("T1-2","T2-1","T2-2"):crew_aboard(m,v.id,cid)
        m._vessels[v.id]=replace(v,hull_strain=2)
        self.assertFalse(m.can_command(v.id))
        start_maneuver(m);m._points=0
        m.repair(v.id)
        self.assertEqual(m.vessels[v.id].hull_strain,1)
        with self.assertRaises(ManeuverError):m.repair(v.id)

    def test_rival_engineer_does_not_discount_repair(self):
        m=fixture();v=next(iter(m.vessels.values()))
        for cid in ("T1-1","T2-2"):crew_aboard(m,v.id,cid)
        m._vessels[v.id]=replace(v,hull_strain=1)
        start_maneuver(m)
        self.assertEqual(m.repair_cost(v.id),1)
        m.repair(v.id);self.assertEqual(m.points,3)

    def test_medic_water_entry_bonus_and_jacket_cap(self):
        for jacket,expected in ((False,3),(True,4)):
            m=fixture();origin,h=clear_coast(m);move_to_land(m,"T1-3",origin)
            start_maneuver(m)
            if jacket:m.use_equipment(Gear.JACKET,"T1-3")
            a=m.perform("T1-3",h)
            self.assertEqual((a.kind,a.cost),(ActionKind.ENTER_WATER,2))
            self.assertEqual(m.crew["T1-3"].flotation,expected)
            self.assertIn("T1-3",m._coastal_grace)

    def test_medical_aid_adjacent_friendly_and_cap(self):
        m=fixture();origin,h=clear_coast(m)
        move_to_land(m,"T1-3",origin);swimmer(m,h,"T1-1",reserve=MAX_FLOTATION-1)
        start_maneuver(m)
        self.assertIn(h,m.specialty_targets("T1-3"))
        m.use_specialty("T1-3",h)
        self.assertEqual(m.crew["T1-1"].flotation,MAX_FLOTATION)
        self.assertEqual(m.points,3)
        with self.assertRaises(ManeuverError):m.use_specialty("T1-3",h)
        self.assertEqual(m.points,3)

    def test_medical_aid_rival_and_self_rejected(self):
        m=fixture();origin,h=clear_coast(m)
        move_to_land(m,"T1-3",origin);swimmer(m,h,"T2-1",reserve=1)
        start_maneuver(m)
        self.assertNotIn(h,m.specialty_targets("T1-3"))
        with self.assertRaises(ManeuverError):m.use_specialty("T1-3",h)
        self.assertEqual(m.crew["T2-1"].flotation,1)
        self.assertEqual(m.points,4)

    def test_researcher_two_hex_range(self):
        m=fixture();origin,h=clear_coast(m);move_to_land(m,"T1-4",origin)
        far=next(t for t in m.board.tiles if t.distance(origin)==2 and m.tide.is_water(t))
        m._pickups[far]=Discovery(DiscoveryKind.CACHE,gear=Gear.JACKET)
        start_maneuver(m)
        self.assertEqual(m.recovery_range("T1-4"),2)
        self.assertIn(far,m.recoverable("T1-4"))
        m.recover("T1-4",far)
        self.assertEqual(m.points,3)
        self.assertEqual(m.inventory()[Gear.JACKET],2)

    def test_researcher_boat_vs_passenger_range(self):
        m=fixture();v=next(iter(m.vessels.values()))
        crew_aboard(m,v.id,"T1-4")
        h=next(h for h in m.board.tiles if h.distance(v.coord)==2 and m.tide.is_water(h))
        m._pickups[h]=Discovery(DiscoveryKind.CACHE,gear=Gear.JACKET)
        start_maneuver(m)
        self.assertNotIn(h,m.recoverable(v.id))
        self.assertIn(h,m.recoverable("T1-4"))

    def test_nonresearcher_range_stays_one_and_researcher_max_two(self):
        m=fixture();origin,_=clear_coast(m)
        move_to_land(m,"T1-2",origin)
        h=next(t for t in m.board.tiles if t.distance(origin)==2 and m.tide.is_water(t))
        m._pickups[h]=Discovery(DiscoveryKind.CACHE,gear=Gear.JACKET)
        start_maneuver(m)
        self.assertNotIn(h,m.recoverable("T1-2"))
        move_to_land(m,"T1-2",next(t.coord for t in m.board.land if m.crew_at(t.coord) is None))
        move_to_land(m,"T1-4",origin)
        far=next(t for t in m.board.tiles if t.distance(origin)==3 and m.tide.is_water(t))
        m._pickups[far]=Discovery(DiscoveryKind.CACHE,gear=Gear.JACKET)
        self.assertNotIn(far,m.recoverable("T1-4"))

    def test_water_entry_occupancy_and_cost(self):
        m=fixture();origin,h=clear_coast(m);move_to_land(m,"T1-1",origin)
        start_maneuver(m)
        self.assertTrue(any(a.kind is ActionKind.ENTER_WATER and a.destination==h for a in m.legal_actions("T1-1")))
        m._wreckage[h]=2
        self.assertFalse(any(a.destination==h for a in m.legal_actions("T1-1")))
        del m._wreckage[h]
        m._points=1
        with self.assertRaises(ManeuverError):m.perform("T1-1",h)
        self.assertEqual(m.location("T1-1"),origin)

    def test_legacy_and_classic_disable_roles_and_water_entry(self):
        for options in ({"specializations":False},{"structured_turns":False}):
            m=fixture(**options);origin,h=clear_coast(m);move_to_land(m,"T1-1",origin)
            self.assertFalse(m.specializations_enabled)
            if m.structured_turns:start_maneuver(m)
            self.assertNotIn(h,[a.destination for a in m.legal_actions("T1-1")])
            self.assertFalse(m.specialty_targets("T1-1"))

if __name__=="__main__":unittest.main()
