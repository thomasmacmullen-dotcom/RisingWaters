# Beta 1 Update 1: character and treasure balance report

## Design

The accepted Standard pace remains 5 AP per team turn (6 with Rally), with a
rise every 4 rounds and the original Great Surge warning/final-round rules.
Crew balance is independent: `--crew-balance tuned` (desktop default) or
`--crew-balance beta1` (original values). See the main README for the full
comparison. The tuned profile raises Scout rescue from 3 to 4 and reduces
Researcher rescue from 6 to 5, removes the Researcher's per-artifact premium,
raises the Observatory Relic from 4 to 5, and increases targeted medical aid
from 1 to up to 2 reserve (cap 4). The Researcher remains the only two-cargo
specialist, and retains adjacent discovery/excavation and extended recovery.
The Medic's passive entry bonus remains unchanged.

## Matched scripted comparisons

Six seeds (7, 12, 42, 99, 314, 2026), 2/3/4 teams, both crew profiles,
Standard pacing, hazards enabled, two policies: 72 total matches.

```powershell
python tools/playtest.py --seeds 7 12 42 99 314 2026 --players 2 3 4 --pace standard --crew-balance beta1 tuned --strategy mixed --json mixed.json
python tools/playtest.py --seeds 7 12 42 99 314 2026 --players 2 3 4 --pace standard --crew-balance beta1 tuned --strategy treasure --json treasure.json
```

The mixed policy assigns rescue-first and nearby-treasure teams by seed
parity and team order. All-treasure uses the nearby-treasure policy for every
team. Both profiles use the same simple policy implementation; unlike the
original Beta 1 pacing report, it incorporates rescue values, actual cargo
prices and emergency medical aid opportunities. This is not an optimized AI.

| Policy | Crew balance | Matches | Mean rounds | Rescue % | Mean secured artifacts | Mean artifact points | Mean total points |
|---|---|---:|---:|---:|---:|---:|---:|
| mixed | beta1 | 18 | 7.17 | 59.9% | 1.94 | 5.83 | 66.11 |
| mixed | tuned | 18 | 7.17 | 59.9% | 1.94 | 5.11 | 68.06 |
| treasure | beta1 | 18 | 7.17 | 55.9% | 3.11 | 10.28 | 66.89 |
| treasure | tuned | 18 | 7.17 | 55.9% | 3.06 | 9.06 | 67.67 |

All 72 matches completed with no unresolved crew. The mean round count and
aggregate rescue fraction were unchanged within each paired policy.

### Artifact and rescue results by role (all-treasure policy)

| Role | Deployed per profile | Beta 1 rescued | Tuned rescued | Beta 1 items | Tuned items | Beta 1 artifact points | Tuned artifact points |
|---|---:|---:|---:|---:|---:|---:|---:|
| Scout | 162 | 74 | 76 | 15 | 15 | 37 | 39 |
| Engineer | 54 | 38 | 37 | 4 | 4 | 9 | 9 |
| Medic | 54 | 34 | 33 | 5 | 6 | 13 | 15 |
| Researcher | 54 | 35 | 35 | 32 | 30 | 126 | 100 |

The Researcher still secured the most artifacts in both profiles (32 vs. 30)
despite removal of the automatic premium. Their artifact point share was
126/185 (68.1%) under Beta 1 and 100/163 (61.3%) under tuned. This is encouraging,
not proof of competitive balance. Scouts account for three of the six crew
slots; per-role deployment denominators differ accordingly.

## Limitations and next human tests

- Scripted rescue priorities are heuristic rather than adversarial; games
  do not represent human strategy, and the mixed policy's team positions
  are not perfectly counterbalanced by the chosen seeds.
- The policy looks for nearby discovered treasure but does not bank and
  return for another expedition. Engine acceptance checks cover permanent
  deposits, repeat trips and loss, but their competitive value needs human play.
- Emergency medical aid occurred only once in each mixed-profile group and
  never in all-treasure games; targeted engine tests establish the revised
  benefit and cap, not practical frequency or optimality.
- Absolute scoring totals change by design. Compare decisions, rescues,
  secured items and enjoyment rather than declaring a profile better merely
  because total points rose.
- Play two matched human games with each profile, including one deliberate
  repeat-deposit strategy and one rescue-first approach. Check whether the
  Scout rescue reward matters, the Researcher remains useful, and medical
  aid feels worth spending 1 AP. Then evaluate boat and hazard balance.
