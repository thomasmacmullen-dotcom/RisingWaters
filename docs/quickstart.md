# Getting started with Rising Waters v0.4 Alpha 1

Version 0.4 Alpha 1 is the main-menu development candidate based on the stable
v0.3 rules of the original Rising Waters local strategy game. It uses Python and
Ursina; no standalone installer yet.

## Fresh Windows installation

1. Extract the release ZIP to a new directory; do not overwrite your existing working game.
2. Open PowerShell in the extracted directory that contains `main.py` and
   `requirements.txt`. Python 3.12 is the recommended interpreter.
3. Create a local environment, install the pinned engine and identify the build:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe main.py --version
.\.venv\Scripts\python.exe main.py
```

The version command prints `Rising Waters v0.4 Alpha 1`. If `py -3.12` is not
available, install Python 3.12 or use the full path to your existing Python
3.12 executable. If already using a working virtual environment, install and
run using that same interpreter rather than creating another environment.

### PyCharm

Open the extracted project directory as a project. In Settings > Project >
Python Interpreter, select your existing working interpreter, or the
`.venv\Scripts\python.exe` created above. In a Python run configuration, choose
`main.py` as the script, the project directory as working directory, and
leave parameters blank for the main menu, or use `--players 2 --start` for
immediate play. Use `--direct` to bypass the menu and deploy manually. If a missing Ursina error appears, install requirements with
the **same** Python interpreter selected by the run configuration.

## Start and play

- Choose New Game, then your number of teams, island seed (or Random),
  gameplay profiles, hazard scenario and manual/auto-fill deployment.
  Begin Setup opens the board. Controls & Help explains the keys before play.
  Esc returns from the configuration or help screen.

- In setup, click an eligible tile then press Space to deploy the current
  crew member; Backspace undoes the last placement. F fills remaining slots.
  Enter starts once all crew have been placed.
- **Preparation:** T opens field notes; Enter proceeds.
- **Maneuver:** select crew or boat, then click a highlighted destination.
  AP cost is shown; use Tab to cycle a vessel and own passengers.
- **Coastal Collapse:** choose a highlighted coastal hex and press Enter.
- **Ocean Activity:** Enter resolves the scheduled creature action and ends
  the turn. Tide and drift resolve at the round boundary.
- J recovers discovered artifacts; P deposits carried cargo at an adjacent
  rescue station without retiring the carrier. Entering the station instead
  evacuates the crew permanently. O opens the scorecard.
- I opens the crew guide; K targets a crew specialty, G targets supply
  recovery, H repairs a staffed vessel, B targets voluntary water entry.
  Equipment uses 5 through 9. V shows forecast, M shows next creature range
  when scheduled. C clears targeting.
- WASD pans, arrows orbit and tilt, mouse wheel zooms, Home restores the camera.
- Esc closes an open panel or requests a return to the main menu. Choose
  Continue Playing (or Esc) to resume; Return to Menu discards the match.
  In a match press R twice consecutively
  to reset, N twice for a new seed, or 2/3/4 twice to change team count.
  An intervening gameplay, camera or panel command cancels confirmation.

Default settings: 2 teams, 6 crew per team, Standard 5 AP, four-round tide,
tuned crew and fleet. There are 3, 5 or 6 starting boats for 2, 3 or 4 teams.

Use `--help` for all launch settings. For practice, `--calm` disables
flooding, marine creatures and weather, but voluntary swimming still uses
flotation. There are no saved matches, online sessions or CPU opponents yet;
players share the same computer. Exit or restart discards the current match.

## Troubleshooting and regression checks

Use the [Alpha 1 acceptance checklist](acceptance.md#v04-alpha-1-main-menu)
to reproduce behaviors. For this candidate the version command prints
`Rising Waters v0.4 Alpha 1`. Report anything unexpected, including the seed, number
of teams, selected profiles, phase, and the steps that produced the problem.
