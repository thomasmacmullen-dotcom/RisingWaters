"""Launcher/menu configuration regressions without importing graphics."""
import unittest
from dataclasses import replace
from types import SimpleNamespace

from game.configuration import GameConfig, parse_seed
from game.board import DEFAULT_SEED
from game.balance import STANDARD, TUNED, FLEET_TUNED, ALPHA8, BASELINE, FLEET_BASELINE


class ConfigurationTests(unittest.TestCase):
    def test_defaults_match_v03(self):
        config = GameConfig()
        options = config.scene_kwargs()
        self.assertEqual((options["players"], options["seed"]), (2, DEFAULT_SEED))
        self.assertIs(options["pace"], STANDARD)
        self.assertIs(options["crew_balance"], TUNED)
        self.assertIs(options["fleet_balance"], FLEET_TUNED)
        self.assertTrue(all(v for v in options.values() if isinstance(v, bool)))
        self.assertFalse(config.auto_deploy)
        self.assertFalse(config.custom_rules)

    def test_signed_decimal_seeds(self):
        for string, value in (("0", 0), ("-731", -731), (" +42 ", 42), ("0001", 1)):
            with self.subTest(string=string):
                self.assertEqual(parse_seed(string), value)
                self.assertEqual(GameConfig().with_seed_text(string).seed, value)

    def test_malformed_seed(self):
        for value in ("", " ", "+", "-", "7.2", "7_2", "0x12", "島", "٣"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                parse_seed(value)

    def test_invalid_profiles_and_counts(self):
        for kwargs in ({"players": 1}, {"players": 5}, {"players": 2.0}, {"seed": "42"},
                       {"pace": "invalid"}, {"crew_balance": "invalid"}, {"fleet_balance": "invalid"}):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                GameConfig(**kwargs)

    def test_independent_profiles_and_practice_mode(self):
        config = GameConfig(players=4, pace="alpha8", crew_balance="beta1", fleet_balance="beta1", calm=True)
        options = config.scene_kwargs()
        self.assertFalse(options["rising_tide"])
        self.assertFalse(options["ocean_events"])
        self.assertTrue(options["structured_turns"])
        self.assertIs(options["pace"], ALPHA8)
        self.assertIs(options["crew_balance"], BASELINE)
        self.assertIs(options["fleet_balance"], FLEET_BASELINE)
        self.assertTrue(replace(config, calm=False).scene_kwargs()["rising_tide"])

    def test_custom_cli_flags_retained_when_menu_choices_change(self):
        config = GameConfig(classic_turns=True, no_events=True, no_creatures=True,
                            legacy_vessels=True, no_catastrophe=True, no_artifacts=True,
                            no_specializations=True, no_tactics=True, no_discoveries=True)
        args = SimpleNamespace(**vars(config), start=True)
        result = replace(GameConfig.from_args(args), seed=123, players=3)
        self.assertTrue(result.custom_rules)
        self.assertTrue(result.auto_deploy)
        for key in ("structured_turns", "ocean_events", "creatures", "shared_vessels",
                    "catastrophe", "artifacts", "specializations", "tactics", "discoveries"):
            self.assertFalse(result.scene_kwargs()[key])
