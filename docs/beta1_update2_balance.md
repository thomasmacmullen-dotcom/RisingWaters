# Beta 1 Update 2: fleet and hazard balance report

## Design

The original neutral starting fleet contained 3/4/5 four-seat boats for
2/3/4 teams. Larger games had fewer initial seats per crew member and more
marine activations per round. The tuned profile adds one boat in three- and
four-team matches (3/5/6 boats, or 12/20/24 seats). Original starting boats
and deployments remain unchanged, including their deterministic positions
and facings. Boat seating, helm majorities and ties, hull strain, repair
and all creature behaviors are unchanged.

A friendly swimmer gains a more accessible rescue opportunity: an empty
craft two hexes away may move adjacent for 1 base AP rather than 2, if it
was not already adjacent to a friendly swimmer. The team still pays to
board the swimmer and all applicable surcharges.

Tuned schedules two marine activation slots per round. Slots are indexed
by the initial team roster and shift one team per round. For three teams
the first three rounds schedule teams (1,2), (2,3), (3,1). For four teams
the first two rounds schedule (1,3), (2,4). Two teams continue to have a
scheduled activation each turn. Completed teams, early finish and disabled
hazards can reduce actual activations; slots are not reassigned.

The fleet profile is independent from pace and crew points. Both comparison
groups use Standard pace and the accepted tuned crew values. Desktop
default is `--fleet-balance tuned`; use `--fleet-balance beta1` to compare.

## Matched scripted comparisons

6 seeds (7, 12, 42, 99, 314, 2026), 3 player counts, 2 fleet profiles and
2 public-information strategies (mixed, all-treasure), for 72 matches.
Weather and marine hazards were enabled.

```powershell
python tools/playtest.py --seeds 7 12 42 99 314 2026 --players 2 3 4 --pace standard --crew-balance tuned --fleet-balance beta1 tuned --strategy mixed --json mixed.json
python tools/playtest.py --seeds 7 12 42 99 314 2026 --players 2 3 4 --pace standard --crew-balance tuned --fleet-balance beta1 tuned --strategy treasure --json treasure.json
```

| Policy | Teams | Original rescue rate | Tuned rescue rate | Original mean activations | Tuned mean activations |
|---|---:|---:|---:|---:|---:|
| mixed | 2 | 62.5% | 62.5% | 15.33 | 15.33 |
| mixed | 3 | 57.4% | 62.0% | 21.50 | 14.33 |
| mixed | 4 | 60.4% | 61.8% | 26.67 | 13.33 |
| treasure | 2 | 61.1% | 59.7% | 15.17 | 15.17 |
| treasure | 3 | 58.3% | 61.1% | 21.33 | 14.33 |
| treasure | 4 | 51.4% | 56.2% | 26.67 | 13.33 |


| Policy | Original rescue rate | Tuned rescue rate | Original mean secured items | Tuned mean secured items | Original / tuned direct marine losses |
|---|---:|---:|---:|---:|---:|
| mixed | 59.9% | 62.0% | 1.94 | 1.67 | 9 / 1 |
| treasure | 55.9% | 58.6% | 3.06 | 2.56 | 12 / 3 |

All 72 matches completed with no unresolved crew. The mean round counts
were unchanged for each player count (2: 7.67; 3: 7.17; 4: 6.67).
Tuned fleet matched or improved aggregate rescue performance for five of the
six policy/player-count comparisons. Two-team treasure-focused results
decreased by 1.4 percentage points; three- and four-team results improved.
The script used 117 emergency approaches across the 36 tuned matches
(53 mixed, 64 all-treasure). A total of 21 direct marine losses in original
matches became 4 in tuned matches; other sources of loss remained possible.

The lower treasure recovery (mixed 1.94 to 1.67, all-treasure 3.06 to 2.56)
is a tradeoff to watch. The script prioritizes urgent swimmer pickup and
does not model repeat deposit/return expeditions. It is a heuristic with
limited tactical use, not a human-equivalent AI. This paired comparison
evaluates the combined profile, not an isolated causal estimate for each
individual rule. Different marine spawn positions may result from the
extra initial boats. The scheduled frequency reduction also does not mean
a crew cannot be hit on another expedition's turn.

## Acceptance criteria

Play 2-, 3- and 4-team human games using each profile, especially purposeful
treasure trips, contested shared helms and emergency swimmer pickups.
Confirm that the additional boats do not eliminate interesting competition,
quiet turns do not feel too safe, and vessel service/steering remains tactical.
Review the acceptance checklist for exact verification of dispatch costs and
marine phases before merging. Keep this candidate reversible if human
playtesting favors a different combination of pressure and accessibility.
