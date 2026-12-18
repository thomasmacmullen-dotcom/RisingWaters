"""Six-person roster regressions: Scout identity, abilities and rescue scoring."""
import unittest
from collections import Counter
from dataclasses import replace
from game.board import generate_board
from game.deployment import CREW_PER_TEAM, Deployment
from game.maneuver import Match, CrewState
from game.scoring import score_team, MAX_SCORE, OBJECTIVES
from test_phases import start_maneuver

class ExpandedCrewTests(unittest.TestCase):
    def test_rosters_and_numbered_scouts(self):
        expected={"Scout":3,"Engineer":1,"Medic":1,"Researcher":1}
        for players in (2,3,4):
            d=Deployment(generate_board(2026),players)
            self.assertEqual(len(d.crew),6*players)
            self.assertEqual(CREW_PER_TEAM,6)
            for team in d.teams:
                own=[c for c in d.crew if c.team==team]
                self.assertEqual(Counter(c.role for c in own),expected)
                self.assertEqual([c.display_role for c in own if c.role=="Scout"],
                                 ["Scout 1","Scout 2","Scout 3"])
                self.assertEqual([c.id for c in own if c.role=="Scout"],
                                 [f"T{team.id}-{i}" for i in (1,5,6)])
            d.auto_fill();d.lock()
            self.assertEqual(len({p.coord for p in d.placements}),players*6)
            self.assertTrue(all(d.team_count(t)==6 for t in d.teams))

    def test_every_scout_gets_same_abilities_and_cargo_capacity(self):
        for cid in ("T1-1","T1-5","T1-6"):
            d=Deployment(generate_board(2026),2)
            origin,dest=next((t.coord,n.coord) for t in d.board.land
                             for n in d.board.neighbors(t.coord) if n.is_land and n.elevation>t.elevation)
            for c in d.crew:
                h=origin if c.id==cid else next(t.coord for t in d.board.land
                       if t.coord not in (origin,dest) and d.valid_target(t.coord))
                d.deploy(h)
            d.lock()
            m=Match(d,ocean_events=False,creatures=False)
            start_maneuver(m)
            self.assertEqual(m.actor_specialty(cid),"Scout")
            self.assertEqual(m.artifact_capacity(cid),1)
            a=next(a for a in m.legal_actions(cid) if a.destination==dest)
            self.assertEqual(a.cost,1)
            self.assertIn(dest,m.specialty_targets(cid))
            m.use_specialty(cid,dest)
            self.assertIsNotNone(m.surveyed_discovery(dest))
            self.assertEqual(m.points,3)

    def test_multiple_scout_rescues_score_individually_not_as_multiple_objectives(self):
        d=Deployment(generate_board(2026),2)
        team=d.teams[0]
        station=d.board.stations[0].coord
        states=[CrewState(c,evacuated_at=station) for c in d.crew
                if c.team==team and c.role=="Scout"]
        s=score_team(team,states)
        self.assertEqual((s.base,s.bonus,s.rescued),(9,0,3))
        self.assertEqual(s.objectives[0].progress,1)
        self.assertFalse(s.objectives[0].complete)
        researcher=next(c for c in d.crew if c.team==team and c.role=="Researcher")
        s=score_team(team,states+[CrewState(researcher,evacuated_at=station)])
        self.assertEqual((s.base,s.bonus,s.rescued),(15,3,4))
        self.assertTrue(s.objectives[0].complete)

    def test_full_evacuation_needs_all_six(self):
        d=Deployment(generate_board(2026),2)
        team=d.teams[0]
        states=[CrewState(c,evacuated_at=d.board.stations[i%2].coord)
                for i,c in enumerate(c for c in d.crew if c.team==team)]
        five=score_team(team,states[:-1])
        self.assertEqual(five.objectives[-1].progress,5)
        self.assertFalse(five.objectives[-1].complete)
        six=score_team(team,states)
        self.assertEqual((six.base,six.bonus,six.total),(24,12,36))
        self.assertEqual(MAX_SCORE,36)
        self.assertEqual(OBJECTIVES[-1].target,6)

if __name__=="__main__":
    unittest.main()
