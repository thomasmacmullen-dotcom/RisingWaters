"""Great Surge fairness, terminal cleanup, scoring and legacy modes."""
import unittest
from dataclasses import replace
from math import ceil

from game.artifacts import generate_artifact_sites
from game.board import generate_board, Terrain
from game.catastrophe import GreatSurge, SurgeStage
from game.deployment import Deployment
from game.maneuver import Match, CrewState, ManeuverError
from game.phases import TurnPhase
from test_phases import finish_turn, start_maneuver
from test_treasure_expeditions import collect, berth


def fixture(players=2, seed=2026, **opts):
    d=Deployment(generate_board(seed),players);d.auto_fill();d.lock()
    return Match(d,**{"ocean_events":False,"creatures":False,**opts})


def prepare_threshold(m):
    """Start just below the private trigger with one real coastal collapse available."""
    count=ceil(m.surge._threshold*len(m.board.land)/100)-1
    target=next(h for h in m.tide.coastal_targets() if m.crew_at(h) is None)
    free=[t.coord for t in m.board.land if m.crew_at(t.coord) is None and t.coord!=target]
    assert len(free)>=count
    flooded=free[:count]
    for h in flooded:m.tide._integrity[h]=0
    m.tide._flooded.update(flooded)
    m._artifacts.flood(flooded,m.round)
    m.tide._integrity[target]=1
    return target


