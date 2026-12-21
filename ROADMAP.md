# Rising Waters development roadmap

Current baseline: **v0.3 Stable** (Core Gameplay). Current candidate: **v0.4 Alpha 1** (Main Menu), pending desktop acceptance.

## Core gameplay

- [x] Procedural island and terrain
- [x] Two- to four-team setup, six crew per team
- [x] Four-phase turns, erosion and rising tide
- [x] Movement, swimming, shared vessels and hull damage
- [x] Equipment, discoveries, marine hazards and tactical notes
- [x] Crew specializations and numbered Scout identities
- [x] Artifact excavation, floating salvage and secured scoring
- [x] Hidden treasure during deployment, exploration-based discovery and Researcher detection
- [x] Permanent treasure deposits without evacuating; repeat exploration trips
- [x] Expedition objectives and scorecard
- [x] **v0.3 Alpha 8: Catastrophic Endgame**: original, escalating island-wide emergency, clear warnings and terminal resolution
- [x] **v0.3 Beta 1: Gameplay Balancing**: Standard pacing accepted; Alpha 8 comparison available.
- [x] **Beta 1 Update 1: Character and Treasure Balance**: revised public rewards and medical aid accepted and published.
- [x] **Beta 1 Update 2: Fleet and Hazard Balance**: additional large-match rescue craft, emergency dispatch, rotating marine cadence and matched-seed comparison; accepted and published.
- [x] **v0.3 RC1**: accepted for stable publication; release regression checks passed
- [x] **v0.3**: stable core gameplay release; no rule or balance changes after RC1

## v0.4: Player experience

- [x] **Alpha 1 candidate:** Original title menu, controls/help, 2–4 team and seed configuration, independent gameplay profiles, deployment preferences, calm practice, exit and confirmed return to menu. Existing CLI retained.
- [ ] **Alpha 1 acceptance:** Desktop navigation, multiple consecutive matches, and full v0.3 regression.
- [ ] Subsequent updates: Settings, interactive tutorial, event history, save/load.

## Proposed subsequent releases

| Release | Goal |
|---|---|
| v0.4 | Player experience: menu, configuration, tutorial, event history, save/load |
| v0.5 | Graphics and audio: original miniatures, terrain, environmental effects and sound |
| v0.6 | AI opponents, single-player play and simulation-based balancing |
| v0.7 | Expanded islands, artifacts, environmental conditions and game modes |
| v0.8 | Network multiplayer, synchronized state and reconnection |
| v0.9 | Performance, accessibility, documentation, standalone packaging and acceptance |
| v1.0 | Complete public release |

After accepting Alpha 1, further settings, tutorial, event history and save/load follow in separate updates.

Later milestones are proposals, not commitments. Prioritize a complete and enjoyable gameplay loop before major presentation or networking work.

## Development workflow

- `main`: tested release baselines.
- `develop`: upcoming development.
- Use focused feature branches and pull requests for reviewable changes.
- Run `python -m unittest discover -s tests -v` before merging.
- Record rule changes, balance assumptions and desktop acceptance results.
- Mark alpha, beta and RC releases as prereleases.
