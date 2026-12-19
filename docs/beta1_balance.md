# Beta 1 pacing report

## Purpose

The Alpha 8 baseline has six crew per expedition, four action points (AP) per
turn, and a tide rise every three completed rounds. It may be too compressed
for a full rescue mission and repeat treasure expeditions. Standard changes
only the base AP budget (4 to 5) and tide rise interval (3 to 4). The hidden
45–60% Great Surge threshold, mandatory collapse, full final round, vessel
capacity, artifact values, crew roles and hazard rules are unchanged.

## Comparison

72 completed headless matches: 6 seeds (7, 12, 42, 99, 314, 2026), 3 team
counts (2, 3, 4), 2 pace profiles and 2 scripted policies. All matches used
the same engine, seeded auto-deployment, weather and marine hazards. All
ended in the Great Surge with no unresolved crew. Each table column includes
18 matches. Rescued percentages are computed across all initial crew, not
an average of unequal-size game percentages.

| Metric | Treasure / Alpha 8 | Treasure / Standard | Rescue / Alpha 8 | Rescue / Standard |
|---|---:|---:|---:|---:|
| Mean rounds played | 6.11 | 7.17 | 6.11 | 7.17 |
| Crew rescued | 40.1% | 55.9% | 41.7% | 61.7% |
| Mean secured artifacts per match | 1.72 | 3.06 | 0 | 0 |
| Mean secured artifact points per match | 4.67 | 10.06 | 0 | 0 |
| Mean total points per match (all teams) | 43.72 | 66.39 | 39.61 | 61.78 |

### Rescue rates by team count

| Teams | Treasure / Alpha 8 | Treasure / Standard | Rescue / Alpha 8 | Rescue / Standard |
|---|---:|---:|---:|---:|
| 2 | 38.9% | 61.1% | 40.3% | 63.9% |
| 3 | 42.6% | 58.3% | 43.5% | 62.0% |
| 4 | 38.9% | 51.4% | 41.0% | 60.4% |

Standard rescues more crew and secures more artifacts in aggregate with about
one additional round, while preserving terminal pressure. Four-team treasure
matches still rescue only about half their crew under this simple policy, so
the candidate is promising but not final.

## Reproduce

From the repository root with Python 3.12+ (no Ursina required):

```sh
python tools/playtest.py --seeds 7 12 42 99 314 2026 --json treasure.json
python tools/playtest.py --strategy rescue --seeds 7 12 42 99 314 2026 --json rescue.json
```

The exact per-match results are in
[treasure results](beta1_treasure_results.json) and
[rescue results](beta1_rescue_results.json). The CLI also accepts
`--players 2 4`, `--pace standard`, `--no-hazards` and `--max-rounds 40`.
A capped unfinished match is labeled by its unresolved count rather than
being falsely counted as finished. Both policies prioritize immediate rescue,
boarding, repair and nearby navigable progress; the treasure policy also
recovers reachable visible artifacts when capacity permits.

### Limitations

- These are deterministic heuristic scripts, not intelligent opponents or
  human playtesters. They do not model intentional sabotage, diplomacy,
  proactive excavation search, preparation notes, advanced role/gear choices,
  optimized multi-stop ferrying, or deliberate deposit-and-return trips.
- Same seed and team count ensure comparable initial placement and weather
  sequences, but each match evolves differently under different AP and tides.
- Rescue-first and treasure-opportunistic are separate same-policy matches,
  not head-to-head strategy tests. Results do not prove the best strategy,
  role balance, seating fairness or player enjoyment.
- Both pacing variables were changed together, so the results do not isolate
  the individual contribution of the AP change versus the tide change.
- Six seeds and automated results are directional evidence, not statistical
  proof of final balance.

## Human acceptance before more rule changes

Use the same seed for paired Alpha 8 and Standard matches at each team count.
Record the round when the surge warning appears, rounds played, safe/lost crew,
secured treasure count and points, and whether an extra treasure trip felt worth
the risk. Also try one match with deliberately spread starting positions and
one with coordinated coastal deployment. In particular, test whether enough
four-team rescue opportunities exist and whether the new pace makes high-value
researchers or shared boats disproportionately strong. Do not change scoring,
character stats or fleet size until there is evidence that it is needed.

**Decision:** adopt Standard as the provisional desktop default. Keep Alpha 8
available as an explicit profile for repeatable comparison.
