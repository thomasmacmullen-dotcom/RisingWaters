"""Treasure sites, exclusive cargo, salvage windows and secured scoring."""
import unittest
from collections import Counter
from dataclasses import replace
from game.artifacts import ArtifactKind as Kind, generate_artifact_sites
from game.board import generate_board
from game.deployment import Deployment
from game.maneuver import Match, ActionKind, ManeuverError
from game.tide import Tide
from game.phases import TurnPhase
from test_phases import start_maneuver, finish_turn
from test_marine import crew_aboard, swimmer, adjacent_water, choose_next
from game.marine import CreatureKind


def fixture(**options):
    dep=Deployment(generate_board(2026),2)
    dep.auto_fill();dep.lock()
    return Match(dep,**{"ocean_events":False,"creatures":False,**options})


def on_land(m,cid,h):
    # Make a deterministic isolated fixture without sharing a land hex.
    existing=m.crew_at(h)
    if existing and existing.crew.id!=cid:
        spare=next(t.coord for t in m.board.land if m.crew_at(t.coord) is None and t.coord!=h and m.tide.is_land(t.coord))
        m._crew[existing.crew.id]=replace(existing,land=spare)
    m._crew[cid]=replace(m.crew[cid],land=h,water=None,vessel_id=None,flotation=None)
    m._discover_artifacts()  # Simulate arrival for the isolated cargo fixtures.


def site(m,kind=None):
    return next(h for h,s in m._artifacts.sites.items() if kind is None or s.artifact.kind is kind)


def flood_site(m,h):
    m.tide._integrity[h]=0;m.tide._flooded.add(h)
    m._artifacts.flood((h,),m.round)


