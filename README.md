# Rising Waters

**Version 0.4 Alpha 1: Main Menu (development candidate)**

The latest stable release remains **v0.3: Core Gameplay**.

[![Engine tests](https://github.com/thomasmacmullen-dotcom/RisingWaters/actions/workflows/tests.yml/badge.svg)](https://github.com/thomasmacmullen-dotcom/RisingWaters/actions/workflows/tests.yml)

[Development roadmap](ROADMAP.md) | [Changelog](CHANGELOG.md) | [Acceptance checklist](docs/acceptance.md) | [Windows and PyCharm setup](docs/quickstart.md)

Rising Waters is an original 3D island evacuation strategy game made in Python with Ursina.
The island erodes and submerges during play, while predictable ocean events continually change navigation routes. Each expedition carries limited-use rescue equipment and competes for public rescue points and objective bonuses. Players can direct localized coastal erosion during a dedicated turn phase. Ordinary submerged land hexes reveal hidden discoveries that can change the rescue plan. Three roaming marine creatures add predictable tactical hazards and vessel hull damage. Competing expeditions share vessels through dynamic helms, cooperative maintenance, transfers and deliberate abandonment. Recoverable field notes introduce preparation abilities and defensive reactions. Six crew members per team share four specialized roles with distinct tactical strengths and can deliberately enter coastal water. Expeditions may excavate or salvage artifacts and earn extra points by delivering their cargo to rescue stations. As flooding reaches a hidden critical threshold, the Great Surge gives every surviving expedition one final round to evacuate.

![A minority expedition servicing a contested vessel](docs/shared_helm_preview.png)

![A shared helm after a passenger transfer](docs/shared_tie_preview.png)

![Four-team tied helm](docs/shared_four_way_preview.png)

![Deliberate abandonment targeting](docs/shared_abandon_preview.png)

![Next creature and its navigable range](docs/marine_preview.png)

![Disabled vessel with repair controls](docs/hull_preview.png)

![Recovery targeting on the submerged supply cache](docs/discovery_preview.png)

![Actual four-team match in the coastal collapse phase with eligible coastline highlighted](docs/coastal_collapse_preview.png)

![Immediately submerged coastal hex and stranded crew in the ocean activity phase](docs/coastal_submerged_preview.png)

![Crew specialization guide](docs/crew_guide_preview.png)

## v0.4 Alpha 1: Main Menu

![Main menu](docs/main_menu_preview.png)

![New expedition configuration](docs/new_game_preview.png)

Launch with `python main.py` (no command-line parameters required). Choose New
Game, Controls & Help, or Quit. New Game provides a seed field and random seed
button, two to four teams, independent pace, crew and fleet profiles, Full Hazards
or Calm Practice, and manual or auto-fill deployment. Standard, Tuned and Rescue
Fleet are the accepted v0.3 defaults. Begin Setup opens the actual board; F fills
remaining placements and Enter begins the match. Auto-fill also waits for Enter.

Esc closes the current gameplay panel first. Otherwise it opens a confirmation
screen, which pauses and hides the board; Continue Playing restores the same
match, while Return to Menu discards it. The menu retains configuration choices,
but never retains match progress. Quit exits from the title screen.
`--direct` bypasses the menu for manual setup; `--auto-deploy` and `--start`
continue to bypass it with their original semantics. Launch flags initialize menu
choices when it is shown, and additional diagnostic rule flags remain active.

This alpha focuses on the application flow and presentation. No gameplay or
balance rules have changed. Version 0.3 remains the published stable baseline
until this candidate passes desktop acceptance. There is no AI opponent, saved
match, standalone installer or network play yet. See [Alpha 1 acceptance](docs/acceptance.md#v04-alpha-1-main-menu).

## Stable core gameplay baseline

Version 0.3 establishes Standard pace, tuned crew balance and tuned fleet balance
as the stable gameplay baseline. It includes release candidate launch diagnostics,
safer restart confirmation, expanded regression checks and the fresh-install
guide. No rules or balance changes were made after RC1.
This is a source-based, local, shared-screen strategy game for 2–4 players.
Broader competitive human playtesting remains ongoing.
See [release readiness and validation](docs/acceptance.md#v03-rc1-release-readiness)
and the [development roadmap](ROADMAP.md).

## Beta 1 Update 2: Fleet and hazard balance

The default desktop game uses the tuned fleet profile alongside the previously
accepted Standard pace and tuned crew values. No change to boat capacity,
helm ownership, creature movement/damage, flotation, treasure prices, objectives,
coastal erosion, tide timing or the full Great Surge final round.

| Teams | Crew | Original starting boats / seats | Tuned starting boats / seats | Original marine slots/round | Tuned marine slots/round |
|---:|---:|---:|---:|---:|---:|
| 2 | 12 | 3 / 12 | 3 / 12 | 2 | 2 |
| 3 | 18 | 4 / 16 | 5 / 20 | 3 | 2 |
| 4 | 24 | 5 / 20 | 6 / 24 | 4 | 2 |

The added neutral boat starts at a deterministic coastal location, without
moving any of the original vessels or crew. Seats remain limited to four and
boats are still shared. Additional vessels discovered during play are unchanged.

**Emergency dispatch:** during Maneuver, an empty neutral craft costs **1 base
AP** instead of 2 for the final move that brings it adjacent to one of the
active team's swimmers, starting exactly two hexes away. If already adjacent to
any friendly swimmer, no discount applies. Other repositioning remains 2 base
AP; hull and storm surcharges, blocked destinations, boarding costs and helm
rules are unchanged. Discount applies only with shared-vessel rules enabled.

**Marine cadence:** at most two creature activations are scheduled per round,
regardless of team count. In round 1, teams 1 and 2 are scheduled with three
teams, or teams 1 and 3 with four teams. The schedule shifts one team slot per
round; across a full rotation all teams have equal scheduled slots. Quiet
turns still include all four phases and ordinary erosion, weather and tide.
The next creature does not change until an activation occurs. Resolved teams
are skipped and their unused scheduled slots are not reassigned. The HUD
shows whether a creature will activate this turn or an upcoming creature on
a quiet turn. M range highlights only on scheduled turns.

```powershell
python main.py --seed 2026 --players 4 --start
python main.py --seed 2026 --players 4 --start --fleet-balance beta1
python tools/playtest.py --pace standard --crew-balance tuned --fleet-balance beta1 tuned --strategy mixed --seeds 7 12 42 99 314 2026 --json fleet-balance.json
```

Fleet, crew and pacing profiles are independent; resets retain the selection.
Classic-turn desktop practice retains the original fleet and disables creatures.
See the [fleet and hazard balance report](docs/beta1_update2_balance.md) and
[acceptance checklist](docs/acceptance.md#beta-1-update-2-fleet-and-hazard-balance).
These tuned values remain provisional pending human playtesting.

## Beta 1 Update 1: Character and treasure balance

Standard pacing is unchanged. The desktop default now uses the tuned crew
profile; the complete Beta 1 point and medical-aid rules remain available via
`--crew-balance beta1`. Profiles are independent of pacing and survive resets.

| Rule | Beta 1 | Tuned (default) |
|---|---:|---:|
| Scout rescue | 3 | 4 |
| Engineer rescue | 4 | 4 |
| Medic rescue | 5 | 5 |
| Researcher rescue | 6 | 5 |
| Bronze Seal | 2 | 2 |
| Tideglass Map | 3 | 3 |
| Observatory Relic | 4 | 5 |
| Researcher bonus per secured item | +1 | 0 |
| Medical aid (1 AP, cap 4) | +1 | +2 |
| Maximum crew + objective points | 36 | 38 |

The Researcher still detects adjacent treasure, excavates from adjacent dry
land, recovers floating items within two hexes, and carries two artifacts.
The Medic's personal water-entry bonus remains +1; only targeted aid changes.
All six crew slots, objective bonuses, artifact distribution, deposits, vessel
rules, tide pacing and Great Surge mechanics remain unchanged.

```powershell
python main.py --seed 2026 --players 2 --start
python main.py --seed 2026 --players 2 --start --crew-balance beta1
python tools/playtest.py --pace standard --crew-balance beta1 tuned --strategy mixed --seeds 7 12 42 99 314 2026 --json crew-balance.json
```

See [Update 1 balance report](docs/beta1_update1_balance.md) and the
[acceptance checklist](docs/acceptance.md#beta-1-update-1-character-and-treasure-balance).
Tuned values are provisional pending human playtesting.

## Beta 1: Gameplay balancing

The default desktop match uses **Standard** pacing. The old rules remain
available for direct comparisons using the same island seed and roster.

| Rule | Alpha 8 | Beta 1 Standard |
|---|---:|---:|
| Base AP per team turn | 4 | 5 |
| With Rally Orders | 5 | 6 |
| Rounds between tide level increases | 3 | 4 |
| Hidden Great Surge threshold | 45–60% | 45–60% |
| Full final round | Yes | Yes |

The HUD identifies the profile and uses its actual AP budget and tide countdown.
Player-selected erosion, round-end flotation and drift, equipment and boat
capacity are unchanged by pacing. Marine cadence is controlled by the fleet profile. Crew and artifact scoring
are controlled independently by the crew balance profile. Resetting retains the selected pace. Classic turns
intentionally retain Alpha 8 AP and tide timing.

```powershell
python main.py --seed 2026 --players 2 --start
python main.py --seed 2026 --players 2 --start --pace alpha8
```

The original headless pacing comparison remains available:

```powershell
python tools/playtest.py --seeds 7 12 42 99 314 2026 --json playtest.json
python tools/playtest.py --strategy rescue --no-hazards
```

See [Beta 1 balance report](docs/beta1_balance.md) for results, limitations
and the manual test plan. This is a development-only scripted benchmark, not
an in-game AI opponent. Direct Python callers of Match or Tide retain the historical pacing defaults
unless they explicitly pass STANDARD or the desired interval. Direct Match
callers also retain the baseline crew profile unless they pass TUNED.

![Beta 1 Standard pacing on the board](docs/beta1_standard_preview.png)

## The Great Surge (Alpha 8)

The Great Surge is an island-wide terminal emergency. It adds a deadline to
treasure expeditions without removing the ordinary rescue, tide, movement or
four-phase turn rules.

| Island condition | Flooded land | Effect |
|---|---|---|
| Stable | 0–34% | Normal operations |
| Unstable | 35–44% | Amber stability warning |
| Critical | 45–60% (until trigger) | The hidden catastrophe threshold may be reached |
| Warning | Threshold reached | Finish the current round; next round is the last |
| Final round | One full round | Every unresolved team gets its usual turn |
| Great Surge | End of final round | Terminal loss of all unresolved crew and vessels |

The seed chooses an independent, hidden integer threshold from 45% to 60%.
The HUD shows the flooded percentage (rounded down), risk stage, and public
deadline after the trigger. Both player-selected collapse and round-end
natural flooding count. A mid-round warning never ends the game before other
teams have had their turn. A natural flood at the round boundary starts the
full final round immediately. The deadline cannot be extended by later flooding.
Fully resolved teams are skipped as usual; the game can finish early if all crew
are rescued or lost before the scheduled surge.

When the final round ends, the catastrophic flood submerges every remaining
island hex and destroys all vessels. Everyone still aboard, swimming, or on
land is lost; ordinary flotation and protective equipment cannot stop it.
Unclaimed artifacts and supplies disappear, undelivered cargo earns nothing,
and all rescue stations, previously evacuated crew and banked treasure remain
safe. Normal scoring and tie-breaks determine the winner. No new supply or
salvage opportunities spawn during the terminal flood.

![Great Surge approaching](docs/surge_warning_preview.png)

![Final round alert](docs/surge_final_round_preview.png)

![Island after the Great Surge](docs/surge_board_preview.png)

![Great Surge final standings](docs/surge_results_preview.png)

The default, structured, rising-tide game enables the catastrophe. Use
`--no-catastrophe` to practice the prior gradual-flood rules. Calm mode and
classic turns automatically disable it. Forecast timing, visual effects and
evacuation pacing will be evaluated in Beta 1. This first version uses a
warning banner and immediate board transformation; cinematic waves, sound,
and tremors are deferred.

## Expanded expedition roster (Alpha 7 Update 1)

Every team deploys six crew: three Scouts, one Engineer, one Medic and one Researcher.
Existing character IDs remain unchanged; Scout 2 and Scout 3 occupy the two new slots.
All three Scouts have the same movement and survey abilities.

| Teams | Total crew | Crew per team |
|---:|---:|---:|
| 2 | 12 | 6 |
| 3 | 18 | 6 |
| 4 | 24 | 6 |

Compact tags **SCT1**, **SCT2** and **SCT3** distinguish the Scouts.
Selected and hovered labels show the team color/name and numbered Scout name.
The setup HUD tracks six placements per team; the final expedition objective
requires rescuing all six. The Field Survey objective still requires any
one Scout plus the Researcher, and awards its bonus only once.

The shared four-AP maneuver budget, four-seat boats, starting fleet, terrain,
equipment, artifact distribution and tide timing are unchanged for this update.
Those balance parameters will be revisited after larger-team playtesting.

![Expanded crew and numbered Scout labels](docs/expanded_crew_preview.png)

## Quick start

Use Python 3.12 (recommended and tested) with Ursina 8.3.0. See the [fresh setup guide](docs/quickstart.md) for an isolated environment.
Run `python main.py --version` to check the build before opening a window.
Extract the ZIP, open the RisingWaters directory in PyCharm, and run:

```powershell
python -m pip install -r requirements.txt
python main.py
```

Choose New Game and Begin Setup, or run `python main.py --players 2 --start` for immediate play.
Press Enter to advance through each phase, not to skip the entire turn. In Coastal Collapse,
click a highlighted eligible hex and press Enter to apply stress. During Ocean Activity,
press Enter to activate the forecast creature if scheduled, resolve the turn and advance. With two players, eight completed turns
(four rounds in Standard; six turns with Alpha 8 pacing) cause the first automatic water-level rise, but player-selected
coastal collapse can flood land earlier. To manually choose deployment, run
`python main.py --direct` or choose manual deployment in New Game, place crew with Space, fill remaining slots with F and press Enter.

Optional flags: `--direct` (skip the main menu), `--pace standard|alpha8`, `--crew-balance tuned|beta1`, `--fleet-balance tuned|beta1`, `--seed 42`, `--players 2|3|4`, `--auto-deploy` (fill setup but wait to start),
`--start` (fill and start), `--no-events` (keep both forms of erosion, disable ocean
weather events, but still permit creatures), `--no-creatures` (disable mobile threats), `--no-discoveries` (keep phase structure and flooding without discoveries), `--no-tactics` (restore the Alpha 4 discovery distribution), `--no-specializations` (restore Alpha 5 crew abilities and movement), `--no-catastrophe` (retains gradual flooding without a terminal surge), `--no-artifacts` (disable artifact recovery and scoring), `--legacy-vessels` (Alpha 3 open-helm rules, no direct transfers or voluntary abandonment), `--calm` (disable all flooding, weather and marine threats), and
`--classic-turns` (the v0.2 Alpha 4 turn flow, with automatic tide only and one Enter
per turn). Structured turns are the default, including in calm mode.

## Four-phase turns

Each unresolved team follows the same sequence. The active phase (1/4 through 4/4)
and contextual controls are displayed on the board.

| Phase | What the player does | Completion |
|---|---|---|
| 1. Preparation | Inspect crew, equipment and forecast. Play one held Preparation note or configure defensive notes. No moves or equipment use yet. | Enter begins Maneuver |
| 2. Maneuver | Spend up to five action points (six with Rally Orders; four/five in Alpha 8 pacing) on movement, boarding, rescue, gear, supply and artifact recovery, treasure deposits, vessel repair, transfers, deliberate water entry and crew specialties. Unused AP are forfeited when leaving. | Enter begins Coastal Collapse |
| 3. Coastal Collapse | Select one eligible coastal hex and confirm a point of structural damage. | Click highlighted hex, then Enter; if none exist, Enter skips |
| 4. Ocean Activity | Review the next creature, weather forecast and collapse outcome. | Enter activates a creature if scheduled and advances to next team; normal tide and drift resolve only at round wrap |

A player cannot move crew or activate gear outside Maneuver. A coastal choice is
required when eligible targets exist. Selecting an ineligible hex, merely
clicking a valid hex, or pressing Enter without a valid selection does not
change the terrain. When no coastal target is available, the phase is skipped
with Enter. Opening the scorecard, field-note inventory or forecast cannot change the phase or award AP. Playing Rally Orders changes the AP budget.
Completed teams are skipped, and if the last unresolved crew is rescued during
Maneuver, the match ends immediately rather than forcing pointless later phases.

### Player-selected coastal erosion

- Eligible hexes are dry land adjacent to ocean or to a previously submerged
  hex, at an elevation no higher than the current water level plus one.
  At tide level 0 this means exposed lowlands. As the tide rises, higher
  coastal land becomes eligible. Inland land and rescue stations are protected.
- Each active team applies exactly **one integrity point** of stress per turn,
  independently of the automatic round-end tide. Integrity greater than one
  is weakened but remains land; integrity zero immediately becomes navigable water.
- Targeted hexes may hold friendly or rival crew. When a selected hex submerges,
  its occupant becomes a swimmer immediately, with normal flotation (or three
  phases with a prepared Life Jacket). As with natural flooding, the initial
  flotation reserve is not drained at the imminent round-end tide.
- One coastal stress never cascades directly to neighboring hexes. A later team's
  coast choice may use the changed coastline, and the normal tide evaluates
  exposure anew at round end.
- Cyan inner rims indicate eligible hexes that will weaken but remain dry.
  Orange inner rims indicate hexes that will immediately flood if confirmed.
  The tile inspector previews the exact integrity change. Pink outer rims
  remain the automatic-tide forecast.

**Try it:** Start the game, press Enter from Preparation, press Enter from
Maneuver, then click an orange coastal hex. The inspector shows the pending
collapse. Press Enter to confirm. The tile sinks immediately, the phase changes
to Ocean Activity, and the next Enter hands control to the next active team.

## Discoverable supplies

Each of the 61 land hexes holds a secret discovery, assigned when the expedition
starts by a seeded shuffle independent of terrain generation. A hex reveals its
discovery once, when it submerges through either coastal stress or the natural
tide. Weakening a hex does not reveal it. Dry tiles never display the hidden
contents; inspect submerged tiles for the revealed result. The same seed gives
the same discoveries for repeatable playtesting.

| Discovery | Count | Effect |
|---|---:|---|
| Supply cache | 18 | Floating crate containing one predetermined rescue equipment item. |
| Abandoned vessel | 3 | A new neutral rescue boat appears in the flooded hex or an adjacent clear water hex; no spawn if none is available. |
| Emergency provisions | 10 | Newly stranded crew immediately receive +1 flotation (maximum 4). Otherwise a floating pickup remains. |
| Floating wreckage | 9 | Local obstacle blocks swimming, sailing, dispatch and drift into the hex through the end of the following round. Actors already there may leave. |
| Equipment salvage | 8 | Recover one depleted equipment item to 1 stock; the first depleted type in equipment-list order is chosen. |
| Tactical field notes | 10 | Two copies of each of five one-use tactical abilities. |
| Nothing | 3 | No benefit or obstacle. |

### Recovering a floating item

1. During Maneuver, select your crew or a vessel carrying at least one of your crew.
2. Press **G** to highlight eligible pickups within one hex (including the actor's own hex), or within two hexes when selecting your Researcher.
3. Click a gold-highlighted hex to recover the item for **1 AP**. Press G again to
   cancel and return to movement, or C to clear the selection.
4. A cache increases its equipment stock by one, up to 2 per equipment type.
   Equipment salvage restores one depleted stock. Floating provisions can only
   be recovered by a swimmer with less than 4 flotation.
5. Unrecoverable or out-of-range pickups remain available for later turns; they
   are not consumed by invalid attempts. Unclaimed supplies remain where found.
   Crates are gold (cache), violet (salvage), turquoise (provisions), or blue (field notes).
   Wreckage is marked with crossed timbers and an amber rim.

Discoveries are public once revealed and may benefit any eligible expedition,
not necessarily the team causing the flood. Empty boats cannot recover items;
any team with crew aboard can recover supplies, even without helm rights. Wreckage is independent of
ocean-event debris, including when `--no-events` is used. Discoveries are disabled
in calm or classic-turn practice. The counts, capacity and durations are initial
playtest balance choices. Abandoned vessels never spawn on a creature hex. A catastrophic finale is not included.

## Tactical field notes (Alpha 5)

Recover blue crates using **G** in Maneuver. A team can hold up to four notes
total; unclaimed notes remain on the water if the team's hand is full.
The new seeded distribution replaces ten formerly empty discoveries without
moving any existing supplies, boats or wreckage. Every team starts with no
notes, so nothing can be played before the first recovery.

Press **T** to open the active team's field-note inventory. Review it in any
active phase, but play or change defense settings only during Preparation.
Click the relevant button (or press 1-5 inside the panel). Press T or Esc to
close. For a targeted ability, click a blue-highlighted hex on the board; C
cancels targeting without consuming the note. T reopens the panel.

| Note | Use | Effect |
|---|---|---|
| Rally Orders | Preparation | Increases the current turn's maneuver budget by 1 AP (Standard 5 to 6). |
| Route Plan | Preparation | Select your own unresolved crew on land or in water. Their next move that normally costs 2+ AP costs one less, minimum 1 AP. Unused discount expires at turn end. |
| Wreckage Clearance | Preparation | Removes one discovered wreckage obstacle within two hexes of your own unresolved crew, including crew aboard a vessel. |
| Rescue Beacon | Automatic reaction | Cancels one Reef Stalker attack on your swimmer. |
| Hull Brace | Automatic reaction | Cancels one Leviathan hit on a staffed vessel with fewer than two hull strain. |

Only one Preparation note can be played per turn, at no AP cost. A field
note recovered during Maneuver cannot be used as a Preparation note until
a later turn. Invalid or cancelled targeting does not spend it. Defensive
notes start armed and can be held or re-armed in Preparation without using
the preparation slot. An armed note may trigger on any team's turn, including
the turn it is recovered; its team must own the targeted swimmer or have crew
aboard the attacked vessel. A Storm Kit takes priority over Hull Brace; if
multiple teams have armed Hull Braces, helm teams in setup order have first
priority, then other represented teams in setup order. Only one note is spent
per attack. Reactions do not fire when marine hazards are disabled. The Ocean
Activity report names the defense used. Unclaimed notes and held notes have no
score value yet. The hand limit, distribution and effects are provisional
playtest choices.

`--no-tactics` restores the Alpha 4 discovery deck (13 empty discoveries).
Notes are also disabled when discoveries are unavailable (including calm and
classic-turn practice).

![Tactical field notes panel](docs/tactics_panel_preview.png)

![Route Plan target selection](docs/tactics_target_preview.png)

## Mobile marine hazards

Three original marine creatures begin on separate seeded coastal water hexes.
The same seed and player count produce the same setup and repeating, shuffled
activation order. The left Ocean Activity panel lists the next creature;
its hex has a white halo. Select a creature's tile to inspect its species and
speed, and press **M** to show or hide small pink reachable-water rings.
The range is an indication of possible travel, not an attack prediction.

| Creature | Max travel per activation | Behavior |
|---|---:|---|
| Reef Stalker (green) | 2 hexes | Pursues a swimmer and consumes one flotation unit when adjacent. Reserve reaching zero loses the crew. Passengers aboard vessels are not targets. |
| Great Leviathan (purple) | 1 hex | Pursues staffed boats first, then empty boats; applies one hull strain when adjacent. If no reachable boat is sensed, its wake may push an adjacent swimmer instead. |
| Giant Manta (cyan) | 3 hexes | Pursues swimmers or staffed vessels and pushes one adjacent target a single clear hex away. It does not cause direct damage. |

- **One automatic activation** happens on each scheduled Ocean Activity
  phase, before next-team selection and before round-end tide/drift if the
  round wraps. Tuned schedules two rotating team slots per round; the optional
  Beta 1 fleet profile schedules every active team. No activation occurs
  during movement, inspection or forecast views. Creatures are not player-controlled.
- A creature pursues appropriate targets it senses within five hexes using
  paths of up to five water steps to a neighboring attack position; deterministic
  shortest paths and stable target/coordinate ordering resolve ties.
  The species moves at most its own travel limit and encounters at most one
  target, only if adjacent after movement.
- Without an eligible reachable target, a creature investigates the latest
  coastal or natural submergence when reachable, otherwise makes a seeded
  one-hex patrol. Each natural tide resets the latest-flood cue.
- Creatures cannot enter dry land, stations, wreckage, live debris, other
  creatures, boats or swimmer hexes. Creature-occupied hexes obstruct
  navigation and forced drift. Creatures can coexist with floating supply
  crates (the creature does not consume them).
- Forced pushes never enter occupied, blocked, dry, station or off-board hexes.
  If there is no clear water farther from the creature, the target stays put
  without damage. A displaced boat carries all passengers.
- Life Jackets, rafts, and provisions increase swimmer reserve, useful against
  Stalkers. A Sea Anchor protects from Manta displacement in addition to weather
  drift; a Storm Kit prevents one Leviathan strike on its vessel this turn.
  These gear uses are available during Maneuver if the corresponding creature
  is forecast to activate, even without a matching weather condition.

### Vessel hull condition and repair

All starting and discovered vessels have sound hulls (strain 0).

| Hull strain | Effect |
|---:|---|
| 0 | Normal maneuver costs. |
| 1 | Amber hull rim; +1 AP for any voluntary sail or dispatch. |
| 2 | Red hull rim; cannot voluntarily sail or dispatch until repaired. |

Hull damage never directly sinks a boat or harms its passengers. Disabled
vessels can still drift, be displaced, board/disembark, and evacuate normally.
During Maneuver, select a vessel carrying at least one of your crew and press
**H** to repair one strain point for **1 AP**, or **0 AP** for the first repair by a team with its Engineer aboard that turn. A second repair restores a
fully disabled vessel to normal. Empty boats must be boarded to repair them.
Any team with a passenger aboard can repair a shared vessel, even if another expedition controls the helm.

The combination of empty dispatch, hull strain and storm surcharge can cost
4 AP; red-pink movement rims indicate a four-point move. The hull inspector
shows repair availability. Creature movement speeds, five-hex sense
range, 1 AP repair, and maximum hull strain 2 are provisional alpha balance
decisions. Use `--no-creatures --legacy-vessels` for Alpha 2 behavior; calm and classic modes
also disable creatures.

## Crew identity and highlighting (Alpha 6 Update 1)

Crew carry compact, high-contrast role tags on the board:

| Tag | Role |
|---|---|
| SCT1 / SCT2 / SCT3 | Scout 1 / Scout 2 / Scout 3 |
| ENG | Engineer |
| MED | Medic |
| RES | Researcher |

The tag has a colored strip matching its expedition's team color. Hovering a
land or water crew member expands the tag to the full team and role name.
Clicking to select or inspect a crew member displays a gold-outlined full name
and a prominent role heading in the tile inspector. While steering a vessel,
its passengers' compact tags are hidden to avoid crowding; select a passenger
with Tab to show that passenger's full role label, inspector heading and ability
hints. The full-name label follows the active crew through ordinary movement,
swimming and boarding. Labels are non-interactive and do not consume AP or
alter legal moves. When tags would overlap, the selected crew receives priority;
compact tags may be suppressed in dense areas or beyond the visible board.
The I crew guide includes role abbreviations.

![Selected explorer with full role heading and compact board labels](docs/crew_identity_preview.png)

![Selected boat passenger's role label](docs/passenger_identity_preview.png)

## Crew specialization (Alpha 6)

Each crew role has its own gameplay strengths. Their rescue point values and
existing objective bonuses are unchanged.

Press **I** in setup or during the match to open the crew guide. During Maneuver
select an unresolved member of your team. For an active specialty press **K**
and click a turquoise-highlighted eligible target. Press K or C to cancel without
spending AP. The selected crew's abilities are visible in the tile inspector;
Tab cycles the selected boat and your own passengers. Passive abilities require
no additional activation. 

| Role | Ability | Details |
|---|---|---|
| Scout (4 pts) | Trail sense | Uphill walking costs 1 AP (instead of 2). Any Route Plan discount remains unused if a move already costs 1 AP. |
| Scout | Survey (K, 1 AP) | While on dry land, inspect one adjacent unsurveyed dry land hex's hidden discovery. The result stays in the active team's private inspector knowledge until submergence. No item is revealed publicly or collected; the discovery remains in the deck. |
| Engineer (4 pts) | Hull expertise (H) | Select a damaged vessel carrying your Engineer. One hull strain is repaired for 0 AP once per team's turn, even at 0 remaining AP or without helm control. Further repairs cost 1 AP; the free repair does not carry forward. |
| Engineer | Reinforce (K, 1 AP) | While on dry land, restore 1 integrity to adjacent damaged, dry land, never above its original stability. Already flooded or undamaged tiles are not targets. |
| Medic (5 pts) | Water survival | Whenever entering water, starts with 3 flotation instead of 2, or 4 with a prepared Life Jacket. Swimming between water hexes does not reset reserve. |
| Medic | Medical aid (K, 1 AP) | Restore up to 2 flotation to a different friendly swimmer on an adjacent hex, up to the cap of 4. Aid works from land, a boat, or while swimming. |
| Researcher (5 pts) | Extended recovery (G, 1 AP) | Select the Researcher directly to recover an eligible floating pickup within two hexes. If aboard, use Tab to select the Researcher instead of the boat. The vessel's own recovery range remains one hex. |

Survey knowledge is private to the active team in the UI. In hot-seat play,
players should still avoid looking at an opponent's turn. Survey does not
change the seeded discovery or its position. Survey requires discoveries.
Reinforcement requires active flooding. All specializations are optional with
`--no-specializations`, which also disables deliberate shore entry; classic
turn practice disables them automatically. Calm mode permits movement practice,
but there are no discoveries or active tide to survey/reinforce.

The crew guide is always a reference, including in disabled modes. Normal
specialty actions cost 1 AP, can be repeated while eligible, and do not count
against the separate Preparation-note limit. The Engineer's free hull repair
does not use its reinforcement action or the Preparation slot. The Researcher also
has specialized artifact recovery abilities, described below.

![Scout survey targeting](docs/crew_specialty_preview.png)

## Treasure and artifact recovery (Alpha 7 Update 3)

Twelve unique artifacts are distributed during procedural island generation,
with the same sites for the same seed. Four of each type prefer their respective
elevation band (another dry location is used if needed).

| Artifact | Preferred terrain | Tuned secured points | Beta 1 / Researcher |
|---|---|---:|---:|
| Bronze Seal | Lowlands | 2 | 2 / 3 |
| Tideglass Map | Grasslands | 3 | 3 / 4 |
| Observatory Relic | Highlands / peaks | 5 | 4 / 5 |

**Treasure is hidden during deployment.** Neither the board nor the tile
inspector reveals artifact sites, even when crew are placed on them. When
deployment locks, all starting positions are explored simultaneously.

- Any crew member discovers treasure by occupying its hex.
- Researchers also reveal treasure on adjacent hexes, including from a vessel
  or while swimming.
- Discovery is free, public to all expeditions, and persists after the
  discovering crew leaves the hex. Recovery is a separate action.
- Gold pedestals with colored gems mark only discovered dry sites. Click a
  revealed hex to inspect its artifact and value.
- Undiscovered treasure cannot be exposed by inspection or J targeting.

![Hidden treasure during deployment](docs/hidden_treasure_setup.png)

![Treasure discovered by a Scout](docs/treasure_discovery.png)

1. During Maneuver, select your own crew member; for a passenger, select the
   vessel and press Tab until the desired crew member is selected.
2. Press **J** to highlight recoverable sites with pale-gold rings.
3. Click a highlighted site. Recovery costs **1 AP**. J or C cancels.
4. Bring the carrier adjacent to a rescue station, aboard a boat or swimming.
   Select the carrier (Tab cycles boat passengers). Choose one of two actions:
   - **P**, then click the gold-highlighted station: deposit all carried artifacts
     for 1 AP, immediately secure the points, empty cargo and remain in play.
     P or C cancels targeting. The crew stays on the vessel or in the water,
     with unchanged flotation, and can return to explore using ordinary
     movement, sailing and disembarking actions.
   - Click the station in normal movement mode: permanently evacuate for 1 AP,
     banking remaining cargo and awarding crew rescue points and objectives.

Deposits award no crew rescue points or rescue objectives, and do not grant a
safe haven or restore flotation. Secured treasure cannot be lost even if the
original carrier later perishes. Undeposited cargo is lost with a lost carrier.
In the optional Beta 1 crew profile, a Researcher retains the +1 bonus per
secured artifact on either delivery path. Tuned uses the same prices for all roles.
Multiple trips are permitted while the character survives; each artifact can
only be secured once.

Ordinary crew carry one artifact and excavate only the site they stand on.
The Researcher carries two and can excavate from adjacent dry land. Any selected crew member may
recover floating artifacts from within one hex, including the same hex.
Researchers can recover from within two hexes. Select a passenger, not the
boat itself, to recover artifacts. Cargo stays with its carrier through
movement, boarding, transfers and water entry; it cannot be transferred.

A submerged unclaimed site becomes publicly visible floating salvage (even if
it was still hidden) until the end of the following round, then sinks permanently. Recover it before the indicated
round expires. The artifact is independent of the hidden supply discovery,
so a hex may contain both; G recovers supplies, J recovers artifacts.

Cargo count appears on the crew's role tag as [1] or [2]; the inspector
shows capacity, cargo names and potential points. Press O to see each team's
secured artifact points and number of artifacts still in transit.
Artifact recovery remains available in calm structured practice; classic turns
and `--no-artifacts` disable it. With `--no-specializations`, Researchers use
ordinary discovery and cargo rules and earn no artifact bonus.

![Artifact excavation targeting](docs/artifact_preview.png)

![Scorecard with secured artifact points](docs/artifact_score_preview.png)

![Deposit targeting from a rescue vessel](docs/deposit_target_preview.png)

![Scorecard after depositing treasure without evacuating](docs/deposit_score_preview.png)

## Expedition scoring

Only crew who permanently evacuate award crew rescue points. Treasure deposits
award artifact points independently. Boarding a vessel,
swimming, using equipment, and surviving on the island do not count as evacuation.
Crew values are public; inspect a crew or select a vessel to see its passengers'
values. The left HUD shows each team's live total and safe/lost counts.

| Crew role | Count | Rescue points each | Total |
|---|---:|---:|---:|
| Scout | 3 | 4 | 12 |
| Engineer | 1 | 4 | 4 |
| Medic | 1 | 5 | 5 |
| Researcher | 1 | 5 | 5 |

Each team has the same four optional public expedition objectives. They reward
different rescue plans without giving any team an inherent scoring advantage.
Bonuses are awarded once, as soon as the conditions are satisfied.

| Objective | Requirement | Bonus |
|---|---|---:|
| Field Survey | Rescue any Scout and Researcher | +3 |
| Response Team | Rescue both Engineer and Medic | +3 |
| Rescue Network | Evacuate own crew at two distinct rescue stations | +2 |
| Full Evacuation | Rescue all six team members | +4 |

A team can earn up to **38 rescue points**: 26 from crew plus 12 from completed objectives
with tuned balance (36 with the original Beta 1 crew profile).
Secured artifacts add extra points on top of that rescue-only maximum.
There is no point deduction for a lost crew member; that member's unearned points
and possible bonuses are simply lost. Progress is calculated from each team's
actual rescued-and-lost crew state, so moving a previously evacuated crew again
or opening the scorecard cannot award duplicate points.

Press **O** during a match to open the live expedition scorecard. It displays
rank, safe/lost counts, base crew points, objective bonuses, secured artifact points, and total points,
as well as each objective's progress (for example, Survey 1/2). A completed
objective shows its earned bonus. O, Esc or Back to game closes the scorecard.
The board and turn controls are paused while it is open.

### Winning and results

A match ends when every crew member is rescued or lost, or when the Great
Surge resolves the remaining crew. The final results screen opens automatically. The team with the highest total wins. Equal totals are
ranked by the greater number of rescued crew; equal points and rescued counts
share victory. A team with permanently deposited treasure can win even if no
crew survives. If every team has zero points, nobody wins.

Review board returns to the finished board without permitting further moves.
Press O to reopen the final results. New expedition starts fresh deployment
on the same seed, with all team scores, objectives, gear and tide reset.
R/N/2/3/4 reset controls remain available after closing results.

These public values and objective bonuses are provisional balance decisions.
No secret values or unique team missions are used in this milestone.

## Rescue equipment

Each team starts with one of each item. Select an appropriate crew member or vessel,
then click an item in the right-hand inventory panel or press its shortcut.
Each successful activation spends **1 AP and one item**. Discoveries can replenish
stock up to 2 per type; unused items remain in the team's inventory between turns. Failed
activations spend neither stock nor AP. Teal buttons indicate usable equipment;
dark buttons show unavailable items. The stock is shown as x0, x1 or x2. ON denotes
an active protection on the selected target. Hover over an item for its effect.

| Key | Item | Target and effect | Duration |
|---|---|---|---|
| 5 | Life Jacket | Own crew on land/on a vessel: equip for +1 flotation at their next stranding. Own swimmer: +1 reserve immediately. | Prepared jacket lasts until first stranding or evacuation |
| 6 | Swim Fins | Own stranded swimmer; swimming moves cost 1 AP instead of 2. Clambering is still 2 AP. | Current team's turn; ends early when leaving water |
| 7 | Emergency Raft | Own stranded swimmer; add 2 flotation phases, up to 4. | Until reserve drains, crew reaches safety, boards or climbs ashore |
| 8 | Sea Anchor | Serviceable boat during a live current or whirlpool, or with next creature Manta; prevents forced drift and Manta pushes. | Until current round ends, even when another team commands the boat |
| 9 | Storm Kit | Serviceable boat during a live storm or with next creature Leviathan; removes storm-entry surcharge and protects from one Leviathan strike. | Current team's turn |

Flotation reserve is capped at **4 tide phases**. Extended reserve (3 or 4) is shown
with a teal flotation ring; 2 is orange; 1 is red. A prepared jacket follows its
crew through land movement and boarding, and is consumed when that crew next
becomes stranded. A jacket or raft cannot be used on a swimmer whose reserve is
already at 4. Swimming does not reset reserve. The raft is an individual flotation
boost, not a new vessel.

Gear does not bypass normal ownership, terrain, occupancy, boarding, or debris
rules. A serviceable boat is neutral (empty) or carries at least one of your crew. Anchors protect the selected vessel even if it is empty; its normal
voluntary movement remains possible. An anchor stays attached to the vessel for
the rest of that round, and still blocks other drift actors from entering its
occupied hex. Forecast-only *weather* hazards do not authorize anchors or storm kits; the
public next marine activation can authorize them. With `--no-events --no-creatures`,
only flotation/swimming equipment is usable. With `--calm`, Life Jackets, anchors and
storm kits are unavailable; Swim Fins and Emergency Rafts can still be used on
eligible swimmers. Deliberate swimming still consumes flotation over successive
rounds even though land does not flood.

**Try it:** Start with the default seed, select one of your own crew on land
and press 5. The inventory decreases, AP drops by one, and the item shows ON.
Use Tab to select your own passengers aboard a shared boat. Once a crew member
is stranded, select them and try 6 or 7. The new flotation reserve is immediately
displayed in the tile inspector.

## Ocean events

The Ocean Events panel shows the active condition and forecasts the next round's
condition. Press **V** to preview the next event's area in pale lilac; press V again
to restore the live view. Forecasting changes only the display, not legal moves.
Live conditions return automatically at the start of a new round.

| Condition | Live map symbol | Effect |
|---|---|---|
| Calm seas | None | No additional ocean effects |
| Strong current | Cyan arrows | Vessels and swimmers drift one hex in the indicated direction when the round ends |
| Storm front | Lavender lightning | Sailing into affected water adds 1 AP; dispatching an empty vessel normally costs 3 AP (2 on an emergency approach), before hull strain |
| Floating debris | Orange crosses | Boats and swimmers cannot voluntarily enter affected hexes |
| Whirlpool | Aqua spiral and inward arrows | Vessels and swimmers are pulled one hex toward the center when the round ends |

Round 1 is always calm. Each subsequent block of five rounds contains each of the
five conditions once, in a seed-dependent order. The current and next event are
deterministic for a given seed and round. With seed 2026, the first six rounds
are calm, current, debris, storm, calm, and whirlpool. Other seeds can differ.

Event areas are selected around the original coast. They are fixed for the round,
and affect only navigable water, including flooded land within applicable zones.
Rescue stations are excluded. Forecast overlays show currently navigable water;
additional hexes may be affected if land floods before the forecast activates.
Storm charges apply only on entry, not boarding, swimming, or departing into clear
water. Existing occupants of debris hexes may leave or board vessels normally.

After the last active team completes Ocean Activity, the tide and flotation losses resolve,
then forced weather drift, then the next weather event activates. Drift is free and carries all
boat passengers. A move into land, a station, an occupied hex (including a creature), or off the board is
blocked. When multiple actors target the same hex, they all stay put. Whirlpool
pull selects a vacant closer neighbor in stable coordinate order, if available.
Drift does not cause direct damage or consume extra flotation. The HUD reports
the number of shifted, blocked and anchor-held actors.

These are provisional balance rules. The goal is tactical route planning rather
than random instant losses.

## The Rising Tide

Each team has six crew and five action points during Standard Maneuver (four in Alpha 8 pacing). At the end of each
complete round, the automatic tide resolves once, after all remaining teams have
completed Ocean Activity. Player-selected erosion occurs separately during Coastal Collapse.

- Water starts at level 0 and rises by one elevation band every **four completed rounds** in Standard (**three** with Alpha 8 or classic turns).
- Only dry land adjacent to natural ocean or already-submerged terrain is exposed.
- If exposed land's elevation is at or below the current water level, it loses integrity:
  `pressure = water level - elevation + 1`.
- Starting integrity is the tile's procedural stability rating. Integrity cannot fall below zero.
- A tile permanently submerges when integrity reaches zero. Its hex becomes navigable water.
- Exposure is evaluated before any terrain changes in that phase. Newly exposed inland land
  is eligible for erosion only on a later tide phase, preventing same-phase chain flooding.
- Rescue stations and vessels remain safe from the tide itself.

Pink rims indicate tiles that will erode during the next tide phase. The tile inspector gives
current integrity, whether the coast is exposed, the predicted erosion and whether the tile
will flood. Submerged hexes appear as lighter teal at sea level. Tile models change immediately;
animated sinking is planned for a later milestone.

## Stranded crew

When a crew member's land hex submerges (from either coastal stress or the automatic tide), the member is stranded in the same hex and
receives **2 tide phases of flotation reserve** (3 with a prepared Life Jacket). A Medic receives one additional point, up to 4. Their orange flotation ring becomes red when
only one phase remains; reserve above 2 is teal. Newly stranded crew do not lose reserve
during the tide phase that stranded them or at the first round-end tide after
player-selected flooding.

- Swimming one adjacent vacant water hex costs 2 AP.
- Clambering from water onto adjacent vacant dry land costs 2 AP.
- Boarding an adjacent vessel with a vacant berth costs 1 AP.
- Reaching an adjacent offshore station from water costs 1 AP.
- A swimmer cannot share a hex with another swimmer or vessel. Vessels approach adjacent
  water hexes and the swimmer boards them. All submerged land can be navigated once vacant.
- Boarding or climbing onto land removes the flotation countdown. Swimming does not reset it.
- On each following tide phase, remaining swimmers lose one reserve. At zero, they are lost and
  removed from play.

Teams whose members are all rescued or lost are skipped in future turns. A match finishes when
every crew member has either reached safety or been lost. The HUD totals safe and lost crew
per team, and final standings are calculated automatically. Further balancing is planned.

## Shared vessel control

Vessels remain neutral public rescue craft with four seats, not permanent team
property. The helm is recalculated immediately from the passengers aboard.

- An empty boat can be dispatched by any active expedition.
- If one team has more passengers than any other *individual team*, it has
  sole steering rights. A 2/1/1 split therefore gives the two-passenger team
  command even though its passengers occupy only half the seats.
- When multiple teams tie for the highest passenger count, every leading team
  may voluntarily steer during its own turn. For example, 2/2 and 1/1/1/1
  splits have joint helms.
- Boarding, transferring, disembarking, abandoning and evacuating change the
  helm immediately. Boats with no passengers return to neutral status. No team
  may move another team's individual crew.
- A minority crew member can still transfer, disembark, evacuate or abandon ship.
  Their team may also repair, activate vessel equipment and recover floating
  supplies as long as one of its crew is aboard. Repair and recovery require
  staffing; neutral empty vessels remain eligible for valid anchor and storm
  kit activations under the existing equipment rules.
- Forced weather drift and marine displacement ignore helm authority; every
  passenger remains on the vessel. Hull strain and active vessel protections
  follow the vessel, while prepared life jackets follow the individual crew.

Inspect a boat to see who has helm rights, your team's access (steer, service
only, or inspect only), each passenger and its hull condition. Color pennants
at the stern indicate the leading team(s), with a pale neutral pennant on an
empty vessel. Clicking your commandable craft selects the boat; clicking a
rival-controlled mixed vessel selects your own passenger first. Tab cycles
through your own passengers and the shared vessel for service.

### Transfers and deliberate abandonment

**Transfer:** During Maneuver select one of your passengers with Tab, then click
an adjacent vessel with an open seat. The transfer costs 1 AP, even if either
boat has a disabled hull. The source and destination stay in position and both
helms update immediately. A prepared life jacket remains with the passenger.
You do not need steering rights on either boat.

**Abandon:** During Maneuver select your passenger, press **B** and then click a
coral-highlighted adjacent empty, navigable water hex. It costs 1 AP. Press B
again to cancel. Water must be free of boats, swimmers, wreckage, live debris and
creatures. There is never an automatic forced jump from an inspection click.
The crew enters water with its normal two-unit flotation reserve (three if a
prepared jacket was consumed; the Medic receives one additional point up to 4); the imminent round-end tide does not drain the
new reserve, though marine threats can still affect the swimmer. All standard
swimming, boarding, clambering and rescue rules subsequently apply. **Shore entry:** Select your crew on dry coastal land, press **B**, and click a
coral-highlighted adjacent clear water hex to enter water for 2 AP. Normal
flotation, jacket, Medic bonus and mid-round grace apply. Ordinary movement
clicks never cause voluntary entry, and B toggles the mode off. The new action
requires Alpha 6 specializations; it does not give a Route Plan discount.
Clambering back onto adjacent dry land remains legal for 2 AP.

The original single-occupant land/swimmer hex rules remain intact. Plurality
helm, cooperative servicing, transfer/abandonment cost and explicit B targeting
are provisional playtest design decisions. Use `--legacy-vessels` to retain
Alpha 3's open helm and earlier boat movement options; add `--no-specializations` to disable shore entry and differentiated roles. Classic-turn mode also reverts
to the earlier vessel rules.

## Maneuver actions

| Action | AP | Conditions |
|---|---:|---|
| Walk | 1 | Adjacent empty land, level or downhill |
| Climb | 1–2 | Adjacent empty higher land; Scout costs 1 |
| Board | 1 | Adjacent vessel with an open berth |
| Disembark | 1 | Adjacent empty dry land |
| Transfer | 1 | Own passenger to adjacent boat with open seat |
| Abandon vessel | 1 | Own passenger to adjacent clear water, B then click |
| Enter water | 2 | Own coastal crew to adjacent clear water, B then click |
| Sail | 1–3 | Authorized helm, adjacent vacant water; +1 in storm without Storm Kit and +1 for hull strain 1 |
| Dispatch | 1–4 | Empty vessel, adjacent vacant water; normally 2 base AP, 1 on a tuned emergency swimmer approach; storm and hull surcharges |
| Swim | 1–2 | Stranded crew, adjacent vacant water; 1 with active Swim Fins |
| Clamber | 2 | Stranded crew, adjacent empty dry land |
| Evacuate | 1 | Own passenger or swimmer adjacent to a rescue station |
| Activate equipment | 1 | Valid selected actor, available item and AP |
| Recover supplies | 1 | Eligible pickup within one hex, two for selected Researcher |
| Recover artifact | 1 | J then select eligible excavation/salvage site; crew cargo space required |
| Deposit treasure | 1 | P then click adjacent rescue station; bank all selected crew cargo without evacuating |
| Crew specialty | 1 | K then select eligible target for Scout, Engineer or Medic |
| Repair hull | 0–1 | Damaged vessel with own crew aboard, H; first repair free if own Engineer aboard |

Neutral vessels have four seats. Crews from different teams can share one vessel;
only the leading passenger team(s) can steer an occupied craft. Boats cannot enter a station or land.
Deliberate water entry is never shown in ordinary movement mode; use B to target.

Green movement rings are 1 AP, amber rings are 2 AP, violet rings are 3 AP, and red-pink rings are 4 AP. Debris, wreckage and creatures block entry for boats and swimmers. Click a highlighted destination to
execute an action. Large pink outer rims are erosion warnings; small pink inner rings (M overlay) are creature travel range, not movement targets. The gold outline indicates
the selected hex. Tab cycles the selected boat and your own passengers.

## Controls

| Control | Setup | Maneuver |
|---|---|---|
| Left click | Inspect | Inspect; during Maneuver select / move; during Collapse select target |
| Space | Deploy active crew | Setup complete |
| F | Auto-fill | Setup complete |
| Backspace | Undo placement | Setup complete |
| Enter | Start match | Advance phase / confirm selected coast / resolve turn (classic: end turn) |
| Tab | Not used | Cycle boat / own passengers |
| B | Not used | Toggle deliberate water-entry targeting (land crew or passenger) |
| G | Not used | Toggle recovery targeting during Maneuver |
| J | Not used | Toggle artifact recovery targeting |
| P | Not used | Toggle treasure deposit targeting (adjacent station; remain in play) |
| H | Not used | Repair selected staffed vessel (0–1 AP) |
| I | Crew guide | Open/close crew guide |
| K | Not used | Toggle selected crew specialty targeting |
| M | Not used | Toggle next creature water range |
| C | Not used | Clear selection or cancel artifact, specialty, movement or tactical targeting |
| T | Not used | Open/close field notes; 1-5 choose while open |
| V | Not used | Toggle next-round ocean forecast |
| O | Not used | Open/close live scorecard or final results |
| 5 / 6 / 7 / 8 / 9 | Not used | Activate equipment on selected actor (or click item) |
| 2 / 3 / 4 | Change teams | Press the same key twice to restart |
| N | Next seed | Press twice to restart on next seed |
| R | Reset setup | Press twice to restart same seed |
| WASD | Pan | Pan |
| Arrows | Orbit / tilt | Orbit / tilt |
| Mouse wheel | Zoom | Zoom |
| Home | Reset camera | Reset camera |
| Esc | Request main menu (confirmation) | Close scorecard, crew guide or field-note panel if open; otherwise request main menu (confirmation) |

An intervening selection, camera command, panel command or other gameplay control cancels a pending restart. Key release does not cancel it.

Restart clears placements, match progress, catastrophe countdown, tide, event conditions, flooded terrain, discoveries, creature positions, hull damage, helm pennants, private surveys, specialty usage, recovered/expired/deposited artifacts, notes and equipment effects, clears scores and objectives, and restocks each team. No game saves yet.

## Technical structure and testing

```text
RisingWaters/
├── main.py
├── game/
│   ├── board.py             # Immutable initial hex board
│   ├── deployment.py        # Teams and starting pieces
│   ├── maneuver.py          # Match, crew states and legal actions
│   ├── tide.py              # Flooding, exposure and integrity
│   ├── balance.py           # Explicit pacing profiles
│   ├── playtest.py          # Deterministic scripted match benchmark
│   ├── catastrophe.py       # Great Surge warning and resolution
│   ├── ocean.py             # Seeded events, forecasts, and drift
│   ├── equipment.py         # Gear types, stock, controls and cap
│   ├── scoring.py           # Crew values, objective progress, rankings and winners
│   ├── phases.py            # Enforced structured turn sequence
│   ├── discoveries.py       # Seeded hidden discovery deck
│   ├── marine.py            # Creature placement and water-path targeting
│   ├── tactics.py           # Field notes and defensive reaction types
│   ├── specializations.py   # Role abilities and descriptions
│   └── artifacts.py         # Artifact sites, cargo and floating salvage
├── graphics/
│   ├── geometry.py
│   ├── island_scene.py      # Visual state synchronized with Match and Tide
│   ├── pieces.py
│   ├── ocean_visuals.py     # Hazard and forecast glyphs
│   ├── scorecard.py         # Modal live and final results
│   ├── marine_visuals.py    # Original marine miniatures
│   ├── tactical_panel.py    # Field-note inventory and controls
│   ├── role_panel.py        # Crew specialty reference
│   ├── crew_identity.py     # Camera-aligned board labels and role tags
│   └── artifact_visuals.py  # Artifact pedestals and floating markers
├── tests/
│   ├── test_board.py
│   ├── test_deployment.py
│   ├── test_maneuver.py
│   ├── test_tide.py
│   ├── test_ocean.py
│   ├── test_equipment.py
│   ├── test_scoring.py
│   ├── test_phases.py
│   ├── test_discoveries.py
│   ├── test_marine.py
│   ├── test_shared_vessels.py
│   ├── test_tactics.py
│   ├── test_specializations.py
│   ├── test_artifacts.py
│   ├── test_hidden_artifacts.py
│   ├── test_treasure_expeditions.py
│   ├── test_balance.py
│   ├── test_catastrophe.py
│   └── test_expanded_crew.py
├── tools/
│   └── playtest.py          # Headless comparison CLI
├── docs/
│   ├── beta1_balance.md
│   ├── beta1_update1_balance.md
│   ├── beta1_update2_balance.md
│   ├── acceptance.md
│   └── rendered milestone previews
└── requirements.txt
```

Run: `python -m unittest discover -s tests -v`.

All 231 engine tests passed, including seven new pacing and scripted-playtest cases
and 224 regression tests. The structured-turn tests cover strict
phase transitions, eligibility/elevation, invalid targets, immediate stranding,
flotation grace, jackets, boarding, no-target skips, round wrap, complete
structured matches, and combined event/tide/occupancy invariants. The 2-, 3-
and 4-team offscreen graphical smoke tests exercise prior gameplay in classic
mode plus the new default turn phases, target previews, confirmation,
immediate tile/crew synchronization, round advancement, reset, supply targeting, item recovery, boat spawning, wreckage markers, creature visualization, range, phase activation, hull strain and repair, shared-helm inspection, service-only access, transfers, deliberate abandonment and pennant updates, plus field-note recovery, panel and keyboard controls, Rally, Route Plan and Wreckage Clearance, plus the crew guide, private survey, reinforcement, medical aid, extended recovery, free repair, deliberate shore entry, and crew identity labels (including Tab cycling, camera motion, modal hiding, resolved crew, reset), hidden deployment, discovery on movement, persistent artifact markers, collection, cargo display, evacuation scoring, treasure deposit targeting, banked points, continued sailing, hidden-site flooding and reset, catastrophe warning and final round, terminal board/scorecard synchronization, and individually numbered Scout labels across all six crew slots. Use `python main.py --players 4 --smoke-test` with a functioning graphics
environment (Linux headless EGL may need `EGL_PLATFORM=surfaceless`).
Desktop interaction still needs manual acceptance testing.

## Next milestone

**v0.4 Alpha 1 acceptance.** Verify menu navigation, configuration, deployment, safe return-to-menu and complete gameplay on the v0.3 rules. Later v0.4 updates will add settings, a tutorial, event history and save/load. Broader human balance testing remains ongoing.
