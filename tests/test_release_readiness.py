"""RC1 release checks: clean CLI startup and seeded legal-action stress runs."""
from collections import Counter
from pathlib import Path
from random import Random
import subprocess
import sys
import tempfile
import unittest

from game import VERSION
from game.artifacts import generate_artifact_sites
from game.balance import ALPHA8, BASELINE, FLEET_BASELINE, FLEET_TUNED, STANDARD, TUNED
from game.board import generate_board
from game.deployment import CREW_PER_TEAM, Deployment
from game.discoveries import MAX_STOCK
from game.equipment import EquipmentKind, MAX_FLOTATION
from game.maneuver import Match, VESSEL_CAPACITY
from game.marine import MAX_HULL_STRAIN
from game.phases import TurnPhase
from game.tactics import HAND_LIMIT, PREPARATION_TACTICS, TacticKind

ROOT = Path(__file__).resolve().parents[1]


class ReleaseReadinessTests(unittest.TestCase):
    def cli(self, *args):
        # -S disables site-packages; these commands must work before Ursina
        # is installed, even when launched from a different directory.
        with tempfile.TemporaryDirectory() as directory:
            return subprocess.run([sys.executable, "-S", str(ROOT / "main.py"), *args],
                                  cwd=directory, capture_output=True, text=True, timeout=15)

    def test_version_without_graphics(self):
        result = self.cli("--version")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), f"Rising Waters v{VERSION}")

    def test_help_without_graphics(self):
        result = self.cli("--help")
        self.assertEqual(result.returncode, 0, result.stderr)
        for option in ("--players", "--seed", "--pace", "--fleet-balance", "--version"):
            self.assertIn(option, result.stdout)

    def test_invalid_launch_options(self):
        for args in (("--players", "5"), ("--pace", "invalid"),
                     ("--fleet-balance", "invalid"), ("--screenshot", "test.png")):
            with self.subTest(args=args):
                self.assertEqual(self.cli(*args).returncode, 2)

    def test_missing_dependencies_give_install_command(self):
        result = self.cli("--players", "2")
        self.assertEqual(result.returncode, 1)
        self.assertIn("python -m pip install -r requirements.txt", result.stderr)
        self.assertNotIn("Traceback", result.stderr)

    def check_state(self, match, original_artifacts, previous):
        m = match
        self.assertEqual(len(m.crew), CREW_PER_TEAM * len(m.teams))
        self.assertGreaterEqual(m.round, previous["round"])
        self.assertGreaterEqual(m.points, 0)
        self.assertLessEqual(m.points, m.turn_budget)
        self.assertIn(m.turn_budget, (m.pace.action_points, m.pace.action_points + 1))
        self.assertTrue(previous["flooded"] <= m.tide.flooded)
        occupied = []
        stations = {t.coord for t in m.board.stations}
        for cid, state in m.crew.items():
            if cid in previous["resolved"]:
                self.assertEqual(state, previous["resolved"][cid])
            if state.resolved:
                previous["resolved"][cid] = state
            if state.land is not None:
                self.assertTrue(m.tide.is_land(state.land))
                occupied.append(state.land)
            if state.water is not None:
                self.assertTrue(m.tide.is_water(state.water))
                self.assertTrue(1 <= state.flotation <= MAX_FLOTATION)
                occupied.append(state.water)
            if state.vessel_id is not None:
                self.assertIn(state.vessel_id, m.vessels)
            if state.rescued:
                self.assertIn(state.evacuated_at, stations)
        for vid, vessel in m.vessels.items():
            self.assertTrue(m.tide.is_water(vessel.coord))
            self.assertTrue(0 <= vessel.hull_strain <= MAX_HULL_STRAIN)
            self.assertLessEqual(len(m.passengers(vid)), VESSEL_CAPACITY)
            occupied.append(vessel.coord)
        for creature in m.creatures.values():
            self.assertTrue(m.tide.is_water(creature.coord))
            occupied.append(creature.coord)
        self.assertEqual(len(occupied), len(set(occupied)))

        # Inspect the private ledger only for conservation; the action policy
        # below never uses hidden artifact locations.
        ledger = m._artifacts
        items = [site.artifact for site in ledger.sites.values()]
        items.extend(ledger.expired.values())
        for cid, cargo in ledger.cargo.items():
            self.assertIn(cid, m.crew)
            self.assertLessEqual(len(cargo), m.artifact_capacity(cid))
            items.extend(cargo)
        for cid, banked in ledger.deposited.items():
            self.assertIn(cid, m.crew)
            items.extend(banked)
        self.assertEqual(Counter(items), original_artifacts)
        for h, site in ledger.sites.items():
            self.assertEqual(site.artifact.origin, h)
            self.assertTrue(m.tide.is_water(h) if site.floating else m.tide.is_land(h))
            if site.floating:
                self.assertIn(h, m.artifact_sites)

        for team in m.teams:
            own = [s for s in m.crew.values() if s.crew.team == team]
            self.assertEqual(len(own), CREW_PER_TEAM)
            safe = [s for s in own if s.rescued]
            score = m.score(team)
            self.assertEqual(score.rescued, len(safe))
            self.assertEqual(score.lost, sum(s.lost for s in own))
            self.assertEqual(score.base, sum(m.crew_balance.rescue_values[s.crew.role] for s in safe))
            secured = [(s.crew.id, a) for s in own for a in m.artifact_secured(s.crew.id)]
            self.assertEqual(score.secured_artifacts, len(secured))
            self.assertEqual(score.artifact_points, sum(m.artifact_point_value(a.kind, cid) for cid, a in secured))
            self.assertEqual(score.carried_artifacts, sum(len(m.artifact_cargo(s.crew.id)) for s in own if not s.resolved))
            self.assertGreaterEqual(score.total, previous["scores"].get(team, 0))
            previous["scores"][team] = score.total
            self.assertTrue(all(0 <= n <= MAX_STOCK for n in m.inventory(team).values()))
            self.assertTrue(all(n >= 0 for n in m.tactics_hand(team).values()))
            self.assertLessEqual(sum(m.tactics_hand(team).values()), HAND_LIMIT)
        keys = [row.score.rank_key for row in m.standings]
        self.assertEqual(keys, sorted(keys, reverse=True))
        if m.finished:
            self.assertIsNone(m.active_team)
            self.assertEqual(m.phase, TurnPhase.COMPLETE)
            self.assertEqual(m.points, 0)
            self.assertEqual(m.results.standings, m.standings)
            self.assertEqual(m.results.winners, tuple(r.score.team for r in m.standings
                                                     if r.rank == 1 and r.score.total > 0))
        else:
            self.assertIsNone(m.results)
            self.assertIn(m.active_team, m.teams)
        if m.last_surge:
            self.assertTrue(m.finished)
            self.assertFalse(m.vessels or m.creatures or m.pickups or m.wreckage or ledger.sites)
            self.assertEqual(m.tide.flooded, {t.coord for t in m.board.land})
        previous.update(round=m.round, flooded=m.tide.flooded)

    def play_seed(self, seed, players, *, historical=False, hazards=True):
        rng = Random(f"rc1:{seed}:{players}")
        d = Deployment(generate_board(seed), players,
                       fleet_balance=FLEET_BASELINE if historical else FLEET_TUNED)
        d.auto_fill()
        d.lock()
        m = Match(d, pace=ALPHA8 if historical else STANDARD,
                  crew_balance=BASELINE if historical else TUNED,
                  ocean_events=hazards, creatures=hazards)
        artifacts = Counter(s.artifact for s in generate_artifact_sites(m.board).values())
        previous = dict(round=1, flooded=frozenset(), scores={}, resolved={})
        self.check_state(m, artifacts, previous)
        # Explore legal actions, including non-movement options. Every action
        # is checked individually, and the seed allows failures to be replayed.
        for _ in range(2000):
            if m.finished:
                break
            phase = m.phase
            if phase is TurnPhase.PREPARATION:
                options = [(kind, target) for kind in PREPARATION_TACTICS
                           for target in ((None,) if kind is TacticKind.RALLY else m.tactic_targets(kind))
                           if not m.tactic_error(kind, target)]
                if options:
                    m.play_tactic(*rng.choice(options))
                    self.check_state(m, artifacts, previous)
                m.advance_phase()
            elif phase is TurnPhase.MANEUVER:
                actions = []
                for cid in (*m.crew, *m.vessels):
                    actions.extend((m.perform, (cid, a.destination)) for a in m.legal_actions(cid))
                    for targets, method in ((m.artifact_targets, m.recover_artifact),
                                            (m.deposit_targets, m.deposit_artifacts),
                                            (m.specialty_targets, m.use_specialty),
                                            (m.recoverable, m.recover)):
                        actions.extend((method, (cid, h)) for h in targets(cid))
                    actions.extend((m.use_equipment, (gear, cid)) for gear in EquipmentKind
                                   if m.equipment_error(gear, cid) is None)
                    if m.repair_error(cid) is None:
                        actions.append((m.repair, (cid,)))
                if actions:
                    method, args = rng.choice(actions)
                    method(*args)
                else:
                    m.advance_phase()
            elif phase is TurnPhase.COASTAL_COLLAPSE and m.collapse_targets:
                m.collapse(rng.choice(sorted(m.collapse_targets)))
            else:
                m.advance_phase()
            self.check_state(m, artifacts, previous)
        self.assertTrue(m.finished, f"Unfinished seed={seed}, teams={players}, round={m.round}")

    def test_tuned_legal_action_stress(self):
        for players in (2, 3, 4):
            for seed in (42, 2026, 731, -7):
                with self.subTest(players=players, seed=seed):
                    self.play_seed(seed, players)

    def test_alternative_profiles_and_weather_disabled(self):
        for players in (2, 3, 4):
            with self.subTest(players=players, historical=True):
                self.play_seed(42, players, historical=True)
            with self.subTest(players=players, hazards=False):
                self.play_seed(2026, players, hazards=False)


if __name__ == "__main__":
    unittest.main()
