"""Exercise real desktop menu entities and callbacks on an offscreen renderer."""
from panda3d.core import Filename
from ursina import scene, window
from game.balance import ALPHA8, BASELINE, FLEET_BASELINE, STANDARD, TUNED, FLEET_TUNED


def run_menu_smoke(app, flow, config, screenshot=None):
    menu = flow.menu

    def render():
        for _ in range(3):
            app.taskMgr.step()
            app.graphicsEngine.renderFrame()

    def capture(suffix):
        render()
        if screenshot is not None:
            p = screenshot if not suffix else screenshot.with_name(screenshot.stem+suffix+screenshot.suffix)
            assert app.win.saveScreenshot(Filename.fromOsSpecific(str(p.resolve())))

    assert menu.enabled and menu.screen == "home" and flow.view is None
    capture("")
    menu.controls_button.on_click()
    assert menu.screen == "help"
    capture("_help")
    menu.back_button.on_click()
    menu.new_game_button.on_click()
    assert menu.screen == "setup"
    assert menu.config.players == config.players
    capture("_setup")
    menu.seed_field.text = "invalid"
    menu.start_button.on_click()
    assert flow.view is None and menu.error.text
    # All six option groups use the same real button bindings.
    for name, value in (("players", config.players), ("pace", "alpha8"),
                        ("crew_balance", "beta1"), ("fleet_balance", "beta1"),
                        ("calm", True), ("auto_deploy", True)):
        menu.choices[name, value].on_click()
        assert getattr(menu.config, name) == value
    menu.random_button.on_click()
    assert menu.seed_field.text.isdecimal()
    menu.seed_field.text = "-731"
    menu.start_button.on_click()
    view = flow.view
    assert not menu.enabled and view.enabled and view.ui_root.enabled
    assert view.board.seed == -731 and view.players == config.players
    assert view.match is None and view.deployment.complete
    assert view.pace is ALPHA8 and view.crew_balance is BASELINE and view.fleet_balance is FLEET_BASELINE
    assert not view.rising_tide and not view.ocean_events
    view.input("enter")
    match = view.match
    assert match is not None and not match.tide.enabled and not match.marine.enabled
    view.input("i")
    view.input("escape")
    assert not view.role_panel.enabled and not menu.enabled
    view.input("escape")
    assert menu.screen == "confirm" and menu.enabled and not view.enabled and not view.ui_root.enabled
    capture("_confirm")
    # The real dispatch path, including the disabled ancestor check, cannot
    # advance the paused match while the confirmation is open.
    phase, round_number, points = match.phase, match.round, match.points
    app.input("enter", is_raw=True)
    assert (match.phase, match.round, match.points) == (phase, round_number, points)
    app.input("escape", is_raw=True)
    assert not menu.enabled
    assert flow.view is view and view.match is match and view.ui_root.enabled and view.enabled
    view.input("escape")
    menu.cancel_button.on_click()
    assert flow.view is view and view.match is match and not menu.enabled
    view.input("escape")
    menu.confirm_button.on_click()
    render()
    assert flow.view is None and menu.screen == "home" and menu.enabled
    assert view not in scene.entities and view.ui_root not in scene.entities
    # Begin a new match with stable defaults and manual deployment.
    menu.new_game_button.on_click()
    for name, value in (("players", 4 if config.players != 4 else 2), ("pace", "standard"),
                        ("crew_balance", "tuned"), ("fleet_balance", "tuned"),
                        ("calm", False), ("auto_deploy", False)):
        menu.choices[name, value].on_click()
    menu.seed_field.text = "42"
    menu.start_button.on_click()
    new_view = flow.view
    assert new_view is not view and new_view.board.seed == 42
    assert new_view.match is None and not new_view.deployment.placements
    assert new_view.pace is STANDARD and new_view.crew_balance is TUNED and new_view.fleet_balance is FLEET_TUNED
    new_view.input("f")
    new_view.input("enter")
    assert new_view.match.tide.enabled and new_view.match.marine.enabled
    new_view.input("escape")
    menu.confirm_button.on_click()
    render()
    # Command-line quick start uses this same flow, without menu configuration.
    flow.start(config, start_match=True)
    assert flow.view.match is not None and not menu.enabled
    flow.request_menu()
    menu.confirm_button.on_click()
    render()
    assert flow.view is None and menu.enabled
    print("MENU GRAPHICS SMOKE TEST PASSED")
