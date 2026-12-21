# Changelog

## v0.4 Alpha 1: Main Menu (development candidate)

- Add an original title screen, New Game, Controls & Help, and Quit.
- Configure team count, signed integer or random island seed, independent pace, crew and fleet profiles, full hazards or calm practice, and manual or automatic deployment.
- Start through the menu by default; retain `--direct`, `--auto-deploy`, `--start` and other command-line launch switches.
- Request return to menu with Esc and explicitly confirm discarding the expedition; cancel preserves the exact match. New games do not reuse board or match entities.
- Share validated, engine-independent launch configuration between CLI and menu; add offscreen menu lifecycle and configuration regressions.
- Preserve v0.3 turn rules, scores, tide, fleet, artifacts, crew and marine hazards. Desktop acceptance pending.

## v0.3: Core Gameplay (2026-12-20)

- Promote accepted RC1 to the stable gameplay baseline, with no gameplay rule
  or balance changes.
- Confirm the release identifier, setup guide and development roadmap; prepare
  the source distribution for local two- to four-team play.
- RC1 validation: 251 engine tests, 18 seeded legal-action stress matches,
  two-, three- and four-team graphical smoke tests, and 72 scripted benchmark
  matches with results identical to Beta 1 Update 2. All six CI jobs passed.
- The project owner accepted RC1 and requested stable publication. Broader
  competitive human playtesting continues; menus, saved games, AI, networking
  and standalone packaging are future work.

## v0.3-rc1: Release Readiness

- Freeze Standard pacing and tuned crew/fleet rules from the accepted Update 2.
- Add `--version` and a clear dependency-install message before graphics initialization.
- Cancel pending destructive restarts when a different gameplay, camera or modal command intervenes; retain normal consecutive-key confirmation.
- Document fresh Windows/PyCharm installation, practice-mode limits and the final acceptance checklist.
- Add seeded legal-action stress tests and clean-interpreter launch regressions; automate offscreen graphics smoke tests in a separate CI job.
- At RC1 creation, interactive desktop acceptance and competitive human balance evaluation remained pending. The owner subsequently accepted RC1 for stable publication.

## v0.3-beta1-update2: Fleet and Hazard Balance

- Add a seeded reserve vessel to three- and four-team matches without moving original boats or crew. Four seats and shared helms are unchanged.
- Discount the final approach of an empty rescue craft toward a friendly swimmer to 1 base AP; all blocking and storm/hull surcharges still apply.
- Schedule two rotating marine activation slots per round, independent of team count. Quiet turns retain Ocean Activity and ordinary tide/weather resolution.
- Display quiet turns and upcoming creatures; suppress unavailable marine range and preserve the original profile via `--fleet-balance beta1`.
- Add fleet and marine outcome telemetry, paired comparisons and targeted engine/graphics regressions.
- Validation: 245 engine tests, 2-/3-/4-team offscreen graphical tests, and 72 completed scripted matches. Accepted and published. Human competitive playtesting remains pending.

## v0.3-beta1-update1: Character and Treasure Balance

- Tune Scout rescue to 4 and Researcher rescue to 5. Engineer and Medic remain 4 and 5. Rescue-only maximum rises to 38.
- Observatory Relics are worth 5; remove the automatic Researcher artifact premium while keeping all discovery, recovery and cargo advantages.
- Medical aid restores up to 2 flotation for 1 AP, capped at 4; personal flotation is unchanged.
- Preserve original Beta 1 balance via `--crew-balance beta1`; retain Standard pacing and the Great Surge.
- Display profile-aware rescue and artifact prices and specialty descriptions.
- Compare roles and scripted rescue/treasure policies on matched seeds, including mixed-policy teams.
- Validation: 236 engine tests, 2-/3-/4-team offscreen graphical smoke tests and 72 completed scripted matches. Accepted for publication; broader competitive balance testing remains ongoing.

## v0.3-beta1: Gameplay Balancing