class CatastropheTests(unittest.TestCase):
    def test_seeded_hidden_range_and_risk_stages(self):
        choices={GreatSurge(seed,100)._threshold for seed in range(50)}
        self.assertTrue(all(45<=x<=60 for x in choices))
        self.assertGreater(len(choices),5)
        a=GreatSurge(2026,100);b=GreatSurge(2026,100)
        self.assertEqual(a._threshold,b._threshold)
        self.assertIs(a.stage(range(34),1),SurgeStage.STABLE)
        self.assertIs(a.stage(range(35),1),SurgeStage.UNSTABLE)
        if a._threshold>45:self.assertIs(a.stage(range(45),1),SurgeStage.CRITICAL)
        a.observe(range(a._threshold-1),1)
        self.assertIsNone(a.final_round)
        a.observe(range(a._threshold),1)
        self.assertIs(a.stage(range(a._threshold),1),SurgeStage.WARNING)
        self.assertEqual(a.final_round,2)
        a.observe(range(99),2)
        self.assertEqual(a.final_round,2)
        self.assertIs(a.stage(range(99),2),SurgeStage.FINAL_ROUND)

    def test_mid_round_collapse_gives_every_team_final_turn(self):
        for n in (2,3,4):
            m=fixture(n);target=prepare_threshold(m)
            start_maneuver(m);m.advance_phase();m.collapse(target)
            self.assertIs(m.surge_stage,SurgeStage.WARNING)
            self.assertEqual(m.surge.final_round,2)
            finish_turn(m)
            # Remaining teams retain their ordinary turn in the trigger round.
            while m.round==1:finish_turn(m)
            seen=[]
            while not m.finished:
                self.assertEqual(m.round,2)
                self.assertIs(m.surge_stage,SurgeStage.FINAL_ROUND)
                seen.append(m.active_team)
                finish_turn(m)
            self.assertEqual(tuple(seen),m.teams)
            self.assertIs(m.surge_stage,SurgeStage.STRUCK)
            self.assertEqual(m.last_surge.round,2)
            self.assertEqual(m.round,3)
            self.assertEqual(m.tide.completed_rounds,2)

    def test_trigger_on_last_team_still_gives_complete_round(self):
        m=fixture(3)
        finish_turn(m);finish_turn(m)
        target=prepare_threshold(m)
        self.assertEqual(m.active_team,m.teams[2])
        finish_turn(m,target)
        self.assertIs(m.surge_stage,SurgeStage.FINAL_ROUND)
        self.assertEqual(m.active_team,m.teams[0])
        for i in range(3):
            self.assertEqual(m.active_team,m.teams[i])
            finish_turn(m)
        self.assertTrue(m.finished)

    def test_natural_flood_triggers_full_next_round(self):
        m=fixture()
        target=prepare_threshold(m)
        # Natural tide at R3 submerges the prepared exposed lowland.
        m._round=3;m.tide._rounds=2
        m.ocean.advance();m.ocean.advance()
        # Use high-integrity different coastal choices without further floods.
        for _ in range(2):
            choices=[h for h in m.tide.coastal_targets() if m.tide.integrity[h]>1 and h!=target]
            finish_turn(m,choices[0])
        self.assertIn(target,m.tide.flooded)
        self.assertEqual(m.surge.final_round,4)
        self.assertIs(m.surge_stage,SurgeStage.FINAL_ROUND)
        self.assertEqual(m.active_team,m.teams[0])

    def test_terminal_scoring_preserves_rescues_and_bank_not_cargo(self):
        m=fixture(creatures=True);start_maneuver(m)
        cid="T1-4"
        banked=collect(m,cid);station,vid=berth(m,cid)
        m.deposit_artifacts(cid,station)
        undelivered=collect(m,cid);station,vid=berth(m,cid)
        m._crew["T1-1"]=CrewState(m.crew["T1-1"].crew,evacuated_at=station)
        water=next(h for h in station.neighbors() if m.tide.is_water(h)
                   and not m.crew_at(h) and not m.vessel_at(h) and h not in m.marine.positions)
        m._crew["T2-1"]=CrewState(m.crew["T2-1"].crew,water=water,flotation=3)
        m.surge.final_round=m.round  # isolated terminal fixture
        finish_turn(m);finish_turn(m)
        self.assertTrue(m.finished)
        self.assertEqual(m.score(m.teams[0]).base,3)
        self.assertEqual(m.score(m.teams[0]).artifact_points,banked.kind.points+1)
        self.assertEqual(m.score(m.teams[0]).secured_artifacts,1)
        self.assertEqual(m.score(m.teams[0]).carried_artifacts,0)
        self.assertEqual(m.results.winners,(m.teams[0],))
        self.assertTrue(m.crew[cid].lost)
        self.assertTrue(m.crew["T2-1"].lost)
        self.assertTrue(m.crew["T1-1"].rescued)
        self.assertEqual(m.tide.flooded,{t.coord for t in m.board.land})
        self.assertTrue(all(v==0 for v in m.tide.integrity.values()))
        self.assertFalse(m.vessels);self.assertFalse(m.creatures);self.assertFalse(m.artifact_sites)
        self.assertFalse(m.pickups);self.assertFalse(m.wreckage)
        self.assertTrue(all(not m.tide.is_water(s.coord) for s in m.board.stations))
        outcome=m.last_surge
        self.assertEqual(m.phase,TurnPhase.COMPLETE)
        self.assertEqual(m.points,0)
        self.assertFalse(m.legal_actions(cid))
        with self.assertRaises(ManeuverError):m.advance_phase()
        self.assertIsNone(m.end_turn());self.assertEqual(m.last_surge,outcome)

    def test_skips_resolved_team_during_final_round(self):
        m=fixture(4)
        target=prepare_threshold(m)
        finish_turn(m,target)
        for cid,state in list(m.crew.items()):
            if state.crew.team==m.teams[1]:
                m._crew[cid]=CrewState(state.crew,evacuated_at=m.board.stations[0].coord)
        while m.round==1:finish_turn(m)
        seen=[]
        while not m.finished:
            seen.append(m.active_team)
            finish_turn(m)
        self.assertEqual(seen,[m.teams[0],m.teams[2],m.teams[3]])
        self.assertEqual(m.rescued_count(m.teams[1]),6)

    def test_early_finish_never_forces_surge(self):
        m=fixture();m.surge.final_round=2
        for cid,state in m.crew.items():
            m._crew[cid]=CrewState(state.crew,evacuated_at=m.board.stations[0].coord)
        self.assertTrue(m.finished);self.assertIsNone(m.last_surge)
        self.assertIsNone(m.end_turn())
        self.assertFalse(m.tide.flooded)

    def test_disabled_modes_and_reset(self):
        for opts in ({"catastrophe":False},{"rising_tide":False},{"structured_turns":False}):
            m=fixture(**opts)
            self.assertIs(m.surge_stage,SurgeStage.DISABLED)
            m.surge.observe(m.tide.integrity,1)
            self.assertIsNone(m.surge.final_round)
        self.assertIs(fixture().surge_stage,SurgeStage.STABLE)

    def test_actual_unattended_matches_end_in_surge(self):
        for seed,n in ((12,2),(42,3),(2026,4)):
            m=fixture(n,seed)
            # One passenger remains safe from normal tide, ensuring the game
            # cannot end simply because all land crew were washed away.
            vid=next(iter(m.vessels))
            s=m.crew["T1-1"];m._crew["T1-1"]=CrewState(s.crew,vessel_id=vid)
            for _ in range(80):
                if m.finished:break
                finish_turn(m)
            self.assertTrue(m.finished);self.assertIsNotNone(m.last_surge)
            self.assertTrue(m.crew["T1-1"].lost)
            self.assertFalse(m.results.winners)


if __name__=="__main__":unittest.main()
