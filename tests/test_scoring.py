"""Score calculation, objective progress, rankings, and completed matches."""
import unittest
from dataclasses import FrozenInstanceError
from collections import Counter
from game.board import Hex, generate_board
from game.deployment import Crew, CREW_ROLES, CREW_PER_TEAM, TEAMS, Deployment
from game.maneuver import CrewState, Match, ManeuverError
from game.scoring import (RESCUE_VALUES, OBJECTIVES, MAX_SCORE, TeamScore,
                          score_team, rank_scores, final_results)
from test_maneuver import make_match, coastal_fixture, sail_to_station, act, turn_for
from test_tide import fixture, rounds

STATION_A=Hex(8,0)
STATION_B=Hex(0,8)
LAND=Hex(0,0)


def states(team=TEAMS[0], safe=(), lost=(), stations=None):
    """Immutable scoring fixtures; station geometry is validated by Match, not scorer."""
    stations=stations or {}
    safe,lost=Counter(safe),Counter(lost)
    for i,role in enumerate(CREW_ROLES,1):
        c=Crew(f"T{team.id}-{i}",team,role)
        if safe[role]:
            safe[role]-=1
            yield CrewState(c,evacuated_at=stations.get(role,STATION_A))
        elif lost[role]:
            lost[role]-=1
            yield CrewState(c,lost_at=LAND)
        else:
            yield CrewState(c,land=LAND)