- Introduce Standard pacing: 5 AP per team turn (6 with Rally Orders) and a tide rise every four rounds. Preserve Alpha 8 pacing with `--pace alpha8` and classic-turn compatibility.
- Use the profile for the visible countdown, AP replenishment, Rally notes and reset. Keep roles, treasure scores, vessel capacity, hazards and Great Surge threshold unchanged.
- Add a deterministic headless scripted playtest CLI with rescue and nearby-treasure policies, per-team scoring, per-match outcomes and JSON comparison reporting.
- Include benchmark results across two-, three- and four-team games. Human balance, repeat delivery strategy, role and fleet tuning remain pending.
- Validation: 231 engine tests including seven new pacing and benchmark tests; 2-, 3-, and 4-team graphical smoke tests; 72 scripted matches.

## v0.3-alpha8: Catastrophic Endgame

- Introduce the Great Surge with a seeded hidden 45–60% flooding threshold and public stable, unstable and critical stages.
- Trigger on either coastal collapse or natural flooding, then guarantee every unresolved expedition one complete final round.
- Add prominent countdown warnings, terminal board transformation and result heading.
- At the deadline, submerge remaining land, destroy boats, lose unresolved crew and invalidate unsecured treasure and supply pickups; preserve rescued crew, stations and deposits.
- Add --no-catastrophe for gradual-flood practice; calm and classic modes disable the surge.
- Validation: 224 engine tests; 2-, 3- and 4-team graphical tests. Desktop acceptance and balance evaluation remain pending. Cinematic effects are deferred.

## v0.3-alpha7-update3: Treasure Expeditions

- P highlights adjacent rescue stations for a selected carrier. Clicking a station deposits all cargo for 1 AP, leaving the carrier aboard or swimming.
- Deposits permanently bank treasure and free cargo capacity without granting crew or objective points; ordinary station movement still evacuates.
- Repeated collection and delivery trips are possible. Deposits survive later crew loss; deposited points can determine victory even without survivors.
- Retain Researcher bonuses, capacity, hidden treasure rules and existing movement, fleet and tide mechanics.
- Update the HUD, crew guide, documentation and acceptance checklist.
- Validation: 215 engine tests and 2-, 3- and 4-team offscreen graphical smoke tests. Desktop playtesting and full balance acceptance remain pending.

## v0.3-alpha7-update2: Hidden Treasures

- Conceal all twelve seeded treasure sites throughout deployment, including tile inspection.
- Reveal sites at all starting positions after deployment locks. Moving onto a site discovers it without spending additional AP.
- Researchers additionally reveal adjacent sites. Discovered treasure remains public until recovered or lost.
- Unclaimed treasure surfaces as visible floating salvage when its hex submerges, even if still hidden.
- J recovery targets only known treasure; cargo capacity, costs, values and tide timing are unchanged.
- Update the Researcher guide, discovery feedback, tests and acceptance checklist.
- Validation: 207 engine tests and 2-, 3- and 4-team offscreen graphical smoke tests. Windows interactive playtesting remains pending.

## v0.3-alpha7-update1: Expanded Expeditions

Initial GitHub prerelease baseline.

### Highlights

- Original procedurally generated 3D hex island with erosion and rising tides.
- Two to four expedition teams; six members per team (three Scouts, Engineer, Medic, Researcher).
- Distinct Scout 1, Scout 2 and Scout 3 tags and inspector identities.
- Four-phase strategy turns, swimming and shared four-seat rescue vessels.
- Marine threats, hull repair, tactical field notes, gear and hidden discoveries.
- Twelve seeded artifact sites; dry excavation, floating salvage, personal cargo and safe-delivery scoring.
- Crew rescue points, objectives and live/final scorecards. Maximum 36 rescue points per team before artifacts.

### Validation

- 199 engine tests passed.
- Offscreen Ursina graphical smoke tests passed for two, three and four teams.
- Windows interactive playtesting and larger-team balance remain pending.
- Four AP, four-seat vessels, tide timing, supplies and artifact distribution unchanged for six-crew balance evaluation.

### Next milestone

v0.3 Alpha 8: Catastrophic Endgame.

See [README](README.md), [roadmap](ROADMAP.md), and [acceptance checklist](docs/acceptance.md).
