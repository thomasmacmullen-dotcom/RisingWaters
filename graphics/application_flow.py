"""Application-level screen and match ownership; gameplay stays in IslandScene."""
from ursina import application
from graphics.island_scene import IslandScene
from graphics.main_menu import MainMenu
from dataclasses import replace


class ApplicationFlow:
    def __init__(self, config):
        self.view = None
        self.menu = MainMenu(config, self.start, application.quit,
                             self.return_to_menu, self.resume)

    def start(self, config, *, start_match=False):
        if self.view is not None:
            raise RuntimeError("Discard the current expedition before launching another.")
        self.menu.config = config
        self.menu.hide()
        self.view = IslandScene(**config.scene_kwargs(), on_menu=self.request_menu)
        if config.auto_deploy or start_match:
            self.view.input("f")
        if start_match:
            self.view.input("enter")
        return self.view

    def request_menu(self):
        if self.view is None or self.menu.enabled:
            return
        # Hide both scene graphs and pause every gameplay input handler.
        self.view.enabled = False
        self.view.ui_root.enabled = False
        self.menu.show_confirmation()
        self.menu.enabled = True

    def resume(self):
        if self.view is None:
            return
        self.menu.hide()
        self.view.ui_root.enabled = True
        self.view.enabled = True

    def return_to_menu(self):
        if self.view is None:
            return
        # Setup keyboard shortcuts may have changed the team count or seed.
        # Keep those choices for convenience, never retain the old match.
        self.menu.config = replace(self.menu.config, players=self.view.players,
                                   seed=self.view.board.seed)
        self.view.dispose()
        self.view = None
        self.menu.show_home()
        self.menu.enabled = True
