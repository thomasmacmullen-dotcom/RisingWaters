"""Targeted profile checks, public pricing and permanent treasure accounting."""
import unittest
from game.balance import BASELINE, TUNED, STANDARD
from game.artifacts import ArtifactKind as Kind
from game.scoring import max_rescue_score
from game.playtest import simulate
from game.maneuver import ManeuverError
from test_artifacts import fixture, site, on_land
from test_phases import start_maneuver
from test_specializations import clear_coast, move_to_land
from test_marine import swimmer
from test_treasure_expeditions import berth


class CrewBalanceTests(unittest.TestCase):
    def test_independent_profiles_and_maximum(self):
        for balance, maximum in ((BASELINE,36),(TUNED,38)):
            m=fixture(crew_balance=balance,pace=STANDARD)
            self.assertEqual(m.points,5)
            self.assertEqual(m.tide.interval,4)
            self.assertEqual(max_rescue_score(balance),maximum)
            self.assertEqual(m.artifact_capacity("T1-4"),2)
        self.assertEqual(fixture(crew_balance=TUNED,structured_turns=False).crew_balance,BASELINE)

    def test_public_prices_and_specialization_toggle(self):
        m=fixture(crew_balance=TUNED)
        self.assertEqual([m.artifact_point_value(k) for k in Kind],[2,3,5])
        self.assertEqual([m.artifact_point_value(k,"T1-4") for k in Kind],[2,3,5])
        old=fixture(crew_balance=BASELINE)
        self.assertEqual([old.artifact_point_value(k,"T1-4") for k in Kind],[3,4,5])
        disabled=fixture(crew_balance=BASELINE,specializations=False)
        self.assertEqual(disabled.artifact_point_value(Kind.OBSERVATORY_RELIC,"T1-4"),4)

    def test_deposit_then_evacuate_tuned_researcher(self):
        m=fixture(crew_balance=TUNED,pace=STANDARD)
        cid="T1-4";start_maneuver(m)
        for kind in (Kind.OBSERVATORY_RELIC,Kind.BRONZE_SEAL):
            h=site(m,kind);on_land(m,cid,h);m.recover_artifact(cid,h)
        self.assertEqual(m.artifact_value(cid),7)
        station,_=berth(m,cid)
        m.deposit_artifacts(cid,station)
        self.assertEqual(m.score(m.teams[0]).total,7)
        self.assertEqual(len(m.artifact_secured(cid)),2)
        m.perform(cid,station)
        score=m.score(m.teams[0])
        self.assertEqual((score.base,score.artifact_points,score.total),(5,7,12))
        self.assertEqual(len(m.artifact_secured(cid)),2)

    def test_scout_rescue_and_medical_aid_cap(self):
        for reserve,expected in ((1,3),(2,4),(3,4)):
            m=fixture(crew_balance=TUNED)
            origin,h=clear_coast(m);move_to_land(m,"T1-3",origin)
            swimmer(m,h,"T1-1",reserve=reserve)
            start_maneuver(m);m.use_specialty("T1-3",h)
            self.assertEqual(m.crew["T1-1"].flotation,expected)
            self.assertEqual(m.points,3)
            if expected==4:
                with self.assertRaises(ManeuverError):m.use_specialty("T1-3",h)
            station,_=berth(m,"T1-1",False)
            m.perform("T1-1",station)
            self.assertEqual(m.score(m.teams[0]).base,4)

    def test_mixed_script_and_role_telemetry_reconcile(self):
        r=simulate(42,2,STANDARD,strategy="mixed",crew_balance=TUNED,max_rounds=2)
        self.assertEqual(r.crew_balance,"tuned")
        self.assertEqual({s["strategy"] for s in r.team_scores},{"treasure","rescue"})
        self.assertEqual(sum(v["deployed"] for v in r.roles.values()),12)
        self.assertEqual(sum(v["rescued"] for v in r.roles.values()),r.rescued)
        self.assertEqual(sum(v["lost"] for v in r.roles.values()),r.lost)
        self.assertEqual(sum(v["artifact_points"] for v in r.roles.values()),r.artifact_points)
        self.assertEqual(sum(v["secured_artifacts"] for v in r.roles.values()),r.secured_artifacts)
