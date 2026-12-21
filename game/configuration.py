"""Validated expedition configuration shared by the launcher and the menu.

No Ursina imports: configuration is usable by headless tests and other tools.
The defaults deliberately match the published v0.3 launch rules.
"""
from dataclasses import dataclass, replace
from game.board import DEFAULT_SEED
from game.balance import PACES, CREW_BALANCES, FLEET_BALANCES


def parse_seed(value: str) -> int:
    """Accept a signed decimal integer; reject blank and malformed input."""
    value = value.strip()
    digits = value[1:] if value.startswith(("-", "+")) else value
    if not digits or not digits.isascii() or not digits.isdecimal():
        raise ValueError("Enter a whole-number island seed.")
    try:
        return int(value)
    except ValueError as exc:
        raise ValueError("Island seed is too long.") from exc


@dataclass(frozen=True)
class GameConfig:
    players: int = 2
    seed: int = DEFAULT_SEED
    pace: str = "standard"
    crew_balance: str = "tuned"
    fleet_balance: str = "tuned"
    auto_deploy: bool = False
    calm: bool = False
    no_events: bool = False
    legacy_vessels: bool = False
    no_creatures: bool = False
    no_catastrophe: bool = False
    no_artifacts: bool = False
    no_specializations: bool = False
    no_tactics: bool = False
    no_discoveries: bool = False
    classic_turns: bool = False

    def __post_init__(self):
        if type(self.players) is not int or self.players not in (2, 3, 4):
            raise ValueError("Choose two, three or four teams.")
        if type(self.seed) is not int:
            raise ValueError("Island seed must be an integer.")
        for value, profiles in ((self.pace, PACES), (self.crew_balance, CREW_BALANCES),
                                (self.fleet_balance, FLEET_BALANCES)):
            if value not in profiles:
                raise ValueError(f"Unknown gameplay profile: {value}")

    @classmethod
    def from_args(cls, args):
        options = {key: getattr(args, key) for key in cls.__dataclass_fields__}
        options["auto_deploy"] = args.auto_deploy or args.start
        return cls(**options)

    @property
    def custom_rules(self):
        """Legacy/diagnostic CLI switches are retained, not silently ignored."""
        return any((self.no_events, self.legacy_vessels, self.no_creatures,
                    self.no_catastrophe, self.no_artifacts, self.no_specializations,
                    self.no_tactics, self.no_discoveries, self.classic_turns))

    def with_seed_text(self, value):
        return replace(self, seed=parse_seed(value))

    def scene_kwargs(self):
        return dict(seed=self.seed, players=self.players, rising_tide=not self.calm,
                    ocean_events=not (self.calm or self.no_events),
                    structured_turns=not self.classic_turns, discoveries=not self.no_discoveries,
                    creatures=not self.no_creatures, shared_vessels=not self.legacy_vessels,
                    tactics=not self.no_tactics, specializations=not self.no_specializations,
                    artifacts=not self.no_artifacts, catastrophe=not self.no_catastrophe,
                    pace=PACES[self.pace], crew_balance=CREW_BALANCES[self.crew_balance],
                    fleet_balance=FLEET_BALANCES[self.fleet_balance])
