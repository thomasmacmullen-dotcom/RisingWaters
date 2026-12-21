"""Rising Waters: launch the island evacuation strategy game."""
import argparse
from pathlib import Path
from game import VERSION
from game.balance import ALPHA8, STANDARD, PACES, BASELINE, TUNED, CREW_BALANCES, FLEET_BASELINE, FLEET_TUNED, FLEET_BALANCES
from game.board import DEFAULT_SEED, Hex, generate_board
from game.deployment import CREW_PER_TEAM
from game.configuration import GameConfig


def main():
    parser=argparse.ArgumentParser(description="Rising Waters evacuation strategy game")
    parser.add_argument("--version",action="version",version=f"Rising Waters v{VERSION}")
    parser.add_argument("--pace",choices=PACES,default=STANDARD.key,help="standard: 5 AP / 4-round tide; alpha8: 4 AP / 3-round tide")
    parser.add_argument("--crew-balance",choices=CREW_BALANCES,default=TUNED.key,help="tuned: revised crew and treasure balance; beta1: original Beta 1 values")
    parser.add_argument("--fleet-balance",choices=FLEET_BALANCES,default=FLEET_TUNED.key,help="tuned: scaled fleet and marine cadence; beta1: original fleet and hazards")
    parser.add_argument("--seed",type=int,default=DEFAULT_SEED,help="procedural island seed")
    parser.add_argument("--players",type=int,choices=(2,3,4),default=2,help="number of expedition teams")
    parser.add_argument("--auto-deploy",action="store_true",help="start with the crew automatically placed")
    parser.add_argument("--start",action="store_true",help="auto-deploy and begin a match")
    parser.add_argument("--calm",action="store_true",help="disable flooding, ocean events and marine threats for maneuver practice")
    parser.add_argument("--no-events",action="store_true",help="keep flooding, disable ocean events")
    parser.add_argument("--legacy-vessels",action="store_true",help="use Alpha 3 vessel rules (open helm, no transfers or abandonment)")
    parser.add_argument("--no-creatures",action="store_true",help="disable mobile marine hazards")
    parser.add_argument("--no-catastrophe",action="store_true",help="disable the Great Surge; retain standard erosion")
    parser.add_argument("--no-artifacts",action="store_true",help="disable artifact sites and artifact scoring")
    parser.add_argument("--no-specializations",action="store_true",help="use Alpha 5 crew movement and role rules")
    parser.add_argument("--no-tactics",action="store_true",help="disable tactical field notes")
    parser.add_argument("--no-discoveries",action="store_true",help="disable submerged-hex discoveries")
    parser.add_argument("--classic-turns",action="store_true",help="practice with the v0.2 turn flow (no player-selected coastal stress)")
    parser.add_argument("--direct",action="store_true",help="bypass the menu and enter expedition setup")
    parser.add_argument("--menu-smoke-test",action="store_true",help=argparse.SUPPRESS)
    parser.add_argument("--smoke-test",action="store_true",help=argparse.SUPPRESS)
    parser.add_argument("--screenshot",type=Path,help=argparse.SUPPRESS)
    args=parser.parse_args()
    if args.smoke_test and args.menu_smoke_test:
        parser.error("Choose one smoke test.")
    offscreen = args.smoke_test or args.menu_smoke_test
    if args.screenshot and not offscreen:
        parser.error("--screenshot requires a smoke test")
    config = GameConfig.from_args(args)
    # Import graphics only after command-line parsing, so --help needs no engine.
    try:
        if offscreen:
            from panda3d.core import loadPrcFileData
            loadPrcFileData("", "load-display p3headlessgl\naudio-library-name null")
        from ursina import Ursina, window, color, raycast, Vec3
    except ModuleNotFoundError as exc:
        if exc.name not in ("ursina", "panda3d", "panda3d.core"):
            raise
        parser.exit(1, "Rising Waters needs Ursina and Panda3D. Install dependencies with:\n"
                       "  python -m pip install -r requirements.txt\n")
    from graphics.island_scene import IslandScene
    app=Ursina(title=f"Rising Waters | v{VERSION}",size=(1280,720),fullscreen=False,
               borderless=False,development_mode=False,editor_ui_enabled=False,
               window_type='offscreen' if offscreen else 'onscreen')
    window.color=color.rgb32(17,75,103)
    window.update_aspect_ratio()
    if not args.smoke_test:
        from graphics.application_flow import ApplicationFlow
        flow = ApplicationFlow(config)
        if args.menu_smoke_test:
            from graphics.menu_smoke import run_menu_smoke
            run_menu_smoke(app, flow, config, args.screenshot)
            app.destroy()
            return
        if args.direct or args.start or args.auto_deploy:
            flow.start(config, start_match=args.start)
        app.run()
        return
    # Retain the full v0.3 direct graphical regression path.
    view=IslandScene(**config.scene_kwargs())
    if config.auto_deploy:
        view.input("f")
    if args.start:
        view.input("enter")
    if args.smoke_test:
        from collections import deque
        from game.board import Terrain
        from game.maneuver import ActionKind, TURN_POINTS, FLOTATION_ROUNDS
        from game.tide import TIDE_INTERVAL
        from game.ocean import EventKind, drift
        from game.equipment import EquipmentKind as Gear
        from game.scoring import RESCUE_VALUES
        from game.phases import TurnPhase
        view.pace=ALPHA8  # historical rules for earlier scripted regressions
        view.crew_balance=BASELINE
        view.fleet_balance=FLEET_BASELINE
        view.catastrophe_enabled=False  # previous-version graphical regressions
        view.artifacts_enabled=False
        view.specializations_enabled=False
        view.tactics_enabled=False
        view.structured_turns=False  # previous-version graphical regressions
        view.discoveries=False
        view.creatures_enabled=False
        view.shared_vessels=False
        # Alpha 3 regression scenario uses calm mode; then test flooding.
        view.rising_tide=False
        view.ocean_events=False
        view.rebuild(args.seed)
        assert len(view.visuals)==len(view.board.tiles)
        assert len(view.vessel_visuals)==args.players+1
        boat=view.deployment.vessels[0]
        shore=next(t.coord for t in view.board.neighbors(boat.coord) if t.is_land)
        view.click_tile(shore)
        view.input('space')
        assert len(view.crew_visuals)==1
        view.input('space')
        assert len(view.crew_visuals)==1
        view.input('backspace')
        assert not view.crew_visuals
        view.click_tile(boat.coord)
        view.input('space')
        assert not view.crew_visuals
        view.input('enter')
        assert view.match is None
        view.click_tile(shore)
        view.input('space')
        view.input('f')
        view.input('enter')
        match=view.match
        assert match is not None and len(match.crew)==CREW_PER_TEAM*args.players
        cid=match.crew_at(shore).crew.id
        view.click_tile(shore)
        assert view.actor_id==cid and view.action_markers
        assert boat.coord in [a.destination for a in match.legal_actions(cid)]
        view.click_tile(boat.coord)
        assert match.crew[cid].vessel_id==boat.id and match.points==TURN_POINTS-1
        assert view.crew_visuals[cid].parent is view.vessel_visuals[boat.id]
        view.input('tab')
        assert view.actor_id==boat.id
        view.input('tab')
        assert view.actor_id==cid
        view.input('tab')
        assert view.actor_id==boat.id
        # Navigate to a station, ending turns as necessary, via the view.
        stations={t.coord for t in view.board.stations}
        pending=deque([(boat.coord,[])])
        seen={boat.coord}
        route=None
        while pending:
            h,path=pending.popleft()
            if any(n in stations for n in h.neighbors()):
                route=path
                break
            for t in view.board.neighbors(h):
                if t.terrain is Terrain.SEA and t.coord not in seen and match.vessel_at(t.coord) is None:
                    seen.add(t.coord)
                    pending.append((t.coord,path+[t.coord]))
        assert route is not None
        def refill():
            if match.points==0:
                view.input('enter')
                for _ in range(args.players-1):
                    view.input('enter')
                assert match.active_team==match.crew[cid].crew.team
                view.click_tile(match.vessels[boat.id].coord)
        for dest in route:
            refill()
            assert view.actor_id==boat.id
            view.click_tile(dest)
            assert match.vessels[boat.id].coord==match.location(cid)==dest
            assert view.vessel_visuals[boat.id].parent is view.visuals[dest]
        refill()
        assert view.actor_id==boat.id
        view.input('tab')
        assert view.actor_id==cid
        station=next(n for n in match.vessels[boat.id].coord.neighbors() if n in stations)
        view.click_tile(station)
        assert match.crew[cid].rescued and not view.crew_visuals[cid].enabled
        assert match.score(match.crew[cid].crew.team).total==RESCUE_VALUES["Scout"]
        assert match.results is None
        assert "3 pts" in view.team_rows[0][1].text
        # Live scorecard is genuinely modal and does not advance a turn.
        old_round,old_points,old_team=match.round,match.points,match.active_team
        view.input('o')
        assert view.scorecard.enabled and "SCORECARD" in view.scorecard.heading.text
        assert view.scorecard.rows[0][8].text=="3"
        view.input('enter')
        view.click_tile(station)
        assert (match.round,match.points,match.active_team)==(old_round,old_points,old_team)
        view.scorecard.close_button.on_click()
        assert not view.scorecard.enabled and view.hud_left.enabled
        view.input('o');view.input('escape')
        assert not view.scorecard.enabled
        # Explicit reset confirmation preserves a running match on first key.
        view.input('n')
        assert view.match is match
        view.input('n')
        assert view.board.seed==args.seed+1 and view.match is None
        assert view.selected is None and not view.crew_visuals
        view.input('4' if args.players!=4 else '2')
        assert len(view.deployment.teams)==(4 if args.players!=4 else 2)
        view.players=args.players
        view.rising_tide=True
        view.rebuild(args.seed)
        view.reset_camera()
        center=view.visuals[Hex(0,0)]
        hit=raycast(center.world_position+Vec3(0,10,0),Vec3(0,-1,0),distance=20)
        assert hit.hit and hit.entity is center, "Center tile collision test failed"
        weak=next(t.coord for t in view.board.land
                  if t.terrain is Terrain.LOWLAND and t.stability==1)
        view.click_tile(weak)
        view.input('space')
        view.input('f')
        view.input('enter')
        m=view.match
        cid=m.crew_at(weak).crew.id
        for _ in range((TIDE_INTERVAL-1)*args.players):
            view.input('enter')
        assert view.risk_markers and m.tide.next_pressure(weak)==1
        for _ in range(args.players):
            view.input('enter')
        assert m.tide.level==1 and weak in m.tide.flooded
        assert weak in view.flood_visuals and view.visuals[weak].y==0
        assert m.crew[cid].water==weak and m.crew[cid].flotation==FLOTATION_ROUNDS
        assert view.float_rings[cid].enabled and view.crew_visuals[cid].parent is view.visuals[weak]
        view.click_tile(weak)
        assert view.actor_id==cid and 'STRANDED' in view.inspector.text
        for _ in range(4):
            app.taskMgr.step()
            app.graphicsEngine.renderFrame()
        flooded=view.visuals[weak]
        hit=raycast(flooded.world_position+Vec3(0,10,0),Vec3(0,-1,0),distance=20)
        assert hit.hit and hit.entity is flooded, "Submerged tile collision test failed"
        # Move the visible swimmer when possible, then let flotation expire.
        swim=next((a for a in m.legal_actions(cid) if a.kind is ActionKind.SWIM),None)
        if swim is not None:
            view.click_tile(swim.destination)
            assert m.crew[cid].water==swim.destination
            assert view.crew_visuals[cid].parent is view.visuals[swim.destination]
            assert view.float_rings[cid].enabled and m.crew[cid].flotation==FLOTATION_ROUNDS
        # Test loss countdown and ensure the visual disappears.
        for _ in range(FLOTATION_ROUNDS*args.players):
            view.input('enter')
        assert m.crew[cid].lost and not view.crew_visuals[cid].enabled
        view.input('r')
        assert view.match is m
        view.input('r')
        assert view.match is None and not view.flood_visuals and not view.risk_markers
        assert view.visuals[weak].y>0 and not view.float_rings
        # Exercise all live and forecast glyphs in a complete event cycle.
        view.ocean_events=True
        view.rebuild(args.seed)
        boat=view.deployment.vessels[0]
        shore=next(t.coord for t in view.board.neighbors(boat.coord) if t.is_land)
        view.click_tile(shore);view.input('space');view.input('f');view.input('enter')
        m=view.match
        cid=m.crew_at(shore).crew.id
        view.click_tile(shore);view.click_tile(boat.coord)
        assert m.crew[cid].vessel_id==boat.id
        witnessed=set()
        saved=False
        def count_marks(event):
            return sum(m.tide.is_water(h) for h in event.zone)
        for round_no in range(1,7):
            assert m.round==round_no
            live=m.ocean.current
            forecast=m.ocean.forecast
            witnessed.add(live.kind)
            assert not view.forecast_view and len(view.ocean_markers)==count_marks(live)
            view.input('v')
            assert view.forecast_view and len(view.ocean_markers)==count_marks(forecast)
            assert "FORECAST" in view.ocean_header.text
            view.input('v')
            assert not view.forecast_view and len(view.ocean_markers)==count_marks(live)
            if live.kind is EventKind.STORM:
                candidate=next((a for vid in m.vessels for a in m.legal_actions(vid)
                                if a.cost==3),None)
                if candidate is not None:
                    view.click_tile(m.vessels[candidate.actor_id].coord)
                    assert view.actor_id==candidate.actor_id
                else:
                    coord=next((h for h in sorted(live.zone) if m.tide.is_water(h)),None)
                    if coord is not None:view.select(coord)
                for _ in range(4):
                    app.taskMgr.step()
                    app.graphicsEngine.renderFrame()
                if args.screenshot:
                    from panda3d.core import Filename
                    app.win.saveScreenshot(Filename.fromOsSpecific(str(args.screenshot.resolve())))
                    saved=True
                if candidate is not None:
                    view.click_tile(candidate.destination)
                    assert m.points==TURN_POINTS-3
            for _ in range(args.players):
                if m.round>round_no:break
                view.input('enter')
            assert m.round==round_no+1 and m.ocean.current==forecast
            assert not view.forecast_view
            for v in m.vessels.values():
                assert view.vessel_visuals[v.id].parent is view.visuals[v.coord]
            for c in m.crew.values():
                if c.water is not None:
                    assert view.crew_visuals[c.crew.id].parent is view.visuals[c.water]
        assert witnessed==set(EventKind)
        assert not args.screenshot or saved
        view.input('r');view.input('r')
        assert view.match is None and not view.ocean_markers and not view.forecast_view
        # Rescue equipment regression: exercise the actual HUD input paths.
        view.ocean_events=False
        view.rebuild(args.seed)
        weak=next(t.coord for t in view.board.land
                  if t.terrain is Terrain.LOWLAND and t.stability==1)
        view.click_tile(weak);view.input('space');view.input('f');view.input('enter')
        m=view.match
        cid=m.crew_at(weak).crew.id
        view.click_tile(weak)
        view.input('5')
        assert Gear.JACKET in m.equipment_status(cid)
        assert m.points==TURN_POINTS-1 and m.inventory()[Gear.JACKET]==0
        assert "ON" in view.equipment_buttons[Gear.JACKET].text
        view.input('5')
        assert m.points==TURN_POINTS-1
        for _ in range(TIDE_INTERVAL*args.players):
            view.input('enter')
        assert m.crew[cid].flotation==FLOTATION_ROUNDS+1
        view.click_tile(weak)
        # The same callback is used by the clickable inventory button.
        view.equipment_buttons[Gear.RAFT].on_click()
        assert m.crew[cid].flotation==4 and m.points==TURN_POINTS-1
        assert "4 tides left" in view.inspector.text
        view.input('6')
        assert Gear.FINS in m.equipment_status(cid)
        assert m.inventory()[Gear.FINS]==0 and m.points==2
        swim=next((a for a in m.legal_actions(cid) if a.kind is ActionKind.SWIM),None)
        if swim is not None:
            assert swim.cost==1
            view.click_tile(swim.destination)
            assert m.points==1 and m.crew[cid].water==swim.destination
        for _ in range(4):
            app.taskMgr.step()
            app.graphicsEngine.renderFrame()
        if args.screenshot:
            from panda3d.core import Filename
            app.win.saveScreenshot(Filename.fromOsSpecific(str(args.screenshot.resolve())))
        view.input('enter')
        assert Gear.FINS not in m.equipment_status(cid)
        assert m.inventory()[Gear.RAFT]==1
        assert "AZURE EQUIPMENT" in view.equipment_header.text
        view.input('r');view.input('r')
        assert not view.equipment_panel.enabled
        view.input('f');view.input('enter')
        assert view.match.inventory()[Gear.JACKET]==1

        # Use known deterministic two-team seeds with real hazard interactions.
        view.players=2
        view.rising_tide=False
        view.ocean_events=True
        view.rebuild(12);view.input('f');view.input('enter')
        m=view.match
        view.input('enter');view.input('enter')
        live=m.ocean.current
        assert live.kind is EventKind.CURRENT
        outcome=drift(live,{v.id:v.coord for v in m.vessels.values()},m.tide.is_water)
        anchor_target=outcome.moves[0].actor_id
        origin=m.location(anchor_target)
        view.click_tile(origin)
        view.input('8')
        assert Gear.ANCHOR in m.equipment_status(anchor_target)
        view.input('enter');view.input('enter')
        assert anchor_target in m.last_ocean.anchored
        assert m.location(anchor_target)==origin
        assert view.vessel_visuals[anchor_target].parent is view.visuals[origin]
        assert Gear.ANCHOR not in m.equipment_status(anchor_target)
        view.rebuild(6);view.input('f');view.input('enter')
        m=view.match
        view.input('enter');view.input('enter')
        assert m.ocean.current.kind is EventKind.STORM
        action=next(a for vid in m.vessels for a in m.legal_actions(vid) if a.cost==3)
        view.click_tile(m.location(action.actor_id))
        view.equipment_buttons[Gear.STORM_KIT].on_click()
        assert m.points==3 and Gear.STORM_KIT in m.equipment_status(action.actor_id)
        assert next(a.cost for a in m.legal_actions(action.actor_id)
                    if a.destination==action.destination)==2
        view.click_tile(action.destination)
        assert m.points==1 and m.location(action.actor_id)==action.destination
        view.input('enter')
        assert Gear.STORM_KIT not in m.equipment_status(action.actor_id)
        # Full match: preserve one Scout aboard while all remaining land
        # crew succumb to the tide. The last legitimate rescue ends the match.
        view.players=args.players
        view.rising_tide=True
        view.ocean_events=False
        view.rebuild(args.seed)
        boat=view.deployment.vessels[0]
        shore=next(t.coord for t in view.board.neighbors(boat.coord) if t.is_land)
        view.click_tile(shore);view.input('space');view.input('f');view.input('enter')
        m=view.match
        cid=m.crew_at(shore).crew.id
        view.click_tile(shore);view.click_tile(boat.coord)
        assert m.crew[cid].vessel_id==boat.id
        for _ in range(40*args.players):
            if m.lost_count()==len(m.crew)-1:break
            view.input('enter')
        assert m.lost_count()==len(m.crew)-1 and not m.finished
        assert m.results is None and not view.scorecard.enabled
        assert m.active_team==m.crew[cid].crew.team
        start=m.location(boat.id)
        stations={t.coord for t in view.board.stations}
        pending=deque([(start,[])])
        seen={start}
        route=None
        while pending:
            h,path=pending.popleft()
            if any(n in stations for n in h.neighbors()):
                route=path
                break
            for n in h.neighbors():
                if (m.tide.is_water(n) and n not in seen
                        and m.vessel_at(n) is None and m.crew_at(n) is None):
                    seen.add(n);pending.append((n,path+[n]))
        assert route is not None
        view.click_tile(start)
        for dest in route:
            if m.points==0:
                view.input('enter')
                view.click_tile(m.location(boat.id))
            view.click_tile(dest)
            assert m.location(boat.id)==dest
        if m.points==0:
            view.input('enter')
            view.click_tile(m.location(boat.id))
        view.input('tab')
        assert view.actor_id==cid
        station=next(n for n in m.location(boat.id).neighbors() if n in stations)
        view.click_tile(station)
        assert m.finished and m.results.winners==(m.teams[0],)
        assert view.scorecard.enabled and view.scorecard.outcome.text=="CORAL WINS"
        assert m.score(m.teams[0]).total==3 and m.score(m.teams[0]).rescued==1
        assert not view.crew_visuals[cid].enabled and not view.hud_left.enabled
        for _ in range(4):
            app.taskMgr.step()
            app.graphicsEngine.renderFrame()
        if args.screenshot:
            from panda3d.core import Filename
            app.win.saveScreenshot(Filename.fromOsSpecific(str(args.screenshot.resolve())))
        view.scorecard.close_button.on_click()
        assert not view.scorecard.enabled and view.hud_left.enabled
        view.input('o')
        assert view.scorecard.enabled
        view.scorecard.replay_button.on_click()
        assert view.match is None and not view.scorecard.enabled and view.hud_left.enabled
        view.input('f');view.input('enter')
        assert all(row.score.total==0 for row in view.match.standings)
        # Verify the other terminal path: an all-lost expedition must not
        # name a zero-point winner. Use a two-player graphical run for this.
        if args.players==2:
            m=view.match
            for _ in range(80):
                if m.finished:break
                view.input('enter')
            assert m.finished and not m.results.winners
            assert view.scorecard.enabled and view.scorecard.outcome.text=="NO SUCCESSFUL RESCUES"
            view.input('escape')
            view.input('o')
            assert view.scorecard.enabled
        # Default v0.3 phase flow. The old scenarios above deliberately used
        # classic turns; this scenario exercises real structured HUD input.
        view.structured_turns=True
        view.rising_tide=True
        view.ocean_events=True
        view.players=args.players
        view.rebuild(args.seed)
        weak=next(t.coord for t in view.board.land if t.terrain is Terrain.LOWLAND
                  and t.stability==1 and any(n.terrain is Terrain.SEA for n in view.board.neighbors(t.coord)))
        boat,shore=next((v,t.coord) for v in view.deployment.vessels
                        for t in view.board.neighbors(v.coord) if t.is_land and t.coord!=weak)
        # Coral on a shore near a boat; Azure on a fragile coastal target.
        view.click_tile(shore);view.input('space')
        view.click_tile(weak);view.input('space')
        view.input('f');view.input('enter')
        m=view.match
        assert m.phase is TurnPhase.PREPARATION and m.points==4
        view.click_tile(shore)
        assert view.actor_id is None and not view.action_markers
        view.input('5')
        assert m.inventory()[Gear.JACKET]==1 and m.points==4
        view.input('o');view.input('enter')
        assert view.scorecard.enabled and m.phase is TurnPhase.PREPARATION
        view.input('o')
        view.input('enter')
        assert m.phase is TurnPhase.MANEUVER and "2/4" in view.setup_header.text
        view.click_tile(shore);view.click_tile(boat.coord)
        assert m.crew["T1-1"].vessel_id==boat.id and m.points==3
        view.input('enter')
        assert m.phase is TurnPhase.COASTAL_COLLAPSE and m.points==0
        assert "3/4" in view.setup_header.text
        assert len(view.action_markers)==len(m.collapse_targets)
        initial=dict(m.tide.integrity)
        view.click_tile(view.board.stations[0].coord)
        view.input('enter')
        assert m.phase is TurnPhase.COASTAL_COLLAPSE and dict(m.tide.integrity)==initial
        view.click_tile(weak)
        assert "FLOODS" in view.inspector.text and m.tide.is_land(weak)
        # A selection alone never damages the tile, even when reselected.
        view.click_tile(weak)
        assert m.tide.integrity[weak]==1
        for _ in range(4):
            app.taskMgr.step();app.graphicsEngine.renderFrame()
        if args.screenshot:
            from panda3d.core import Filename
            app.win.saveScreenshot(Filename.fromOsSpecific(str(args.screenshot.resolve())))
        view.input('enter')
        assert m.phase is TurnPhase.OCEAN_ACTIVITY and "4/4" in view.setup_header.text
        assert weak in m.tide.flooded and weak in view.flood_visuals
        assert m.crew["T2-1"].water==weak and m.crew["T2-1"].flotation==FLOTATION_ROUNDS
        assert view.float_rings["T2-1"].enabled and view.visuals[weak].y==0
        assert view.crew_visuals["T2-1"].parent is view.visuals[weak]
        assert not view.action_markers
        assert m.round==1 and m.tide.completed_rounds==0
        for _ in range(4):
            app.taskMgr.step();app.graphicsEngine.renderFrame()
        if args.screenshot:
            post=args.screenshot.with_name(args.screenshot.stem+"_submerged"+args.screenshot.suffix)
            app.win.saveScreenshot(Filename.fromOsSpecific(str(post.resolve())))
        forecast=m.ocean.forecast
        view.input('enter')
        assert m.phase is TurnPhase.PREPARATION and m.active_team==m.teams[1]
        assert m.round==1 and m.tide.completed_rounds==0
        # The same phase order is followed by every remaining team.
        for i in range(1,args.players):
            assert m.active_team==m.teams[i]
            view.input('enter');view.input('enter')
            assert m.phase is TurnPhase.COASTAL_COLLAPSE
            if m.collapse_targets:
                target=max(m.collapse_targets,key=lambda h:m.tide.integrity[h])
                view.click_tile(target)
            view.input('enter')
            assert m.phase is TurnPhase.OCEAN_ACTIVITY
            view.input('enter')
        assert m.round==2 and m.phase is TurnPhase.PREPARATION
        assert m.tide.completed_rounds==1 and m.ocean.current==forecast
        assert m.crew["T2-1"].flotation==FLOTATION_ROUNDS
        view.input('r');assert view.match is m
        view.input('r')
        assert view.match is None and not view.flood_visuals
        # No eligible coast is not a deadlock in calm-water practice.
        view.rising_tide=False
        view.ocean_events=False
        view.rebuild(args.seed)
        view.input('f');view.input('enter')
        m=view.match
        view.input('enter');view.input('enter')
        assert m.phase is TurnPhase.COASTAL_COLLAPSE and not m.collapse_targets
        view.input('enter')
        assert m.phase is TurnPhase.OCEAN_ACTIVITY
        view.input('enter')
        assert m.phase is TurnPhase.PREPARATION and m.active_team==m.teams[1]
        # Discoveries are enabled for the new graphical scenario. Place the
        # second team's Scout on a cache hex and recover it through the G UI.
        from game.discoveries import DiscoveryDeck, DiscoveryKind
        from game.tide import Tide
        view.discoveries=True
        view.rising_tide=True
        view.ocean_events=False
        view.rebuild(2026)
        deck=DiscoveryDeck(view.board)
        tide=Tide(view.board)
        weak,card=next((h,c) for h in tide.coastal_targets()
                       if tide.integrity[h]==1 and (c:=deck.reveal(h)).kind is DiscoveryKind.CACHE)
        inland=next(t.coord for t in sorted(view.board.land,key=lambda t:-t.elevation)
                    if t.coord!=weak)
        view.click_tile(inland);view.input('space')
        view.click_tile(weak);view.input('space')
        view.input('f');view.input('enter')
        m=view.match
        assert not m.discovery_history and not view.discovery_markers
        view.input('enter');view.input('enter')
        view.click_tile(weak);view.input('enter')
        assert m.phase is TurnPhase.OCEAN_ACTIVITY
        assert m.pickups[weak]==card and len(view.discovery_markers)==1
        assert "cache" in view.inspector.text
        view.input('enter');view.input('enter')
        view.click_tile(weak);view.input('g')
        assert view.salvage_mode and len(view.action_markers)==1
        view.input('g');assert not view.salvage_mode
        view.input('g')
        for _ in range(4):
            app.taskMgr.step();app.graphicsEngine.renderFrame()
        if args.screenshot:
            preview=args.screenshot.with_name(args.screenshot.stem+"_supplies"+args.screenshot.suffix)
            app.win.saveScreenshot(Filename.fromOsSpecific(str(preview.resolve())))
        view.click_tile(weak)
        assert not view.salvage_mode and m.inventory()[card.gear]==2
        assert m.points==3 and not m.pickups and not view.discovery_markers
        assert "Recovered" in view.status_text.text
        # Verify dynamically created vessels and wreckage visuals via UI.
        for kind in (DiscoveryKind.VESSEL,DiscoveryKind.WRECKAGE):
            view.rebuild(2026)
            deck=DiscoveryDeck(view.board)
            tide=Tide(view.board)
            target=next(h for h in tide.coastal_targets()
                        if tide.integrity[h]==1 and deck.reveal(h).kind is kind)
            view.input('f');view.input('enter')
            m=view.match
            old=set(m.vessels)
            view.input('enter');view.input('enter')
            view.click_tile(target);view.input('enter')
            assert m.discovery_history[target].discovery.kind is kind
            if kind is DiscoveryKind.VESSEL:
                assert len(set(m.vessels)-old)==1
                assert set(view.vessel_visuals)==set(m.vessels)
            else:
                assert target in m.wreckage and view.discovery_markers
                assert "Entry blocked" in view.inspector.text
        # New marine visuals and phase activation. A seeded default match
        # shows all three creatures; M toggles a legal water-path range.
        from dataclasses import replace
        from game.marine import CreatureKind
        view.creatures_enabled=True
        view.discoveries=True
        view.ocean_events=True
        view.rebuild(2026)
        view.input('f');view.input('enter')
        m=view.match
        assert len(view.creature_visuals)==3
        assert len(view.marine_markers)==1
        next_animal=m.next_creature
        assert next_animal.kind.value in view.ocean_text.text
        view.click_tile(next_animal.coord)
        assert next_animal.kind.value in view.inspector.text
        view.input('m')
        assert view.marine_range_view and len(view.marine_markers)==len(m.marine_range())
        for _ in range(4):
            app.taskMgr.step();app.graphicsEngine.renderFrame()
        if args.screenshot:
            preview=args.screenshot.with_name(args.screenshot.stem+"_marine"+args.screenshot.suffix)
            app.win.saveScreenshot(Filename.fromOsSpecific(str(preview.resolve())))
        view.input('enter');view.input('enter')
        target=max(m.collapse_targets,key=lambda h:m.tide.integrity[h])
        view.click_tile(target);view.input('enter')
        assert m.phase is TurnPhase.OCEAN_ACTIVITY and m.marine.activations==0
        assert next_animal.kind.value in view.actor_text.text
        view.input('enter')
        assert m.marine.activations==1 and m.last_marine.creature_id==next_animal.id
        for animal in m.creatures.values():
            assert view.creature_visuals[animal.id].parent is view.visuals[animal.coord]
        view.input('m')
        assert not view.marine_range_view and len(view.marine_markers)==1
        # Force an adjacent encounter in an isolated visual fixture, while
        # exercising the actual UI phase, damage, selection and H repair.
        view.ocean_events=False
        view.discoveries=False
        view.rebuild(2026)
        view.input('f');view.input('enter')
        m=view.match
        m.marine._index=m.marine._order.index(CreatureKind.LEVIATHAN)
        animal=m.next_creature
        occupied=set(m.marine.positions)|{v.coord for v in m.vessels.values()}
        origin,location=next((h,n) for h in sorted(m.board.tiles) if m.tide.is_water(h)
                             and h not in occupied for n in sorted(h.neighbors())
                             if m.tide.is_water(n) and n not in occupied)
        m.marine._creatures[animal.id]=replace(animal,coord=origin,facing=location)
        boat=next(iter(m.vessels.values()))
        m._vessels[boat.id]=replace(boat,coord=location,hull_strain=1)
        state=m.crew["T2-1"]
        m._crew["T2-1"]=replace(state,land=None,vessel_id=boat.id)
        view._sync_pieces();view._refresh_match()
        view.input('enter');view.input('enter')
        view.click_tile(max(m.collapse_targets,key=lambda h:m.tide.integrity[h]));view.input('enter')
        view.input('enter')
        assert m.last_marine.effect=="hull" and m.vessels[boat.id].hull_strain==2
        assert view.hull_markers[boat.id].enabled
        view.input('enter');view.click_tile(location)
        assert "Disabled" in view.inspector.text and not m.legal_actions(boat.id)
        for _ in range(4):
            app.taskMgr.step();app.graphicsEngine.renderFrame()
        if args.screenshot:
            preview=args.screenshot.with_name(args.screenshot.stem+"_hull"+args.screenshot.suffix)
            app.win.saveScreenshot(Filename.fromOsSpecific(str(preview.resolve())))
        view.input('h')
        assert m.vessels[boat.id].hull_strain==1 and m.points==3
        view.input('h')
        assert m.vessels[boat.id].hull_strain==0 and m.points==2
        assert not view.hull_markers[boat.id].enabled
        view.input('r');view.input('r')
        assert view.match is None and not view.creature_visuals and not view.hull_markers
        # Alpha 4: default shared helm, service-only access, transfers,
        # deliberate abandonment targeting, and live pennant changes.
        view.shared_vessels=True
        view.creatures_enabled=False
        view.ocean_events=False
        view.discoveries=False
        view.rebuild(2026)
        view.input('f');view.input('enter')
        m=view.match
        a,b=list(m.vessels.values())[:2]
        origin=a.coord
        dest=next(h for h in sorted(origin.neighbors()) if m.tide.is_water(h)
                  and m.vessel_at(h) is None and any(m.tide.is_water(n) and n!=origin
                  and m.vessel_at(n) is None for n in h.neighbors()))
        m._vessels[a.id]=replace(a,hull_strain=1)
        m._vessels[b.id]=replace(b,coord=dest,facing=origin)
        for cid,vid in (("T1-1",a.id),("T2-1",a.id),("T2-2",a.id),("T2-3",b.id)):
            m._crew[cid]=replace(m.crew[cid],land=None,vessel_id=vid)
        view._sync_pieces();view._refresh_match()
        view.input('enter');view.click_tile(origin)
        assert view.actor_id=="T1-1"
        assert "Helm: Azure" in view.inspector.text and "service only" in view.inspector.text
        assert sum(flag.enabled for flag in view.helm_markers[a.id])==1
        view.input('tab')
        assert view.actor_id==a.id and not view.action_markers
        assert "Service only" in view.actor_text.text
        for _ in range(4):
            app.taskMgr.step();app.graphicsEngine.renderFrame()
        if args.screenshot:
            preview=args.screenshot.with_name(args.screenshot.stem+"_helm"+args.screenshot.suffix)
            app.win.saveScreenshot(Filename.fromOsSpecific(str(preview.resolve())))
        view.input('h')
        assert m.vessels[a.id].hull_strain==0 and m.points==3
        view.input('tab')
        assert view.actor_id=="T1-1"
        view.click_tile(dest)
        assert m.crew["T1-1"].vessel_id==b.id and m.points==2
        assert m.helm_teams(b.id)==m.teams[:2]
        assert sum(flag.enabled for flag in view.helm_markers[b.id])==2
        assert "Tied helm" in view.inspector.text
        for _ in range(4):
            app.taskMgr.step();app.graphicsEngine.renderFrame()
        if args.screenshot:
            preview=args.screenshot.with_name(args.screenshot.stem+"_tie"+args.screenshot.suffix)
            app.win.saveScreenshot(Filename.fromOsSpecific(str(preview.resolve())))
        water=next(a.destination for a in m.legal_actions("T1-1") if a.kind is ActionKind.ABANDON)
        # Without deliberate B targeting, a click on empty water merely inspects.
        view.click_tile(water)
        assert m.crew["T1-1"].vessel_id==b.id and m.points==2
        view.click_tile(dest);view.input('tab')
        assert view.actor_id=="T1-1"
        view.input('b')
        assert view.abandon_mode and view.action_markers
        view.click_tile(m.board.stations[0].coord)
        assert view.abandon_mode and m.points==2
        view.input('b');assert not view.abandon_mode
        view.input('b')
        for _ in range(4):
            app.taskMgr.step();app.graphicsEngine.renderFrame()
        if args.screenshot:
            preview=args.screenshot.with_name(args.screenshot.stem+"_abandon"+args.screenshot.suffix)
            app.win.saveScreenshot(Filename.fromOsSpecific(str(preview.resolve())))
        view.click_tile(water)
        assert not view.abandon_mode and m.crew["T1-1"].water==water and m.points==1
        assert "STRANDED" in view.inspector.text and m.helm_teams(b.id)==(m.teams[1],)
        assert sum(flag.enabled for flag in view.helm_markers[b.id])==1
        assert view.float_rings["T1-1"].enabled
        if args.players==4:
            # Use a clean fixture for the four-way pennant and inspector layout.
            view.rebuild(2026)
            view.input('f');view.input('enter')
            m=view.match
            boat=next(iter(m.vessels.values()))
            for i in range(1,5):
                cid=f"T{i}-1"
                m._crew[cid]=replace(m.crew[cid],land=None,vessel_id=boat.id)
            view._sync_pieces();view._refresh_match()
            view.click_tile(boat.coord)
            assert len(m.helm_teams(boat.id))==4
            assert sum(flag.enabled for flag in view.helm_markers[boat.id])==4
            assert "Joint helm: 4 teams" in view.inspector.text and "Violet Scout" in view.inspector.text
            for _ in range(4):
                app.taskMgr.step();app.graphicsEngine.renderFrame()
            if args.screenshot:
                preview=args.screenshot.with_name(args.screenshot.stem+"_four_way"+args.screenshot.suffix)
                app.win.saveScreenshot(Filename.fromOsSpecific(str(preview.resolve())))
        view.input('r');view.input('r')
        assert view.match is None and not view.helm_markers and not view.abandon_mode
        # Alpha 5: reveal and collect an actual note, then exercise the modal
        # and one-use preparation abilities in controlled graphical fixtures.
        from game.tactics import TacticKind as Note
        view.tactics_enabled=True
        view.creatures_enabled=False
        view.ocean_events=False
        view.rising_tide=True
        view.discoveries=True
        view.structured_turns=True
        for seed in range(2026,2100):
            board=generate_board(seed)
            tide=Tide(board)
            deck=DiscoveryDeck(board,tactics=True)
            eligible=[(h,deck.reveal(h)) for h in tide.coastal_targets() if tide.integrity[h]==1]
            target=next((h for h,c in eligible if c.kind is DiscoveryKind.TACTIC),None)
            if target is not None:break
        assert target is not None
        view.rebuild(seed)
        dry=next(t.coord for t in view.board.land if t.coord!=target and t.elevation>=3)
        view.click_tile(dry);view.input('space')
        view.click_tile(target);view.input('space')
        view.input('f');view.input('enter')
        m=view.match
        view.input('enter');view.input('enter')
        view.click_tile(target);view.input('enter')
        card=m.pickups[target]
        assert card.tactic and "note" in view.inspector.text
        view.input('enter');view.input('enter')
        view.click_tile(target);view.input('g');view.click_tile(target)
        assert m.tactics_hand()[card.tactic]==1 and m.points==3
        assert target not in m.pickups
        view.input('t')
        assert view.tactical_panel.enabled and not view.hud_left.enabled
        view.input('1')
        assert m.points==3
        view.input('escape')
        assert view.hud_left.enabled
        view.rebuild(2026);view.input('f');view.input('enter')
        m=view.match
        for note in Note:m._tactics[m.active_team][note]=1
        # Real gameplay limits hands to four; use a four-note fixture.
        m._tactics[m.active_team][Note.CLEARANCE]=0
        view.input('t')
        assert view.tactical_panel.enabled
        for _ in range(4):
            app.taskMgr.step();app.graphicsEngine.renderFrame()
        if args.screenshot:
            preview=args.screenshot.with_name(args.screenshot.stem+"_tactics"+args.screenshot.suffix)
            app.win.saveScreenshot(Filename.fromOsSpecific(str(preview.resolve())))
        view.input('1')
        assert m.points==5 and m.tactic_played
        view.input('2')
        assert m.tactics_hand()[Note.ROUTE]==1
        view.input('4')
        assert not m.defense_armed(Note.BEACON)
        view.input('t');view.input('enter')
        assert "5/5 AP" in view.active_text.text
        view.rebuild(2026);view.input('f');view.input('enter')
        m=view.match
        m._tactics[m.active_team][Note.ROUTE]=1
        view.input('t');view.input('2')
        assert view.tactic_mode is Note.ROUTE and view.action_markers
        view.click_tile(m.location("T2-1"))
        assert view.tactic_mode is Note.ROUTE and not m.tactic_played
        for _ in range(4):
            app.taskMgr.step();app.graphicsEngine.renderFrame()
        if args.screenshot:
            preview=args.screenshot.with_name(args.screenshot.stem+"_target"+args.screenshot.suffix)
            app.win.saveScreenshot(Filename.fromOsSpecific(str(preview.resolve())))
        view.click_tile(m.location("T1-1"))
        assert m.route_target=="T1-1" and view.tactic_mode is None
        view.input('enter');view.click_tile(m.location("T1-1"))
        assert "Route:" in view.actor_text.text
        view.rebuild(2026);view.input('f');view.input('enter')
        m=view.match
        h=next(h for h in m.board.tiles if m.tide.is_water(h)
               and any(h.distance(m.location(cid))<=2 for cid in m.crew if m.owns_crew(cid)))
        m._wreckage[h]=2
        m._tactics[m.active_team][Note.CLEARANCE]=1
        view._sync_pieces();view.input('t');view.input('3')
        assert view.tactic_mode is Note.CLEARANCE and view.action_markers
        view.click_tile(h)
        assert h not in m.wreckage and m.points==4 and m.tactic_played
        view.input('r');view.input('r')
        assert view.match is None and not view.tactical_panel.enabled and view.tactic_mode is None
        # Alpha 6: specialization guide, private scout survey, engineer,
        # medical aid, extended researcher reach, and explicit shore entry.
        from game.discoveries import Discovery
        view.specializations_enabled=True
        view.rebuild(2026);view.input('i')
        assert view.role_panel.enabled and not view.hud_left.enabled
        for _ in range(4):
            app.taskMgr.step();app.graphicsEngine.renderFrame()
        if args.screenshot:
            preview=args.screenshot.with_name(args.screenshot.stem+"_roles"+args.screenshot.suffix)
            app.win.saveScreenshot(Filename.fromOsSpecific(str(preview.resolve())))
        view.input('escape');assert not view.role_panel.enabled
        view.input('f');view.input('enter');view.input('enter')
        m=view.match
        cid="T1-1"
        view.click_tile(m.location(cid));view.input('k')
        assert view.specialty_mode and m.specialty_targets(cid)
        h=m.specialty_targets(cid)[0]
        view.click_tile(m.board.stations[0].coord)
        assert view.specialty_mode and m.points==4
        for _ in range(4):
            app.taskMgr.step();app.graphicsEngine.renderFrame()
        if args.screenshot:
            preview=args.screenshot.with_name(args.screenshot.stem+"_specialty"+args.screenshot.suffix)
            app.win.saveScreenshot(Filename.fromOsSpecific(str(preview.resolve())))
        view.click_tile(h)
        assert m.surveyed_discovery(h) is not None and m.points==3
        assert "Survey (your team only)" in view.inspector.text and not view.specialty_mode
        surveyed=h
        view.input('enter')
        coast=max(m.collapse_targets,key=lambda h:m.tide.integrity[h])
        view.click_tile(coast);view.input('enter');view.input('enter')
        assert m.surveyed_discovery(surveyed) is None
        view.click_tile(surveyed)
        assert "Survey (your team only)" not in view.inspector.text
        # Fresh fixture with deliberately placed actors for targeted actions.
        view.rebuild(2026);view.input('f');view.input('enter');view.input('enter')
        m=view.match
        def coast_pair():
            return next((tile.coord,n) for tile in m.board.land if m.crew_at(tile.coord) is None
                        for n in tile.coord.neighbors() if m.tide.is_water(n)
                        and m.vessel_at(n) is None and m.crew_at(n) is None and not m._water_entry_blocked(n))
        origin,h=next((tile.coord,n.coord) for tile in m.board.land if m.crew_at(tile.coord) is None
                      for n in m.board.neighbors(tile.coord) if n.is_land and n.stability>1 and m.crew_at(n.coord) is None)
        m._crew["T1-2"]=replace(m.crew["T1-2"],land=origin)
        m.tide._integrity[h]-=1
        before=m.tide.integrity[h]
        view._sync_pieces();view.click_tile(origin);view.input('k')
        assert view.specialty_mode and h in m.specialty_targets("T1-2")
        view.click_tile(h)
        assert m.tide.integrity[h]==before+1 and m.points==3
        origin,h=coast_pair()
        m._crew["T1-3"]=replace(m.crew["T1-3"],land=origin)
        m._crew["T1-1"]=replace(m.crew["T1-1"],land=None,water=h,flotation=1)
        view._sync_pieces();view.input('c');view.click_tile(origin);view.input('k')
        assert view.specialty_mode and h in m.specialty_targets("T1-3")
        view.click_tile(h)
        assert m.crew["T1-1"].flotation==2 and m.points==2
        origin,_=coast_pair()
        m._crew["T1-4"]=replace(m.crew["T1-4"],land=origin)
        h=next(h for h in m.board.tiles if h.distance(origin)==2 and m.tide.is_water(h))
        m._pickups[h]=Discovery(DiscoveryKind.CACHE,gear=Gear.JACKET)
        view._sync_pieces();view.input('c');view.click_tile(origin);view.input('g')
        assert view.salvage_mode and h in m.recoverable("T1-4")
        view.click_tile(h)
        assert m.inventory()[Gear.JACKET]==2 and m.points==1
        boat=next(iter(m.vessels.values()))
        m._crew["T1-2"]=replace(m.crew["T1-2"],land=None,vessel_id=boat.id)
        m._vessels[boat.id]=replace(boat,hull_strain=2)
        view._sync_pieces();view.input('c');view.click_tile(boat.coord)
        assert "0 AP" in view.inspector.text
        view.input('h')
        assert m.points==1 and m.vessels[boat.id].hull_strain==1
        view.input('h')
        assert m.points==0 and m.vessels[boat.id].hull_strain==0
        # Deliberate shore entry cannot happen from ordinary move targeting.
        view.rebuild(2026);view.input('f');view.input('enter');view.input('enter')
        m=view.match;origin,h=coast_pair()
        m._crew["T1-3"]=replace(m.crew["T1-3"],land=origin)
        view._sync_pieces();view.click_tile(origin);view.click_tile(h)
        assert m.crew["T1-3"].land==origin and m.points==4
        view.click_tile(origin);view.input('b')
        assert view.abandon_mode and view.action_markers
        view.input('b');assert not view.abandon_mode
        view.input('b');view.click_tile(h)
        assert m.crew["T1-3"].water==h and m.crew["T1-3"].flotation==3 and m.points==2
        assert "STRANDED" in view.inspector.text and not view.abandon_mode
        view.input('r');view.input('r')
        assert view.match is None and not view.specialty_mode and not view.role_panel.enabled
        # Alpha 6 Update 1: crew identity tags and selected passenger labels.
        from graphics.crew_identity import ROLE_CODES
        view.rebuild(2026);view.input('f')
        assert len(view.crew_identity.role_tags)==CREW_PER_TEAM*args.players
        view.input('enter');view.input('enter')
        m=view.match
        for cid,role in (("T1-1","Scout 1"),("T1-2","Engineer"),("T1-3","Medic"),("T1-4","Researcher"),("T1-5","Scout 2"),("T1-6","Scout 3")):
            view.input('c');view.click_tile(m.location(cid))
            for _ in range(3):
                app.taskMgr.step();app.graphicsEngine.renderFrame()
            tag=view.crew_identity.role_tags[cid]
            assert tag.style=="selected" and tag.label.text==f"Coral {role}"
            assert tag.root.enabled and view.inspector_header.text==f"CORAL {role.upper()}"
            assert tag.root.collider is None and tag.background.collider is None
        if args.screenshot:
            preview=args.screenshot.with_name(args.screenshot.stem+"_identity"+args.screenshot.suffix)
            app.win.saveScreenshot(Filename.fromOsSpecific(str(preview.resolve())))
        # Orbit and zoom: labels track the actual orthographic rendering camera.
        selected=view.crew_identity.role_tags["T1-4"]
        old_pos=Vec3(selected.root.position)
        view.yaw+=20;view.zoom=24;view._apply_camera();view._refresh_crew_identity()
        assert selected.root.enabled and selected.root.position!=old_pos
        view.reset_camera()
        # Verify unselected hover expands correctly, using the overlay API.
        view.input('c')
        view.crew_identity.refresh(view.crew_visuals,{cid:c.crew for cid,c in m.crew.items()},set(),hovered_id="T2-3")
        assert view.crew_identity.role_tags["T2-3"].label.text=="Azure Medic"
        assert view.crew_identity.role_tags["T1-4"].label.text==ROLE_CODES["Researcher"]
        boat=next(iter(m.vessels.values()))
        for cid in ("T1-2","T1-3"):
            m._crew[cid]=replace(m.crew[cid],land=None,vessel_id=boat.id)
        view._sync_pieces();view.input('c');view.click_tile(boat.coord)
        view.input('tab')
        assert view.actor_id=="T1-2" and view.inspector_header.text=="CORAL ENGINEER"
        assert view.crew_identity.role_tags["T1-2"].label.text=="Coral Engineer"
        assert not view.crew_identity.role_tags["T1-3"].root.enabled
        for _ in range(3):
            app.taskMgr.step();app.graphicsEngine.renderFrame()
        if args.screenshot:
            preview=args.screenshot.with_name(args.screenshot.stem+"_passenger_identity"+args.screenshot.suffix)
            app.win.saveScreenshot(Filename.fromOsSpecific(str(preview.resolve())))
        view.input('tab');assert view.inspector_header.text=="CORAL MEDIC"
        view.input('i')
        assert not view.crew_identity.enabled
        view.input('escape');view._refresh_crew_identity()
        assert view.crew_identity.enabled
        view.input('c');assert view.inspector_header.text=="TILE INSPECTOR"
        # Resolved crew lose their labels, and reset destroys all old tags.
        cid="T1-4";state=m.crew[cid]
        m._crew[cid]=replace(state,land=None,evacuated_at=m.board.stations[0].coord)
        view._sync_pieces();view._refresh_crew_identity()
        assert not view.crew_identity.role_tags[cid].root.enabled
        view.input('r');view.input('r')
        assert not view.crew_identity.role_tags
        # Alpha 7: artifact selection, collection, cargo, evacuation and flooding.
        view.artifacts_enabled=True
        from game.artifacts import generate_artifact_sites
        def hidden_site_deployment():
            view.rebuild(2026)
            all_sites=generate_artifact_sites(view.board)
            assert len(all_sites)==12 and not view.artifact_visuals
            h=next(h for h in all_sites if any(not view.board.tiles[n].is_land for n in h.neighbors()))
            origin=next(n for n in h.neighbors() if view.board.tiles[n].is_land)
            # Inspect, place and undo on the secret tile: no treasure clue during setup.
            view.click_tile(h)
            assert all_sites[h].artifact.kind.label not in view.inspector.text
            view.input('space')
            assert not view.artifact_visuals and all_sites[h].artifact.kind.label not in view.inspector.text
            view.input('backspace')
            for crew in view.deployment.crew:
                coord=origin if crew.id=="T1-1" else next(
                    t.coord for t in view.board.land if t.coord not in (h,origin)
                    and view.deployment.valid_target(t.coord)
                    and (crew.role!="Researcher" or t.coord.distance(h)>1))
                view.click_tile(coord);view.input('space')
            assert not view.artifact_visuals
            view.click_tile(h)
            assert all_sites[h].artifact.kind.label not in view.inspector.text
            if args.screenshot:
                for _ in range(4):
                    app.taskMgr.step();app.graphicsEngine.renderFrame()
                preview=args.screenshot.with_name(args.screenshot.stem+"_hidden_setup"+args.screenshot.suffix)
                app.win.saveScreenshot(Filename.fromOsSpecific(str(preview.resolve())))
            view.input('enter');view.input('enter')
            assert h not in view.match.artifact_sites and h not in view.artifact_visuals
            assert set(view.artifact_visuals)==set(view.match.artifact_sites)
            return h,origin
        h,origin=hidden_site_deployment()
        m=view.match
        view.click_tile(h)
        assert generate_artifact_sites(view.board)[h].artifact.kind.label not in view.inspector.text
        view.click_tile(origin)
        assert h not in m.artifact_targets("T1-1")
        view.click_tile(h)
        assert h in view.artifact_visuals and h in m.artifact_targets("T1-1")
        assert m.artifact_sites[h].artifact.kind.label in view.inspector.text
        assert not m.artifact_cargo("T1-1")
        if args.screenshot:
            for _ in range(4):
                app.taskMgr.step();app.graphicsEngine.renderFrame()
            preview=args.screenshot.with_name(args.screenshot.stem+"_treasure_found"+args.screenshot.suffix)
            app.win.saveScreenshot(Filename.fromOsSpecific(str(preview.resolve())))
        view.click_tile(origin)
        assert h in view.artifact_visuals
        # Fresh match for the original Researcher collection and scoring cases.
        view.rebuild(2026);view.input('f')
        assert not view.artifact_visuals
        view.input('enter');view.input('enter')
        m=view.match
        cid="T1-4"
        h=next(h for h in m._artifacts.sites if m.crew_at(h) is None)
        m._crew[cid]=replace(m.crew[cid],land=h)
        m._discover_artifacts()
        view._sync_pieces();view.click_tile(h);view.input('j')
        assert view.artifact_mode and h in m.artifact_targets(cid) and view.action_markers
        for _ in range(4):
            app.taskMgr.step();app.graphicsEngine.renderFrame()
        if args.screenshot:
            preview=args.screenshot.with_name(args.screenshot.stem+"_artifacts"+args.screenshot.suffix)
            app.win.saveScreenshot(Filename.fromOsSpecific(str(preview.resolve())))
        view.click_tile(m.board.stations[0].coord)
        assert view.artifact_mode and m.points==4
        view.click_tile(h)
        assert h not in view.artifact_visuals and len(m.artifact_cargo(cid))==1 and m.points==3
        assert "Cargo: 1/2" in view.inspector.text
        assert view.crew_identity.role_tags[cid].label.text.endswith("[1]")
        assert m.score(m.teams[0]).artifact_points==0
        h=next(h for h in m._artifacts.sites if m.crew_at(h) is None)
        m._crew[cid]=replace(m.crew[cid],land=h)
        m._discover_artifacts()
        view._sync_pieces();view.input('c');view.click_tile(h);view.input('j');view.click_tile(h)
        assert len(m.artifact_cargo(cid))==2 and m.points==2
        assert "Cargo: 2/2" in view.inspector.text
        station,water=next((s.coord,n) for s in m.board.stations for n in s.coord.neighbors()
                           if m.tide.is_water(n) and m.vessel_at(n) is None and m.crew_at(n) is None
                           and not m._water_entry_blocked(n))
        m._crew[cid]=replace(m.crew[cid],land=None,water=water,flotation=2)
        view._sync_pieces();view.input('c');view.click_tile(water);view.click_tile(station)
        score=m.score(m.teams[0])
        assert score.base==6 and score.artifact_points==m.artifact_value(cid)
        assert score.total==6+score.artifact_points
        assert not view.crew_identity.role_tags[cid].root.enabled
        view.input('o')
        assert view.scorecard.enabled and view.scorecard.rows[0][-1].text==f"+{score.artifact_points}"
        for _ in range(4):
            app.taskMgr.step();app.graphicsEngine.renderFrame()
        if args.screenshot:
            preview=args.screenshot.with_name(args.screenshot.stem+"_artifact_score"+args.screenshot.suffix)
            app.win.saveScreenshot(Filename.fromOsSpecific(str(preview.resolve())))
        view.input('o')
        # Update 3: bank cargo without removing the carrier, then sail again.
        view.rebuild(2026);view.input('f');view.input('enter');view.input('enter')
        m=view.match;cid="T1-4"
        h=next(h for h in m._artifacts.sites if m.crew_at(h) is None)
        m._crew[cid]=replace(m.crew[cid],land=h)
        m._discover_artifacts()
        view._sync_pieces();view.click_tile(h);view.input('j');view.click_tile(h)
        value=m.artifact_value(cid)
        station,water=next((s.coord,n) for s in m.board.stations for n in s.coord.neighbors()
                            if m.tide.is_water(n) and m.vessel_at(n) is None and m.crew_at(n) is None
                            and not m._water_entry_blocked(n))
        vid=next(iter(m.vessels))
        m._vessels[vid]=replace(m.vessels[vid],coord=water)
        m._crew[cid]=replace(m.crew[cid],land=None,vessel_id=vid)
        view._sync_pieces();view.input('c');view.click_tile(water)
        assert view.actor_id==vid
        view.input('p');assert not view.artifact_mode and m.points==3
        view.input('tab');assert view.actor_id==cid
        view.input('p');assert view.artifact_mode=="deposit" and view.action_markers
        assert station in m.deposit_targets(cid)
        if args.screenshot:
            for _ in range(4):
                app.taskMgr.step();app.graphicsEngine.renderFrame()
            preview=args.screenshot.with_name(args.screenshot.stem+"_deposit_target"+args.screenshot.suffix)
            app.win.saveScreenshot(Filename.fromOsSpecific(str(preview.resolve())))
        view.click_tile(h)
        assert view.artifact_mode=="deposit" and m.points==3 and m.artifact_cargo(cid)
        view.input('p');assert not view.artifact_mode
        view.input('p');view.click_tile(station)
        assert not view.artifact_mode and m.points==2 and not m.artifact_cargo(cid)
        assert m.crew[cid].vessel_id==vid and m.rescued_count()==0
        assert m.score(m.teams[0]).artifact_points==value and "Cargo: 0/2" in view.inspector.text
        assert not view.crew_identity.role_tags[cid].label.text.endswith("[1]")
        view.input('o')
        assert view.scorecard.rows[0][-1].text==f"+{value}"
        if args.screenshot:
            for _ in range(4):
                app.taskMgr.step();app.graphicsEngine.renderFrame()
            preview=args.screenshot.with_name(args.screenshot.stem+"_deposit_score"+args.screenshot.suffix)
            app.win.saveScreenshot(Filename.fromOsSpecific(str(preview.resolve())))
        view.input('o');view.input('p');assert not view.artifact_mode and m.points==2
        view.input('tab');assert view.actor_id==vid
        dest=next(a.destination for a in m.legal_actions(vid) if a.kind==ActionKind.SAIL)
        view.click_tile(dest)
        assert m.location(cid)==dest and not m.crew[cid].resolved and m.score(m.teams[0]).artifact_points==value
        h,_=hidden_site_deployment()
        m=view.match
        assert h in m.tide.coastal_targets()
        m.tide._integrity[h]=1
        view.input('enter');view.click_tile(h);view.input('enter')
        assert m.artifact_sites[h].floating and view._artifact_visual_state[h].floating
        assert "floats through" in view.inspector.text
        view.input('r');view.input('r')
        assert view.match is None and not view.artifact_visuals and not view.artifact_mode
        # Alpha 8: actual collapse confirmation, one complete final round,
        # rescue during the warning, catastrophic board sync and results.
        from math import ceil
        from game.catastrophe import SurgeStage
        view.pace=STANDARD  # Standard pacing with the tuned crew profile
        view.crew_balance=TUNED
        view.fleet_balance=FLEET_TUNED
        view.catastrophe_enabled=True
        view.rising_tide=True;view.ocean_events=False;view.creatures_enabled=False
        view.rebuild(2026);view.input('f');view.input('enter')
        m=view.match
        assert m.surge_stage is SurgeStage.STABLE and not view.surge_banner.enabled
        assert m.pace==STANDARD and m.turn_budget==5 and m.points==5
        assert m.tide.interval==4 and "Rise: 4r" in view.tide_text.text
        assert "Standard" in view.version_text.text and "5 AP ready" in view.active_text.text
        if args.screenshot:
            for _ in range(4):
                app.taskMgr.step();app.graphicsEngine.renderFrame()
            preview=args.screenshot.with_name(args.screenshot.stem+"_standard"+args.screenshot.suffix)
            app.win.saveScreenshot(Filename.fromOsSpecific(str(preview.resolve())))
        station,water=next((s.coord,n) for s in m.board.stations for n in s.coord.neighbors()
                            if m.tide.is_water(n) and m.vessel_at(n) is None)
        vid=next(iter(m.vessels));cid="T1-1"
        m._vessels[vid]=replace(m.vessels[vid],coord=water)
        m._crew[cid]=replace(m.crew[cid],land=None,vessel_id=vid)
        target=next(h for h in m.tide.coastal_targets() if m.crew_at(h) is None)
        # Arrange a near-threshold board without disturbing deployed crew.
        count=ceil(m.surge._threshold*len(m.board.land)/100)-1
        flooded=[t.coord for t in m.board.land if m.crew_at(t.coord) is None and t.coord!=target][:count]
        assert len(flooded)==count
        for h in flooded:m.tide._integrity[h]=0
        m.tide._flooded.update(flooded);m._artifacts.flood(flooded,m.round)
        m.tide._integrity[target]=1
        view._sync_tide();view._sync_pieces();view._refresh_match()
        assert m.surge.final_round is None
        view.input('enter');view.input('enter');view.click_tile(target);view.input('enter')
        assert m.surge_stage is SurgeStage.WARNING and view.surge_banner.enabled
        assert "Final round begins next" in view.surge_detail.text
        if args.screenshot:
            for _ in range(4):
                app.taskMgr.step();app.graphicsEngine.renderFrame()
            preview=args.screenshot.with_name(args.screenshot.stem+"_surge_warning"+args.screenshot.suffix)
            app.win.saveScreenshot(Filename.fromOsSpecific(str(preview.resolve())))
        view.input('enter')
        def finish_graphical_turn():
            if m.phase==TurnPhase.PREPARATION:view.input('enter')
            if m.phase==TurnPhase.MANEUVER:view.input('enter')
            if m.phase==TurnPhase.COASTAL_COLLAPSE:
                if m.collapse_targets:view.click_tile(max(m.collapse_targets,key=lambda h:m.tide.integrity[h]))
                view.input('enter')
            if m.phase==TurnPhase.OCEAN_ACTIVITY:view.input('enter')
        while m.round==1:finish_graphical_turn()
        assert m.round==2 and m.surge_stage is SurgeStage.FINAL_ROUND
        assert m.points==5 and m.turn_budget==5
        assert "FINAL ROUND" in view.surge_detail.text
        if args.screenshot:
            for _ in range(4):
                app.taskMgr.step();app.graphicsEngine.renderFrame()
            preview=args.screenshot.with_name(args.screenshot.stem+"_surge_final_round"+args.screenshot.suffix)
            app.win.saveScreenshot(Filename.fromOsSpecific(str(preview.resolve())))
        # Use the actual GUI during the final round to save one passenger.
        view.input('enter');view.click_tile(water);view.input('tab')
        assert view.actor_id==cid
        view.click_tile(station)
        assert m.crew[cid].rescued
        teams=[]
        while not m.finished:
            teams.append(m.active_team);finish_graphical_turn()
        assert tuple(teams)==m.teams and m.last_surge.round==2
        assert m.finished and m.score(m.teams[0]).base==4 and m.results.winners==(m.teams[0],)
        assert view.scorecard.enabled and "GREAT SURGE" in view.scorecard.heading.text
        assert not m.vessels and not m.artifact_sites and not view.artifact_visuals
        assert view.flood_visuals==m.tide.flooded=={t.coord for t in m.board.land}
        if args.screenshot:
            for _ in range(4):
                app.taskMgr.step();app.graphicsEngine.renderFrame()
            preview=args.screenshot.with_name(args.screenshot.stem+"_surge_results"+args.screenshot.suffix)
            app.win.saveScreenshot(Filename.fromOsSpecific(str(preview.resolve())))
        view.input('o')
        assert view.surge_banner.enabled and view.surge_head.text=="THE GREAT SURGE"
        assert all(not root.enabled for root in view.vessel_visuals.values())
        assert all(not root.enabled for root in view.crew_visuals.values())
        if args.screenshot:
            for _ in range(4):
                app.taskMgr.step();app.graphicsEngine.renderFrame()
            preview=args.screenshot.with_name(args.screenshot.stem+"_surge_board"+args.screenshot.suffix)
            app.win.saveScreenshot(Filename.fromOsSpecific(str(preview.resolve())))
        view.input('r');view.input('r')
        assert view.match is None and not view.surge_banner.enabled and not view.flood_visuals
        view.input("f");view.input("enter")
        assert view.match.pace==STANDARD and view.match.points==5 and view.match.crew_balance==TUNED
        assert view.match.fleet_balance==FLEET_TUNED
        assert len(view.match.vessels)==FLEET_TUNED.starting_boats(args.players)
        view.input("i")
        assert view.role_panel.values["Scout"].text=="4 rescue pts"
        assert "+2 flotation" in view.role_panel.targeted["Medic"].text
        assert "standard artifact prices" in view.role_panel.targeted["Researcher"].text
        # Update 2: visibly verify starting fleet, real marine schedule and a
        # discounted rescue approach through the normal click-to-move controls.
        view.input("escape")
        view.creatures_enabled=True
        view.rebuild(2026);view.input("f");view.input("enter")
        m=view.match
        assert len(m.vessels)==FLEET_TUNED.starting_boats(args.players)
        assert m.marine_due and m.next_creature is not None
        view._refresh_match()
        assert m.next_creature.kind.value in view.ocean_text.text
        # Arrange an empty boat and a swimmer two water hexes apart.
        vid=next(iter(m.vessels))
        clear={h for h in m.board.tiles if m.tide.is_water(h) and m.vessel_at(h) is None
               and m.crew_at(h) is None and not m._water_entry_blocked(h)}
        origin,dest,target=next((h,n,t) for h in sorted(clear) for n in sorted(set(h.neighbors()) & clear)
                                for t in sorted(set(n.neighbors()) & clear) if h.distance(t)==2)
        m._vessels[vid]=replace(m.vessels[vid],coord=origin)
        m._crew["T1-1"]=replace(m.crew["T1-1"],land=None,water=target,flotation=2)
        view._sync_pieces();view._refresh_match()
        view.input("enter");view.click_tile(origin)
        assert view.actor_id==vid and "Rescue approach: 1 AP base" in view.inspector.text
        assert next(a.cost for a in m.legal_actions(vid) if a.destination==dest)==1
        if args.screenshot:
            for _ in range(3):
                app.taskMgr.step();app.graphicsEngine.renderFrame()
            preview=args.screenshot.with_name(args.screenshot.stem+"_emergency_dispatch"+args.screenshot.suffix)
            app.win.saveScreenshot(Filename.fromOsSpecific(str(preview.resolve())))
        view.click_tile(dest)
        assert m.location(vid)==dest and m.points==4
        for slot in range(args.players):
            assert m.active_team.id==slot+1
            due=slot in FLEET_TUNED.marine_slots(args.players,1)
            assert m.marine_due==due
            if not due:
                assert "Marine: quiet this turn" in view.ocean_text.text
                view.input("m")
                assert not view.marine_markers and not view.marine_range_view
                if args.screenshot:
                    for _ in range(3):
                        app.taskMgr.step();app.graphicsEngine.renderFrame()
                    preview=args.screenshot.with_name(args.screenshot.stem+"_fleet_quiet"+args.screenshot.suffix)
                    app.win.saveScreenshot(Filename.fromOsSpecific(str(preview.resolve())))
            before=m.marine.activations;finish_graphical_turn()
            assert m.marine.activations==before+int(due)
        assert m.round==2 and m.marine.activations==2 and m.points==5
        # RC1: a modal or camera command must cancel a pending destructive reset.
        view.input("r")
        assert view.pending_reset=="r" and view.match is m
        view.input("r up")
        assert view.pending_reset=="r"
        view.input("i")
        assert view.role_panel.enabled and view.pending_reset is None
        view.input("escape")
        view.input("r")
        assert view.match is m and view.pending_reset=="r"
        view.input("home")
        assert view.match is m and view.pending_reset is None
        view.input("r");view.input("r")
        assert view.match is None and view.pending_reset is None
        assert view.pace==STANDARD and view.crew_balance==TUNED and view.fleet_balance==FLEET_TUNED
        print("GRAPHICS SMOKE TEST PASSED")
        app.destroy()
    else:
        app.run()

if __name__=="__main__":
    main()
