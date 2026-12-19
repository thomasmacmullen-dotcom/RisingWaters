"""Beta 1 pacing and deterministic scripted-playtest contracts."""
import unittest
from game.balance import ALPHA8, STANDARD, Pace
from game.board import generate_board
from game.deployment import Deployment, CREW_PER_TEAM
from game.maneuver import Match
from game.playtest import simulate
from game.tactics import TacticKind
from game.tide import Tide
from test_phases import finish_turn, start_maneuver


def fixture(teams=2, pace=STANDARD, **opts):
    d = Deployment(generate_board(2026), teams)
    d.auto_fill()
    d.lock()
    return Match(d, pace=pace, ocean_events=False, creatures=False, **opts)


class BalanceTests(unittest.TestCase):
    def test_profiles_and_classic_compatibility(self):
        for p in (ALPHA8, STANDARD):
            m = fixture(pace=p)
            self.assertEqual((m.points, m.turn_budget, m.tide.interval),
                             (p.action_points, p.action_points, p.tide_interval))
        classic = fixture(structured_turns=False)
        self.assertEqual(classic.pace, ALPHA8)
        self.assertEqual((classic.points, classic.tide.interval), (4, 3))
        with self.assertRaises(ValueError):
            Pace("invalid", "Invalid", 0, 4)
        with self.assertRaises(ValueError):
            Tide(generate_board(12), interval=0)

    def test_rally_and_budget_reset_in_every_player_count(self):
        for players in (2, 3, 4):
            m = fixture(players)
            m._tactics[m.active_team][TacticKind.RALLY] = 1
            message = m.play_tactic(TacticKind.RALLY)
            self.assertIn("6 AP", message)
            self.assertEqual((m.points, m.turn_budget), (6, 6))
            start_maneuver(m)
            cid = next(cid for cid in m.crew if m.legal_actions(cid))
            action = m.legal_actions(cid)[0]
            m.perform(cid, action.destination)
            self.assertEqual(m.points, 6 - action.cost)
            for i in range(players):
                finish_turn(m)
                self.assertEqual(m.points, 5)
                self.assertEqual(m.turn_budget, 5)
            self.assertEqual(m.round, 2)

    def test_tide_interval_and_forecast_match_actual_pressure(self):
        for pace in (ALPHA8, STANDARD):
            tide = Tide(generate_board(42), interval=pace.tide_interval)
            coast = next(h for h in tide.coastal_targets())
            for step in range(pace.tide_interval):
                self.assertEqual(tide.rounds_until_rise, pace.tide_interval - step)
                expected = int(step == pace.tide_interval - 1)
                self.assertEqual(tide.next_pressure(coast), expected)
                report = tide.advance()
                self.assertEqual(report.level, expected)
                self.assertEqual(report.increased, bool(expected))
            self.assertEqual(tide.rounds_until_rise, pace.tide_interval)

    def test_paces_preserve_same_seed_deployment_and_surge_threshold(self):
        a, b = fixture(pace=ALPHA8), fixture()
        self.assertEqual(a.board, b.board)
        self.assertEqual(a.crew, b.crew)
        self.assertEqual(a.vessels, b.vessels)
        self.assertEqual(a.artifact_sites, b.artifact_sites)
        self.assertEqual(a.surge._threshold, b.surge._threshold)

    def test_standard_calm_and_no_catastrophe(self):
        calm = fixture(rising_tide=False)
        self.assertEqual(calm.points, 5)
        self.assertFalse(calm.tide.enabled)
        self.assertFalse(calm.surge.enabled)
        legacy = fixture(catastrophe=False)
        self.assertEqual(legacy.tide.interval, 4)
        self.assertFalse(legacy.surge.enabled)

    def test_scripted_match_repeatable_and_complete(self):
        result = simulate(42, 2, STANDARD)
        self.assertEqual(result, simulate(42, 2, STANDARD))
        self.assertEqual(result.rescued + result.lost + result.unresolved, 2 * CREW_PER_TEAM)
        self.assertEqual(result.unresolved, 0)
        self.assertEqual(result.total_points, sum(s["total"] for s in result.team_scores))
        self.assertGreater(result.actions.get("Evacuate", 0), 0)
        self.assertEqual(result.rescued, result.actions["Evacuate"])

    def test_scripted_cap_reports_unresolved_without_awarding_score(self):
        result = simulate(2026, 3, ALPHA8, strategy="rescue", hazards=False, max_rounds=1)
        self.assertEqual(result.rounds, 1)
        self.assertFalse(result.surge)
        self.assertGreater(result.unresolved, 0)
        self.assertEqual(result.rescued + result.lost + result.unresolved, 3 * CREW_PER_TEAM)
        self.assertEqual(result.secured_artifacts, 0)


if __name__ == "__main__":
    unittest.main()
