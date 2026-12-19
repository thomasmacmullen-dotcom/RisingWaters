# Rising Waters development roadmap

Current baseline: **v0.3 Beta 1 Update 1** (published). Candidate: **Beta 1 Update 2** (Fleet and Hazard Balance).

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
- [ ] **Beta 1 Update 2: Fleet and Hazard Balance**: additional large-match rescue craft, emergency dispatch, rotating marine cadence and matched-seed comparison; human acceptance pending.
- [ ] **v0.3 RC1**: desktop acceptance, regression fixes and release readiness
- [ ] **v0.3**: first stable core gameplay release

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

Later milestones are proposals, not commitments. Prioritize a complete and enjoyable gameplay loop before major presentation or networking work.

## Development workflow

- `main`: tested release baselines.
- `develop`: upcoming development.
- Use focused feature branches and pull requests for reviewable changes.
- Run `python -m unittest discover -s tests -v` before merging.
- Record rule changes, balance assumptions and desktop acceptance results.
- Mark alpha, beta and RC releases as prereleases.
