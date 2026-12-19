"""Compare pacing rules on the same seeds without running Ursina."""
import argparse
import json
from dataclasses import asdict
from pathlib import Path
from statistics import mean
import sys

# Make direct invocation (python tools/playtest.py) work from any directory.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from game.balance import PACES
from game.deployment import CREW_PER_TEAM
from game.playtest import simulate


def summarize(results):
    return {name: round(mean(getattr(r, name) for r in results), 2)
            for name in ("rounds", "turns", "rescued", "lost", "unresolved",
                         "secured_artifacts", "artifact_points", "total_points")} | {
        "matches": len(results),
        "rescue_percent": round(100 * sum(r.rescued for r in results) /
                                sum(r.players * CREW_PER_TEAM for r in results), 1),
        "surges": sum(r.surge for r in results)
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seeds", nargs="+", type=int, default=[12, 42, 2026])
    parser.add_argument("--players", nargs="+", type=int, choices=(2, 3, 4), default=[2, 3, 4])
    parser.add_argument("--pace", nargs="+", choices=PACES, default=list(PACES))
    parser.add_argument("--strategy", choices=("rescue", "treasure"), default="treasure")
    parser.add_argument("--no-hazards", action="store_true", help="Disable creatures and ocean events, not flooding.")
    parser.add_argument("--max-rounds", type=int, default=40)
    parser.add_argument("--json", type=Path, help="Write per-match and aggregate results.")
    args = parser.parse_args()
    results = []
    summary = {}
    for key in dict.fromkeys(args.pace):
        group = []
        for players in dict.fromkeys(args.players):
            for seed in dict.fromkeys(args.seeds):
                r = simulate(seed, players, PACES[key], strategy=args.strategy,
                             hazards=not args.no_hazards, max_rounds=args.max_rounds)
                group.append(r)
                print(f"{key:8} {players} teams seed={seed:5} rounds={r.rounds:2} "
                      f"safe={r.rescued:2}/{players*CREW_PER_TEAM:2} treasure={r.secured_artifacts:2} "
                      f"points={r.total_points:3} unresolved={r.unresolved}", flush=True)
        results += group
        summary[key] = {"overall": summarize(group), "by_players": {
            str(n): summarize([r for r in group if r.players == n])
            for n in sorted({r.players for r in group})}}
    print(json.dumps(summary, indent=2))
    if args.json:
        args.json.write_text(json.dumps({"summary": summary, "matches": [asdict(r) for r in results]},
                                        indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