class ScoringTests(unittest.TestCase):
    def test_initial_zero_scores_and_identical_potential(self):
        for n in (2,3,4):
            dep=Deployment(generate_board(42),n);dep.auto_fill();dep.lock()
            m=Match(dep, structured_turns=False)
            self.assertIsNone(m.results)
            self.assertEqual(len(m.standings),n)
            for row in m.standings:
                s=row.score
                self.assertEqual((row.rank,s.total,s.rescued,s.lost),(1,0,0,0))
                self.assertEqual([o.progress for o in s.objectives],[0]*4)
                self.assertEqual(sum(RESCUE_VALUES[role] for role in CREW_ROLES)+sum(o.reward for o in OBJECTIVES),MAX_SCORE)
            self.assertEqual(MAX_SCORE,36)

    def test_rescue_values_and_lost_crew_never_score(self):
        for role,value in RESCUE_VALUES.items():
            others=list(CREW_ROLES);others.remove(role)
            score=score_team(TEAMS[0],states(safe=(role,),lost=others))
            self.assertEqual((score.total,score.base,score.bonus,score.rescued,score.lost),
                             (value,value,0,1,CREW_PER_TEAM-1))

    def test_boarded_and_swimming_are_not_rescued(self):
        team=TEAMS[0]
        c1=Crew("T1-1",team,"Scout")
        c2=Crew("T1-2",team,"Engineer")
        score=score_team(team,[CrewState(c1,vessel_id="V1"),
                               CrewState(c2,water=LAND,flotation=2)])
        self.assertEqual((score.total,score.rescued,score.lost),(0,0,0))

    def test_survey_and_response_objectives(self):
        for roles,which in ((("Scout","Researcher"),0),(("Engineer","Medic"),1)):
            score=score_team(TEAMS[0],states(safe=roles))
            self.assertEqual(score.base,sum(RESCUE_VALUES[r] for r in roles))
            self.assertEqual(score.bonus,3)
            self.assertEqual([o.complete for o in score.objectives],
                             [i==which for i in range(4)])
            self.assertEqual(score.objectives[which].progress,2)

    def test_partial_and_cross_pair_objectives(self):
        score=score_team(TEAMS[0],states(safe=("Scout","Engineer")))
        self.assertEqual(score.bonus,0)
        self.assertEqual([o.progress for o in score.objectives],[1,1,1,2])

    def test_network_requires_distinct_stations(self):
        same=score_team(TEAMS[0],states(safe=("Scout","Engineer")))
        distinct=score_team(TEAMS[0],states(safe=("Scout","Engineer"),
                                         stations={"Engineer":STATION_B}))
        self.assertEqual(same.objectives[2].progress,1)
        self.assertEqual(distinct.objectives[2].progress,2)
        self.assertEqual(distinct.total,same.total+2)

    def test_full_evacuation_and_maximum_score(self):
        all_same=score_team(TEAMS[0],states(safe=CREW_ROLES))
        self.assertEqual((all_same.base,all_same.bonus,all_same.total),(24,10,34))
        for team in TEAMS:
            score=score_team(team,states(team,safe=CREW_ROLES,stations={"Medic":STATION_B}))
            self.assertTrue(all(o.complete for o in score.objectives))
            self.assertEqual((score.base,score.bonus,score.total),(24,12,MAX_SCORE))

    def test_other_teams_do_not_affect_progress(self):
        team,other=TEAMS[:2]
        both=list(states(team,safe=("Scout",)))+list(states(other,safe=CREW_ROLES,
                                                        stations={"Medic":STATION_B}))
        self.assertEqual(score_team(team,both).total,3)
        self.assertEqual(score_team(other,both).total,MAX_SCORE)
        self.assertEqual(score_team(team,both).objectives[2].progress,1)

    def test_rank_by_score_then_count_and_shared_rank(self):
        # Synthetic score records isolate the tie-break from current balance values.
        records=(TeamScore(TEAMS[0],2,2,10,()),TeamScore(TEAMS[1],3,1,10,()),
                 TeamScore(TEAMS[2],3,1,10,()),TeamScore(TEAMS[3],4,0,8,()))
        rows=rank_scores(reversed(records))
        self.assertEqual([r.score.team.id for r in rows],[2,3,1,4])
        self.assertEqual([r.rank for r in rows],[1,1,3,4])
        self.assertEqual(final_results(rows).winners,(TEAMS[1],TEAMS[2]))

    def test_live_scoring_after_actual_evacuation_and_no_double_credit(self):
        m,vid,_=coastal_fixture()
        m.perform("T1-1",m.location(vid))
        self.assertEqual(m.score(m.teams[0]).total,0)
        station=sail_to_station(m,vid,"T1-1")
        act(m,"T1-1",station,"T1-1")
        first=m.score(m.teams[0])
        self.assertEqual((first.base,first.bonus,first.total),(3,0,3))
        self.assertIsNone(m.results)
        self.assertEqual(m.standings[0].score,first)
        with self.assertRaises(ManeuverError):
            m.perform("T1-1",station)
        self.assertEqual(m.score(m.teams[0]),first)
        with self.assertRaises(FrozenInstanceError):
            first.base=99
        with self.assertRaises(ManeuverError):
            m.score(TEAMS[3])

    def test_all_lost_has_no_winner_and_no_points(self):
        m,_,_=fixture()
        rounds(m,40)
        self.assertTrue(m.finished)
        self.assertEqual(m.results.winners,())
        self.assertTrue(all(row.score.total==0 and row.score.lost==CREW_PER_TEAM for row in m.results.standings))
        before=m.results
        m.end_turn()
        self.assertEqual(m.results,before)

    def test_final_rescue_after_tide_losses_selects_winner(self):
        m,h,vid=fixture(near_boat=True)
        m.perform("T1-1",m.location(vid))
        rounds(m,40)
        self.assertEqual(m.lost_count(),2*CREW_PER_TEAM-1)
        self.assertFalse(m.finished)
        self.assertIsNone(m.results)
        station=sail_to_station(m,vid,"T1-1")
        act(m,"T1-1",station,"T1-1")
        self.assertTrue(m.finished)
        self.assertEqual(m.results.winners,(m.teams[0],))
        self.assertEqual(m.results.standings[0].score.total,3)
        self.assertEqual(m.points,0)
        saved=m.results
        with self.assertRaises(ManeuverError):
            m.perform(vid,station)
        self.assertEqual(m.results,saved)

    def test_actual_shared_vessel_rescue_produces_tied_winners(self):
        _,vid,shores=coastal_fixture()
        _,dep=make_match(fixed={"T1-1":shores[0],"T2-1":shores[1]},reserve=shores[2:])
        m=Match(dep, structured_turns=False,rising_tide=True,ocean_events=False)
        m.perform("T1-1",m.location(vid))
        m.end_turn()
        m.perform("T2-1",m.location(vid))
        rounds(m,40)
        self.assertEqual(m.lost_count(),2*CREW_PER_TEAM-2)
        turn_for(m,"T1-1")
        station=sail_to_station(m,vid,"T1-1")
        act(m,"T1-1",station,"T1-1")
        self.assertIsNone(m.results)
        turn_for(m,"T2-1")
        act(m,"T2-1",station,"T2-1")
        self.assertTrue(m.finished)
        self.assertEqual(m.results.winners,m.teams)
        self.assertEqual([row.rank for row in m.results.standings],[1,1])
        self.assertEqual([row.score.total for row in m.results.standings],[3,3])

    def test_actual_pair_objective_awards_once(self):
        _,vid,shores=coastal_fixture()
        _,dep=make_match(fixed={"T1-1":shores[0],"T1-4":shores[1]},reserve=shores[2:])
        m=Match(dep, structured_turns=False,rising_tide=False,ocean_events=False)
        m.perform("T1-1",m.location(vid))
        m.perform("T1-4",m.location(vid))
        station=sail_to_station(m,vid,"T1-1")
        act(m,"T1-1",station,"T1-1")
        self.assertEqual(m.score(m.teams[0]).bonus,0)
        act(m,"T1-4",station,"T1-4")
        s=m.score(m.teams[0])
        self.assertEqual((s.base,s.bonus,s.total),(9,3,12))
        self.assertTrue(s.objectives[0].complete)
        self.assertEqual(m.score(m.teams[0]),s)

    def test_new_match_clears_earned_score(self):
        m,vid,_=coastal_fixture()
        m.perform("T1-1",m.location(vid))
        station=sail_to_station(m,vid,"T1-1")
        act(m,"T1-1",station,"T1-1")
        fresh,_,_=coastal_fixture()
        self.assertEqual(fresh.score(fresh.teams[0]).total,0)
        self.assertEqual(m.score(m.teams[0]).total,3)

if __name__=="__main__":
    unittest.main()