class ArtifactTests(unittest.TestCase):
    def test_seeded_distribution_unique_and_elevation(self):
        for seed in (1,42,2026,2027,10101):
            b=generate_board(seed)
            a=generate_artifact_sites(b)
            self.assertEqual(a,generate_artifact_sites(b))
            self.assertEqual(len(a),12)
            self.assertEqual(len({s.artifact.id for s in a.values()}),12)
            self.assertTrue(all(b.tiles[h].is_land for h in a))
            self.assertEqual(Counter(s.artifact.kind for s in a.values()),{k:4 for k in Kind})
            for h,s in a.items():
                if s.artifact.kind is Kind.BRONZE_SEAL:self.assertEqual(b.tiles[h].elevation,1)
        self.assertNotEqual(generate_artifact_sites(generate_board(2026)),generate_artifact_sites(generate_board(42)))

    def test_legacy_disabled_and_independent_of_discoveries(self):
        for opts in ({"artifacts":False},{"structured_turns":False}):
            m=fixture(**opts);self.assertFalse(m.artifact_sites)
            with self.assertRaises(ManeuverError):m.recover_artifact("T1-1",m.location("T1-1"))
        self.assertEqual(len(fixture(discoveries=False)._artifacts.sites),12)
        self.assertEqual(len(fixture(rising_tide=False)._artifacts.sites),12)

    def test_dry_excavation_cost_and_exclusive_cargo(self):
        m=fixture();h=site(m);on_land(m,"T1-1",h)
        with self.assertRaises(ManeuverError):m.recover_artifact("T1-1",h)
        item=m.artifact_sites[h].artifact
        start_maneuver(m)
        self.assertIn(h,m.artifact_targets("T1-1"))
        m.recover_artifact("T1-1",h)
        self.assertEqual(m.points,3)
        self.assertEqual(m.artifact_cargo("T1-1"),(item,))
        self.assertNotIn(h,m.artifact_sites)
        self.assertEqual(m.score(m.teams[0]).artifact_points,0)
        self.assertEqual(m.score(m.teams[0]).carried_artifacts,1)
        with self.assertRaises(ManeuverError):m.recover_artifact("T1-1",h)
        self.assertEqual(m.points,3)

    def test_other_crew_and_range_rejected(self):
        m=fixture();h=site(m);on_land(m,"T2-1",h)
        start_maneuver(m)
        with self.assertRaises(ManeuverError):m.recover_artifact("T2-1",h)
        with self.assertRaises(ManeuverError):m.recover_artifact("T1-2",h)
        with self.assertRaises(ManeuverError):m.recover_artifact(next(iter(m.vessels)),h)
        self.assertIn(h,m.artifact_sites);self.assertEqual(m.points,4)

    def test_researcher_adjacent_and_capacity_two(self):
        m=fixture();h=site(m)
        neighbor=next(n for n in h.neighbors() if m.tide.is_land(n))
        on_land(m,"T1-4",neighbor);start_maneuver(m)
        self.assertIn(h,m.artifact_targets("T1-4"))
        m.recover_artifact("T1-4",h)
        h=site(m);on_land(m,"T1-4",h);m.recover_artifact("T1-4",h)
        self.assertEqual(m.artifact_capacity("T1-4"),2)
        self.assertEqual(len(m.artifact_cargo("T1-4")),2)
        h=site(m);on_land(m,"T1-4",h)
        with self.assertRaisesRegex(ManeuverError,"full"):m.recover_artifact("T1-4",h)
        self.assertIn(h,m.artifact_sites)
        self.assertEqual(m.points,2)

    def test_ordinary_capacity_one_and_legacy_researcher(self):
        for opts,cid in (({},"T1-1"),({"specializations":False},"T1-4")):
            m=fixture(**opts);h=site(m);on_land(m,cid,h);start_maneuver(m)
            m.recover_artifact(cid,h)
            self.assertEqual(m.artifact_capacity(cid),1)
            h=site(m);on_land(m,cid,h)
            with self.assertRaises(ManeuverError):m.recover_artifact(cid,h)

    def test_ap_zero(self):
        m=fixture();h=site(m);on_land(m,"T1-1",h);start_maneuver(m)
        m._points=0
        with self.assertRaisesRegex(ManeuverError,"1 AP"):m.recover_artifact("T1-1",h)
        self.assertIn(h,m.artifact_sites)

    def test_coastal_collapse_sets_float_window(self):
        m=fixture()
        h=next(h for h in m._artifacts.sites if h in m.tide.coastal_targets())
        m.tide._integrity[h]=1
        start_maneuver(m);m.advance_phase();m.collapse(h)
        self.assertTrue(m.artifact_sites[h].floating)
        self.assertEqual(m.artifact_sites[h].expires,2)
        m.advance_phase()
        finish_turn(m)
        self.assertEqual(m.round,2)
        self.assertIn(h,m.artifact_sites)
        finish_turn(m);finish_turn(m)
        self.assertNotIn(h,m.artifact_sites)
        self.assertIn(h,m.expired_artifacts)
        self.assertTrue(any(a.origin==h for a in m.last_expired_artifacts))

    def test_natural_flood_marks_site_and_does_not_reset_window(self):
        m=fixture()
        h=next(h for h in m._artifacts.sites if h in m.tide.coastal_targets())
        m.tide._integrity[h]=1;m.tide._rounds=2
        result=m._resolve_tide()
        self.assertIn(h,result.flood.submerged)
        self.assertEqual(m.artifact_sites[h].expires,2)
        m._artifacts.flood((h,),3)
        self.assertEqual(m.artifact_sites[h].expires,2)

    def test_floating_salvage_from_swimmer(self):
        m=fixture();h=site(m);flood_site(m,h)
        swimmer(m,h,"T1-1",reserve=2)
        start_maneuver(m);m.recover_artifact("T1-1",h)
        self.assertEqual(m.crew["T1-1"].flotation,2)
        self.assertEqual(len(m.artifact_cargo("T1-1")),1)

    def test_floating_researcher_range_two_and_boat_passenger(self):
        m=fixture();h=site(m);flood_site(m,h)
        water=next(t for t in m.board.tiles if t.distance(h)==2 and m.tide.is_water(t))
        v=next(iter(m.vessels.values()))
        m._vessels[v.id]=replace(v,coord=water)
        crew_aboard(m,v.id,"T1-4");crew_aboard(m,v.id,"T1-1")
        start_maneuver(m)
        self.assertNotIn(h,m.artifact_targets("T1-1"))
        self.assertNotIn(h,m.artifact_targets(v.id))
        self.assertIn(h,m.artifact_targets("T1-4"))
        m.recover_artifact("T1-4",h)
        self.assertEqual(len(m.artifact_cargo("T1-4")),1)

    def test_dry_researcher_cannot_excavate_while_swimming(self):
        m=fixture();h=next(h for h in m._artifacts.sites if m.tide.exposed(h))
        water=next(n for n in h.neighbors() if m.tide.is_water(n))
        swimmer(m,water,"T1-4")
        start_maneuver(m)
        self.assertNotIn(h,m.artifact_targets("T1-4"))

    def test_artifact_cargo_persists_through_actual_walk_and_board(self):
        m=fixture();h=site(m);on_land(m,"T1-1",h);start_maneuver(m)
        m.recover_artifact("T1-1",h);item=m.artifact_cargo("T1-1")
        move=next(a for a in m.legal_actions("T1-1") if a.kind is ActionKind.WALK)
        m.perform("T1-1",move.destination)
        self.assertEqual(m.artifact_cargo("T1-1"),item)
        # Place crew at a clear coastal landing and perform a real boarding action.
        v=next(iter(m.vessels.values()))
        coast=next(n for n in v.coord.neighbors() if m.tide.is_land(n))
        on_land(m,"T1-1",coast);m._points=4
        m.perform("T1-1",v.coord)
        self.assertEqual(m.crew["T1-1"].vessel_id,v.id)
        self.assertEqual(m.artifact_cargo("T1-1"),item)

    def test_actual_evacuation_banks_researcher_bonus_once(self):
        m=fixture();h=site(m,Kind.OBSERVATORY_RELIC);on_land(m,"T1-4",h)
        start_maneuver(m);m.recover_artifact("T1-4",h)
        self.assertEqual(m.artifact_value("T1-4"),5)
        self.assertEqual(m.score(m.teams[0]).total,0)
        station=m.board.stations[0].coord
        water=next(n for n in station.neighbors() if m.tide.is_water(n))
        swimmer(m,water,"T1-4")
        m.perform("T1-4",station)
        score=m.score(m.teams[0])
        self.assertEqual((score.base,score.artifact_points,score.secured_artifacts,score.total),(6,5,1,11))
        self.assertEqual(m.score(m.teams[0]),score)
        self.assertEqual(score.carried_artifacts,0)

    def test_lost_carrier_no_score_including_actual_tide_loss(self):
        m=fixture();h=site(m);on_land(m,"T1-1",h)
        start_maneuver(m);m.recover_artifact("T1-1",h)
        water=next(t for t in m.board.tiles if m.tide.is_water(t))
        swimmer(m,water,"T1-1",reserve=1)
        m._resolve_tide()
        self.assertTrue(m.crew["T1-1"].lost)
        score=m.score(m.teams[0])
        self.assertEqual((score.artifact_points,score.carried_artifacts,score.secured_artifacts),(0,0,0))
        self.assertNotIn(h,m.artifact_sites)

    def test_secured_artifact_changes_ranking_and_legacy_no_bonus(self):
        m=fixture(specializations=False)
        h=site(m,Kind.OBSERVATORY_RELIC);on_land(m,"T1-4",h)
        start_maneuver(m);m.recover_artifact("T1-4",h)
        station=m.board.stations[0].coord
        m._crew["T1-4"]=replace(m.crew["T1-4"],land=None,evacuated_at=station)
        m._crew["T2-4"]=replace(m.crew["T2-4"],land=None,evacuated_at=station)
        self.assertEqual(m.score(m.teams[0]).artifact_points,4)
        self.assertEqual(m.standings[0].score.team,m.teams[0])
        self.assertEqual(m.standings[0].score.total,10)

if __name__=="__main__":unittest.main()
