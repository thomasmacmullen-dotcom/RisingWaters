"""Interactive board view, input handling and a compact inspection HUD."""
from math import atan2, cos, degrees, radians, sin
from random import Random
from ursina import (Entity, Text, Button, Vec3, color, camera, window, mouse, held_keys,
                    time, destroy, application, scene)
from game import VERSION
from game.board import Terrain, generate_board
from graphics.geometry import prism, cone, selection_ring
from game.deployment import Deployment, DeploymentError, CREW_PER_TEAM
from graphics.pieces import crew_piece, vessel_piece, cube
from game.maneuver import Match, ManeuverError, ActionKind, VESSEL_CAPACITY
from game.balance import ALPHA8, STANDARD, BASELINE, TUNED, FLEET_BASELINE, FLEET_TUNED
from game.catastrophe import SurgeStage
from game.ocean import EventKind
from game.equipment import EquipmentKind, EQUIPMENT_KEYS, EQUIPMENT_HINTS
from graphics.ocean_visuals import event_mark
from graphics.scorecard import Scorecard
from graphics.tactical_panel import TacticalPanel
from graphics.role_panel import RolePanel
from graphics.crew_identity import CrewIdentityOverlay
from graphics.artifact_visuals import artifact_marker, ARTIFACT_TARGET
from game.specializations import ROLE_HINTS
from game.tactics import TacticKind, DEFENSIVE_TACTICS, HAND_LIMIT
from game.phases import TurnPhase, PHASE_ORDER
from game.discoveries import DiscoveryKind
from game.marine import CREATURE_HINTS, MAX_HULL_STRAIN
from graphics.marine_visuals import creature_piece, MARINE_COLORS

PALETTE = {
    Terrain.SEA: (24, 106, 138), Terrain.LOWLAND: (223, 188, 122),
    Terrain.GRASSLAND: (116, 164, 91), Terrain.HIGHLAND: (54, 115, 86),
    Terrain.PEAK: (156, 155, 148), Terrain.STATION: (71, 182, 190),
}
FLOOD_COLOR = (46, 148, 173)
EROSION_COLOR = (255, 96, 132)
WATER_ENTRY_ACTIONS=(ActionKind.ABANDON,ActionKind.ENTER_WATER)
SPECIALTY_COLOR=(108,231,221)

HEIGHT = {Terrain.SEA: 0, Terrain.LOWLAND: .32, Terrain.GRASSLAND: .72,
          Terrain.HIGHLAND: 1.16, Terrain.PEAK: 1.72, Terrain.STATION: .12}

class IslandScene(Entity):
    def __init__(self, seed, players=2, rising_tide=True, ocean_events=True, structured_turns=True, discoveries=True, creatures=True, shared_vessels=True, tactics=True, specializations=True, artifacts=True, catastrophe=True, pace=STANDARD, crew_balance=TUNED, fleet_balance=FLEET_TUNED, on_menu=None, **kwargs):
        super().__init__(**kwargs)
        self.on_menu = on_menu
        self.ui_root = Entity(parent=camera.ui)
        self.players = players
        self.rising_tide = rising_tide
        self.ocean_events = ocean_events
        self.structured_turns = structured_turns
        self.discoveries = discoveries
        self.creatures_enabled = creatures
        self.shared_vessels = shared_vessels
        self.tactics_enabled = tactics
        self.specializations_enabled=specializations
        self.artifacts_enabled=artifacts
        self.catastrophe_enabled=catastrophe
        self.pace=pace
        self.crew_balance=crew_balance
        self.fleet_balance=fleet_balance
        self.board_root = None
        self.visuals = {}
        self.selected = None
        self.marker = None
        self.target = Vec3(0,0,0)
        self.yaw = -30
        self.pitch = 55
        self.zoom = 28
        self._create_hud()
        self.scorecard=Scorecard(self._hide_scorecard,self._replay,parent=self.ui_root)
        self.tactical_panel=TacticalPanel(self._hide_tactics,self._choose_tactic,parent=self.ui_root)
        self.role_panel=RolePanel(self._hide_roles,parent=self.ui_root)
        self.crew_identity=CrewIdentityOverlay(parent=self.ui_root)
        self.rebuild(seed)
        self.reset_camera()

    def dispose(self):
        """Remove this expedition and its separately parented screen UI."""
        self.crew_identity.clear()
        destroy(self.ui_root)
        destroy(self)

    def _create_hud(self):
        self.hud_left = Entity(parent=self.ui_root)
        self.hud_right = Entity(parent=self.ui_root)
        self.hud_bottom = Entity(parent=self.ui_root)
        self.left_panel = Entity(parent=self.hud_left, model='quad', origin=(-.5,.5),
                                 scale=(.37,.80), color=color.rgba32(11,30,43,235), z=.03)
        self.right_panel = Entity(parent=self.hud_right, model='quad', origin=(.5,.5),
                                  scale=(.32,.54), color=color.rgba32(11,30,43,235), z=.03)
        self.title_text = Text(parent=self.hud_left, text="RISING WATERS",
                               x=.018,y=-.014,scale=1.35,color=color.rgb32(237,248,244))
        self.version_text = Text(parent=self.hud_left, text=f"v{VERSION}",
                                 x=.018,y=-.062,scale=.8,color=color.rgb32(130,205,207))
        self.seed_text = Text(parent=self.hud_left,x=.018,y=-.108,scale=.92,
                              color=color.rgb32(237,248,244))
        self.count_text = Text(parent=self.hud_left,x=.018,y=-.145,scale=.78,
                               color=color.rgb32(173,198,207))
        self.tide_text=Text(parent=self.hud_left,x=.018,y=-.181,scale=.77,
                            color=color.rgb32(130,205,207),line_height=1.05)
        self.setup_header = Text(parent=self.hud_left,text="EXPEDITION SETUP",x=.018,y=-.25,
                                 scale=.96,color=color.rgb32(130,205,207))
        self.active_text = Text(parent=self.hud_left,x=.018,y=-.291,scale=.92,
                                color=color.rgb32(237,248,244),line_height=1.12)
        self.team_rows=[]
        for i in range(4):
            y=-.363-i*.037
            dot=Entity(parent=self.hud_left,model='quad',position=(.03,y-.009,-.01),scale=.017)
            label=Text(parent=self.hud_left,x=.048,y=y,scale=.85,color=color.white)
            self.team_rows.append((dot,label))
        self.actor_text=Text(parent=self.hud_left,x=.018,y=-.523,scale=.78,
                             color=color.rgb32(237,248,244),line_height=1.12)
        self.ocean_header=Text(parent=self.hud_left,x=.018,y=-.586,text="OCEAN EVENTS",
                               scale=.92,color=color.rgb32(130,205,207))
        self.ocean_text=Text(parent=self.hud_left,x=.018,y=-.624,scale=.78,
                             color=color.rgb32(237,248,244),line_height=1.14)
        self.last_event_text=Text(parent=self.hud_left,x=.018,y=-.755,scale=.72,
                                  color=color.rgb32(173,198,207))
        self.inspector_header = Text(parent=self.hud_right,x=-.30,y=-.018,
                                     text="TILE INSPECTOR",scale=1.02,color=color.rgb32(130,205,207))
        self.inspector = Text(parent=self.hud_right,x=-.30,y=-.064,
                              scale=.82,color=color.rgb32(237,248,244),line_height=1.18)
        self.legend_header = Text(parent=self.hud_right,x=-.30,y=-.343,
                                  text="TERRAIN",scale=.83,color=color.rgb32(130,205,207))
        self.legend = []
        for i,t in enumerate((Terrain.LOWLAND,Terrain.GRASSLAND,Terrain.HIGHLAND,Terrain.PEAK,
                              Terrain.STATION,Terrain.SEA)):
            x = -.296 + (i % 2)*.144
            y = -.385 - (i//2)*.029
            Entity(parent=self.hud_right,model='quad',position=(x+.007,y-.008,-.01),
                   scale=.013,color=color.rgb32(*PALETTE[t]))
            label = ("Lowlands","Grasslands","Highlands","Peaks","Station","Ocean")[i]
            self.legend.append(Text(parent=self.hud_right,text=label,x=x+.021,y=y,
                                    color=color.rgb32(220,239,240),scale=.73))
        for i,(label,rgb) in enumerate((("Floodwater",FLOOD_COLOR),("Erosion rim",EROSION_COLOR))):
            x=-.296+i*.144
            y=-.472
            Entity(parent=self.hud_right,model='quad',position=(x+.007,y-.008,-.01),
                   scale=.013,color=color.rgb32(*rgb))
            Text(parent=self.hud_right,text=label,x=x+.021,y=y,scale=.73,color=color.rgb32(220,239,240))
        self.equipment_panel = Entity(parent=self.hud_right, enabled=False)
        self.equipment_header = Text(parent=self.equipment_panel, x=-.30, y=-.524,
                                     scale=.82, color=color.rgb32(130,205,207))
        self.equipment_buttons = {}
        for i, (key, kind) in enumerate(EQUIPMENT_KEYS.items()):
            btn = Button(parent=self.equipment_panel, position=(-.16,-.58-i*.037,-.01),
                         scale=(.286,.032), text=f"{key}  {kind.value}", text_size=.77,
                         color=color.rgb32(35,65,79), highlight_color=color.rgb32(57,100,113),
                         pressed_color=color.rgb32(38,82,87), radius=.045)
            btn.on_click = lambda k=kind: self._use_equipment(k)
            self.equipment_buttons[kind] = btn
        self.equipment_help = Text(parent=self.equipment_panel, x=-.30, y=-.758,
                                   scale=.68, color=color.rgb32(173,198,207))
        self.controls_panel = Entity(parent=self.hud_bottom,model='quad',origin=(0,-.5),
                                     scale=(1.43,.13),color=color.rgba32(11,30,43,235),z=.03)
        self.controls = Text(parent=self.hud_bottom,origin=(0,0),scale=.82,y=.094,
                             text="Click: inspect   |   Space: deploy   |   F: auto-fill   |   Backspace: undo   |   Enter: lock\n"
                                  "2/3/4: teams   |   N: next seed   |   R: reset setup   |   I: crew guide   |   Esc: menu\n"
                                  "WASD: pan   |   Arrows: orbit / tilt   |   Scroll: zoom   |   Home: camera",
                             color=color.rgb32(237,248,244))
        self.status_text=Text(parent=self.hud_bottom,origin=(0,0),scale=.78,y=.018,
                              color=color.rgb32(255,215,130))
        self.surge_banner=Entity(parent=self.hud_bottom,position=(0,.925,0),enabled=False)
        Entity(parent=self.surge_banner,model='quad',scale=(.80,.081),
               color=color.rgba32(64,23,35,245),z=.02)
        self.surge_head=Text(parent=self.surge_banner,origin=(0,0),y=.021,scale=1.13,
                             color=color.rgb32(255,171,140))
        self.surge_detail=Text(parent=self.surge_banner,origin=(0,0),y=-.015,scale=.83,
                               color=color.rgb32(255,245,230))
        self._place_hud()

    def _place_hud(self):
        a = window.aspect_ratio
        self.hud_left.position = (-a/2+.018,.482,0)
        self.hud_right.position = (a/2-.018,.482,0)
        self.hud_bottom.position = (0,-.482,0)
        self.hud_bottom.scale = min(1, (a-.035)/1.43)

    def _decorate(self, entity, tile):
        t = tile.terrain
        rng = Random(f"{self.board.seed}:{tile.coord.q}:{tile.coord.r}")
        if t is Terrain.HIGHLAND:
            for _ in range(2):
                x,z = rng.uniform(-.42,.42),rng.uniform(-.42,.42)
                Entity(parent=entity,model='cube',color=color.rgb32(79,61,45),
                       position=(x,.095,z),scale=(.08,.19,.08))
                Entity(parent=entity,model=cone((35,83,65),.20,.48),double_sided=True,
                       position=(x,.12,z))
        elif t is Terrain.PEAK:
            for x,z,h in [(-.22,.08,.56),(.25,-.18,.35)]:
                Entity(parent=entity,model=cone((190,193,184),.35,h),double_sided=True,
                       position=(x,0,z))
        elif t is Terrain.GRASSLAND and rng.random()<.32:
            x,z=rng.uniform(-.37,.37),rng.uniform(-.37,.37)
            Entity(parent=entity,model=cone((66,132,76),.17,.34),double_sided=True,position=(x,0,z))
        elif t is Terrain.STATION:
            Entity(parent=entity,model='cube',color=color.rgb32(245,237,212),
                   position=(0,.13,0),scale=(.73,.26,.47))
            Entity(parent=entity,model='cube',color=color.rgb32(37,65,78),
                   position=(0,.29,0),scale=(.81,.12,.55))
            Entity(parent=entity,model='cube',color=color.rgb32(240,200,92),
                   position=(.23,.49,.12),scale=(.08,.34,.08))
            Entity(parent=entity,model='sphere',color=color.rgb32(255,223,112),
                   position=(.23,.69,.12),scale=.13)

    def _hide_scorecard(self):
        self.scorecard.enabled=False
        self.hud_left.enabled=self.hud_right.enabled=self.hud_bottom.enabled=True

    def _hide_tactics(self):
        self.tactical_panel.enabled=False
        self.hud_left.enabled=self.hud_right.enabled=self.hud_bottom.enabled=True

    def _hide_roles(self):
        self.role_panel.enabled=False
        self.hud_left.enabled=self.hud_right.enabled=self.hud_bottom.enabled=True

    def _show_roles(self):
        self.crew_identity.enabled=False
        self.hud_left.enabled=self.hud_right.enabled=self.hud_bottom.enabled=False
        self.role_panel.show(self.match.specializations_enabled if self.match else
                             self.specializations_enabled and self.structured_turns,
                             self.match.crew_balance if self.match else (self.crew_balance if self.structured_turns else BASELINE))

    def _show_tactics(self):
        self.tactic_mode=None
        self.specialty_mode=False
        self.artifact_mode=False
        self.salvage_mode=self.abandon_mode=False
        self._refresh_match()
        self.crew_identity.enabled=False
        self.hud_left.enabled=self.hud_right.enabled=self.hud_bottom.enabled=False
        self.tactical_panel.show(self.match)

    def _choose_tactic(self,kind):
        match=self.match
        try:
            if kind in DEFENSIVE_TACTICS:
                message=match.toggle_defense(kind)
            else:
                error=match.tactic_error(kind,choosing=True)
                if error:
                    raise ManeuverError(error)
                if kind is TacticKind.RALLY:
                    message=match.play_tactic(kind)
                else:
                    self._hide_tactics()
                    self.tactic_mode=kind
                    self._refresh_match("Choose a blue-highlighted target. C or T cancels.")
                    return
        except ManeuverError as exc:
            message=str(exc)
        self._refresh_match(message)
        self.tactical_panel.show(match,message)

    def _show_scorecard(self):
        if self.match is None:
            return
        self.pending_reset=None
        self.tactical_panel.enabled=False
        self.crew_identity.enabled=False
        self.hud_left.enabled=self.hud_right.enabled=self.hud_bottom.enabled=False
        self.scorecard.show(self.match)

    def _replay(self):
        if self.match is not None and self.match.finished:
            self.rebuild(self.board.seed)

    def rebuild(self, seed):
        self._hide_scorecard()
        self._hide_tactics()
        self._hide_roles()
        self.crew_identity.clear()
        self.tactic_mode=None
        self.specialty_mode=False
        self.artifact_mode=False
        self.results_shown=False
        if self.board_root is not None:
            destroy(self.board_root)
        self.version_text.text=f"v{VERSION} | {(self.pace if self.structured_turns else ALPHA8).label}"
        self.board = generate_board(seed)
        self.deployment = Deployment(self.board, self.players, fleet_balance=self.fleet_balance if self.structured_turns else FLEET_BASELINE)
        self.artifact_visuals={}
        self._artifact_visual_state={}
        self.match = None
        self.equipment_panel.enabled=False
        self.right_panel.scale_y=.54
        self.actor_id = None
        self.salvage_mode=False
        self.abandon_mode=False
        self.helm_markers={}
        self.discovery_markers=[]
        self.creature_visuals={}
        self.hull_markers={}
        self.marine_markers=[]
        self.marine_range_view=False
        self.action_markers = []
        self.flood_visuals=set()
        self.risk_markers=[]
        self.ocean_markers=[]
        self.forecast_view=False
        self.last_event_message=""
        self.float_rings={}
        self.pending_reset = None
        self.crew_visuals = {}
        self.vessel_visuals = {}
        self.decorations = {}
        self.board_root = Entity(parent=self, name=f"island_{seed}")
        self.visuals = {}
        self.selected = None
        self.marker = None
        Entity(parent=self.board_root,model='cube',position=(0,-.18,0),
               scale=(100,.13,100),color=color.rgb32(17,75,103))
        for coord,tile in self.board.tiles.items():
            t = tile.terrain
            x,z = coord.world_xz()
            base = PALETTE[t]
            tile_rng = Random(f"{seed}/tile/{coord.q}/{coord.r}")
            shade = tile_rng.uniform(.94,1.06)
            rgb = tuple(round(c*shade) for c in base)
            y = HEIGHT[t]
            # Water is nearly flat with a narrow dark seam outlining each hex.
            depth = -max(.09,y+.11)
            ent = Entity(parent=self.board_root,model=prism(rgb,radius=.97 if t is Terrain.SEA else .98,
                          bottom=depth,bevel=.015 if t is Terrain.SEA else .055),
                         position=(x,y,z),double_sided=True,collider='mesh')
            ent.tile_coord = coord
            self.visuals[coord] = ent
            decoration=Entity(parent=ent)
            self.decorations[coord]=decoration
            self._decorate(decoration,tile)
        self.marker = Entity(parent=self.board_root,model=selection_ring(),
                             color=color.rgb32(255,234,139),double_sided=True,enabled=False)
        for vessel in self.deployment.vessels:
            self.vessel_visuals[vessel.id]=vessel_piece(self.visuals[vessel.coord], vessel)
        self._sync_artifacts()
        self.seed_text.text=f"Island seed: {seed}"
        self.count_text.text=f"{len(self.board.land)} land | {len(self.deployment.vessels)} boats | {len(self.board.stations)} stations"
        self.inspector.text="No tile selected.\nClick a hex to inspect it."
        self._set_inspector_identity(None)
        self.surge_banner.enabled=False
        self.tide_text.color=color.rgb32(130,205,207)
        self.tide_text.text=("Rising tide | Great Surge enabled" if self.rising_tide and self.structured_turns and self.catastrophe_enabled
                             else "Rising tide enabled" if self.rising_tide else "Calm-water practice mode")
        self.ocean_header.text="OCEAN EVENTS"
        self.ocean_text.text="Forecast available when match starts." if self.ocean_events else "Ocean events disabled."
        self.last_event_text.text=""
        self.setup_header.text="EXPEDITION SETUP"
        self.controls.text=("Click: inspect   |   Space: deploy   |   F: auto-fill   |   Backspace: undo   |   Enter: start\n"
                            "2/3/4: teams   |   N: next seed   |   R: reset setup   |   I: crew guide   |   Esc: menu\n"
                            "WASD: pan   |   Arrows: orbit / tilt   |   Scroll: zoom   |   Home: camera")
        self.actor_text.text="Choose an open land hex."
        self._refresh_setup("Select a land hex, then press Space.")

    def _refresh_setup(self, message=""):
        dep=self.deployment
        active=dep.active_crew
        if dep.locked:
            self.active_text.text="Setup locked.\nReady for a future match."
            self.active_text.color=color.rgb32(130,205,207)
        elif dep.complete:
            self.active_text.text="All crew deployed.\nPress Enter to start."
            self.active_text.color=color.rgb32(237,248,244)
        else:
            self.active_text.text=f"{active.team.name}: {active.display_role}\n{len(dep.placements)}/{len(dep.crew)} crew deployed"
            self.active_text.color=color.rgb32(*active.team.rgb)
        for i,(dot,label) in enumerate(self.team_rows):
            dot.enabled=label.enabled=i<len(dep.teams)
            if i<len(dep.teams):
                team=dep.teams[i]
                dot.color=color.rgb32(*team.rgb)
                label.text=f"{team.name}   {dep.team_count(team)}/{CREW_PER_TEAM}"
                label.scale=.85
                label.color=color.rgb32(237,248,244)
        self.status_text.text=message
        if self.selected is not None:
            self.select(self.selected)
        self._refresh_crew_identity()

    def _show_placement(self, placement):
        coord=placement.coord
        self.decorations[coord].enabled=False
        self.crew_visuals[placement.crew.id]=crew_piece(self.visuals[coord],placement.crew)

    def _setup_action(self, key):
        dep=self.deployment
        try:
            if key=='space':
                if self.selected is None:
                    raise DeploymentError("Select a land hex first.")
                p=dep.deploy(self.selected)
                self._show_placement(p)
                message=f"{p.crew.team.name} {p.crew.display_role} deployed."
            elif key=='backspace':
                p=dep.undo()
                destroy(self.crew_visuals.pop(p.crew.id))
                self.decorations[p.coord].enabled=True
                message=f"Undid {p.crew.team.name} {p.crew.display_role}."
            elif key=='f':
                new=dep.auto_fill()
                for placement in new:
                    self._show_placement(placement)
                message=f"Auto-filled {len(new)} crew." if new else "All crew are already deployed."
            elif key=='enter':
                dep.lock()
                self._start_match()
                return
            else:
                return
        except DeploymentError as exc:
            message=str(exc)
        self._refresh_setup(message)

    def _crew_at_identity(self, coord):
        if coord is None:
            return None
        if self.match is None:
            item=self.deployment.placed_at(coord)
        else:
            item=self.match.crew_at(coord)
        return item.crew if item is not None else None

    def _inspected_identity(self, coord):
        # The selected passenger, not an arbitrary passenger on a shared boat.
        if self.match is not None and self.actor_id in self.match.crew:
            state=self.match.crew[self.actor_id]
            if not state.resolved and self.match.location(self.actor_id)==coord:
                return state.crew
        return self._crew_at_identity(coord)

    def _set_inspector_identity(self,crew):
        title="TILE INSPECTOR" if crew is None else f"{crew.team.name.upper()} {crew.display_role.upper()}"
        # Avoid rebuilding the Text mesh every frame when the role has not changed.
        if self.inspector_header.text!=title:
            self.inspector_header.text=title
            self.inspector_header.color=color.rgb32(*( (130,205,207) if crew is None else crew.team.rgb))

    def _refresh_crew_identity(self):
        modal=self.role_panel.enabled or self.tactical_panel.enabled or self.scorecard.enabled
        self.crew_identity.enabled=not modal
        if modal:
            return
        if self.match is None:
            crew_by_id={crew.id:crew for crew in self.deployment.crew}
            passengers=set()
            active=None
        else:
            crew_by_id={cid:state.crew for cid,state in self.match.crew.items()}
            passengers={cid for cid,state in self.match.crew.items() if state.vessel_id is not None}
            active=self.actor_id if self.actor_id in self.match.crew and not self.match.crew[self.actor_id].resolved else None
        inspected=self._inspected_identity(self.selected)
        chosen=active or (inspected.id if inspected is not None else None)
        hovered_entity=mouse.hovered_entity
        coord=getattr(hovered_entity,'tile_coord',None)
        hovered=self._crew_at_identity(coord) if coord in self.visuals and self.visuals[coord] is hovered_entity else None
        cargo={cid:len(self.match.artifact_cargo(cid)) for cid in crew_by_id} if self.match is not None else {}
        self.crew_identity.refresh(self.crew_visuals,crew_by_id,passengers,chosen,hovered.id if hovered else None,cargo_counts=cargo)
        self._set_inspector_identity(inspected)

    def select(self, coord):
        tile = self.board.tiles[coord]
        self.selected=coord
        self.marker.position=self.visuals[coord].position+Vec3(0,.025,0)
        self.marker.enabled=True
        flooded=self.match is not None and coord in self.match.tide.flooded
        lines=[tile.station_name or ("Submerged land" if flooded else tile.terrain.label),
               f"Hex: ({coord.q}, {coord.r})"]
        if flooded:
            lines.extend([f"Was: {tile.terrain.label}", "Floodwater"])
            if coord in self.match.discovery_history:
                outcome=self.match.discovery_history[coord]
                card=outcome.discovery
                lines.append(card.tactic.value+" note" if card.tactic else card.gear.value+" cache" if card.gear else card.kind.value)
                if coord in self.match.pickups:
                    lines.append("Pickup: G, 1 AP")
                elif coord in self.match.wreckage:
                    lines.append(f"Entry blocked through R{self.match.wreckage[coord]}")
                elif card.kind is not DiscoveryKind.NOTHING:
                    lines.append("Discovery resolved")
        else:
            lines.append(f"Elevation: {tile.elevation}")
            if tile.is_land:
                if self.match is None:
                    lines.append(f"Stability: {tile.stability}/5")
                else:
                    tide=self.match.tide
                    pressure=tide.next_pressure(coord)
                    lines.append(f"Integrity: {tide.integrity[coord]}/{tile.stability}")
                    lines.append("Coast exposed" if tide.exposed(coord) else "Inland sheltered")
                    if pressure:
                        lines.append(f"Next tide: -{pressure} (FLOODS)" if pressure>=tide.integrity[coord]
                                     else f"Next tide: -{pressure} integrity")
                    else:
                        lines.append("Next tide: stable")
                    surveyed=self.match.surveyed_discovery(coord)
                    if surveyed is not None:
                        detail=surveyed.tactic.value if surveyed.tactic else surveyed.gear.value if surveyed.gear else surveyed.kind.value
                        lines.extend(["Survey (your team only):",detail])
                    if self.match.phase is TurnPhase.COASTAL_COLLAPSE:
                        if coord in self.match.collapse_targets:
                            before=tide.integrity[coord]
                            lines.append("Stress: 1 to 0 (FLOODS)" if before==1
                                         else f"Stress: {before} to {before-1}")
                        else:
                            lines.append("Not a coastal target")
            elif tile.terrain is Terrain.STATION:
                lines.append("Offshore rescue point")
            else:
                lines.append("Navigable water")
        if self.match is None:
            occupant=self.deployment.placed_at(coord)
            boat=self.deployment.vessel_at(coord)
            if occupant:
                lines.append(f"{occupant.crew.team.name} {occupant.crew.display_role} | {(self.crew_balance if self.structured_turns else BASELINE).rescue_values[occupant.crew.role]} pts")
            elif boat:
                lines.append(f"Rescue vessel {boat.id} (neutral)")
        else:
            occupant=self.match.crew_at(coord)
            boat=self.match.vessel_at(coord)
            if occupant:
                lines.append(f"{occupant.crew.team.name} {occupant.crew.display_role} | {self.match.crew_balance.rescue_values[occupant.crew.role]} pts")
                if occupant.water is not None:
                    lines.append(f"STRANDED | {occupant.flotation} tides left")
                if self.match.specializations_enabled:
                    lines.extend(ROLE_HINTS[occupant.crew.role])
            elif boat:
                match=self.match
                passengers=match.passengers(boat.id)
                if match.shared_vessels:
                    lines=[f"Vessel {boat.id} | {len(passengers)}/{VESSEL_CAPACITY} seats",
                           f"Hex: ({coord.q}, {coord.r})"+(" | Floodwater" if flooded else "")]
                    helm=match.helm_teams(boat.id)
                    if not helm:
                        lines.append("Helm: neutral")
                    elif len(helm)==1:
                        lines.append(f"Helm: {helm[0].name}")
                    elif len(helm)==2:
                        lines.append(f"Tied helm: {helm[0].name} / {helm[1].name}")
                    else:
                        lines.extend([f"Joint helm: {len(helm)} teams"," / ".join(t.name for t in helm)])
                    own=match.passenger_counts(boat.id).get(match.active_team,0)
                    if match.finished:
                        lines.append("Match complete")
                    elif match.can_command(boat.id):
                        lines.append("Your access: steer" if passengers else "Your access: dispatch")
                    elif match.can_service(boat.id):
                        lines.append("Your access: service only")
                    else:
                        lines.append("Your access: inspect only")
                    if match.marine.enabled or boat.hull_strain:
                        lines.append(f"Hull strain: {boat.hull_strain}/2"+(" | Disabled" if boat.hull_strain==2 else ""))
                        if boat.hull_strain and own:
                            lines.append(f"H: repair ({match.repair_cost(boat.id)} AP)")
                    if passengers:
                        lines.extend(f"  {p.crew.team.name} {p.crew.display_role}: {self.match.crew_balance.rescue_values[p.crew.role]} pts" for p in passengers)
                    else:
                        lines.append("Empty: dispatch 2+ AP")
                        if match.fleet_balance.emergency_dispatch:
                            lines.append("Rescue approach: 1 AP base")
                            lines.append("Own swimmer 2 hexes away")
                    if coord in match.pickups:
                        lines.append("Supplies: G (1 AP)")
                else:
                    lines.append(f"Vessel {boat.id}: {len(passengers)}/{VESSEL_CAPACITY} seats")
                    if self.match.marine.enabled:
                        lines.append(f"Hull strain: {boat.hull_strain}/2")
                        if boat.hull_strain:
                            lines.append(('Disabled | ' if boat.hull_strain==2 else '')+f"H: repair | {self.match.repair_cost(boat.id)} AP")
                    lines.extend(f"  {p.crew.team.name} {p.crew.display_role}: {self.match.crew_balance.rescue_values[p.crew.role]} pts" for p in passengers)
                    if not passengers:
                        lines.append("Empty: dispatch costs 2 AP")
            elif tile.terrain is Terrain.STATION:
                count=sum(c.evacuated_at==coord for c in self.match.crew.values())
                lines.append(f"Rescued here: {count}")
                if self.match.artifacts_enabled:
                    lines.append("P: deposit from adjacent crew")
                    lines.append("Move here: permanent evacuation")
        if self.match is not None:
            creature=self.match.creature_at(coord)
            if creature:
                lines.extend([creature.kind.value,
                              f"Speed: {creature.speed} hex | "+("NEXT" if self.match.next_creature==creature else "Upcoming" if self.match.marine_upcoming==creature else "Waiting"),
                              CREATURE_HINTS[creature.kind],
                              "Blocks water entry"])
        if self.match is not None and self.match.ocean.enabled and self.match.tide.is_water(coord):
            event=self.match.ocean.forecast if self.forecast_view else self.match.ocean.current
            if coord in event.zone:
                lines.append(("Forecast: " if self.forecast_view else "Hazard: ")+event.kind.value)
        if self.match is not None and self.actor_id is not None and self.match.location(self.actor_id)==coord:
            gear=self.match.equipment_status(self.actor_id)
            if gear:
                labels={EquipmentKind.JACKET:"Jacket",EquipmentKind.FINS:"Fins",
                        EquipmentKind.ANCHOR:"Anchor",EquipmentKind.STORM_KIT:"Storm kit"}
                lines.append("Active: "+", ".join(labels[k] for k in gear))
        if self.match is not None and self.match.specializations_enabled and self.actor_id in self.match.crew:
            state=self.match.crew[self.actor_id]
            if state.vessel_id is not None and self.match.location(self.actor_id)==coord:
                lines=lines[:9]+[f"Selected {state.crew.display_role}"]+list(ROLE_HINTS[state.crew.role])
        sites={} if self.match is None else self.match.artifact_sites
        site=sites.get(coord)
        extra=[]
        if site:
            extra.append(f"{site.artifact.kind.label} | {self.match.artifact_point_value(site.artifact.kind)} pts")
            extra.append(f"J: floats through R{site.expires}" if site.floating else
                         "J: excavate during Maneuver")
        elif self.match is not None and coord in self.match.expired_artifacts:
            extra.append("Artifact sank")
        identity=self._inspected_identity(coord)
        if self.match is not None and identity and self.match.artifacts_enabled:
            cargo=self.match.artifact_cargo(identity.id)
            cap=self.match.artifact_capacity(identity.id)
            extra.append(f"Cargo: {len(cargo)}/{cap} | {self.match.artifact_value(identity.id)} unsecured pts")
            extra+= [f"  {item.kind.label}" for item in cargo]
        lines[2:2]=extra
        # Dense artifact/passenger details must stay above the fixed terrain legend.
        self.inspector.scale=.74 if len(lines)>=11 else .82
        self.inspector.text="\n".join(lines[:12])
        self._set_inspector_identity(self._inspected_identity(coord))

    def _start_match(self):
        self.match=Match(self.deployment,rising_tide=self.rising_tide,ocean_events=self.ocean_events,
                         structured_turns=self.structured_turns, discoveries=self.discoveries, creatures=self.creatures_enabled,
                         shared_vessels=self.shared_vessels,tactics=self.tactics_enabled,specializations=self.specializations_enabled,artifacts=self.artifacts_enabled,catastrophe=self.catastrophe_enabled,pace=self.pace,crew_balance=self.crew_balance)
        self.actor_id=None
        self.equipment_panel.enabled=True
        self.right_panel.scale_y=.80
        self.setup_header.text="MANEUVER / TIDE"
        self.controls.text=("Click: select / move   |   Tab: cycle boat / crew   |   C: clear   |   V: forecast   |   O: scores   |   Enter: end turn\n"
                            "5-9: equipment   |   Green / amber / violet: 1 / 2 / 3 AP   |   R/N/2/3/4 twice: reset\n"
                            "WASD: pan   |   Arrows: orbit / tilt   |   Scroll: zoom   |   Home: camera   |   Esc: menu")
        self._sync_tide()
        self._sync_ocean()
        self._sync_pieces()
        message=("Review the island and forecast. Enter to begin Maneuver."
                 if self.structured_turns else "Select your team's crew or a vessel.")
        if self.match.artifacts_enabled:
            message=f"Starting sites revealed: {len(self.match.artifact_sites)}. Enter to move."
        self._refresh_match(message)

    def _sync_tide(self):
        tide=self.match.tide
        for coord in sorted(tide.flooded-self.flood_visuals):
            ent=self.visuals[coord]
            ent.collider=None
            ent.model=prism(FLOOD_COLOR,radius=.97,bottom=-.09,bevel=.015)
            ent.y=0
            ent.collider='mesh'
            self.decorations[coord].enabled=False
        self.flood_visuals=set(tide.flooded)
        for marker in self.risk_markers:
            marker.enabled=False
            destroy(marker)
        self.risk_markers=[]
        for tile in self.board.land:
            if tide.next_pressure(tile.coord)>0:
                marker=Entity(parent=self.visuals[tile.coord],model=selection_ring(.98,.065),
                              position=(0,.018,0),color=color.rgb32(*EROSION_COLOR),
                              double_sided=True)
                self.risk_markers.append(marker)

    def _sync_ocean(self):
        for marker in self.ocean_markers:
            marker.enabled=False
            destroy(marker)
        self.ocean_markers=[]
        if not self.match.ocean.enabled or self.match.finished:
            return
        event=self.match.ocean.forecast if self.forecast_view else self.match.ocean.current
        if event.kind is EventKind.CALM:
            return
        for coord in sorted(event.zone):
            if self.match.tide.is_water(coord):
                self.ocean_markers.append(event_mark(self.visuals[coord],event,coord,self.forecast_view))

    def _refresh_ocean_hud(self):
        match=self.match
        ocean=match.ocean
        creature=match.next_creature
        self.ocean_header.text="FORECAST OVERLAY" if self.forecast_view else "OCEAN ACTIVITY"
        def describe(event):
            location=f" ({event.center.q},{event.center.r})" if event.center is not None else ""
            return event.kind.value+location
        if ocean.enabled:
            current,forecast=ocean.current,ocean.forecast
            lines=[f"Now: {describe(current)}",current.detail,f"Next: {describe(forecast)}"]
        else:
            lines=["Weather events disabled."]
        if creature:
            lines.append(f"Marine: {creature.kind.value}")
            lines.append("M: hide range | V: weather" if self.marine_range_view else "M: show range | V: weather")
        elif match.marine_upcoming:
            lines.append("Marine: quiet this turn")
            lines.append(f"Upcoming: {match.marine_upcoming.kind.value}")
        elif ocean.enabled:
            lines.append("V: back to live conditions" if self.forecast_view else "V: preview next event")
        self.ocean_text.text="\n".join(lines)
        last=match.last_marine
        self.last_event_text.text=(last.detail if last else self.last_event_message)

    def _sync_pieces(self):
        match=self.match
        for vid,root in self.vessel_visuals.items():
            if vid not in match.vessels:
                root.enabled=False
        for vessel in match.vessels.values():
            if vessel.id not in self.vessel_visuals:
                self.vessel_visuals[vessel.id]=vessel_piece(self.visuals[vessel.coord],vessel)
            root=self.vessel_visuals[vessel.id]
            root.parent=self.visuals[vessel.coord]
            root.position=(0,0,0)
            x,z=vessel.coord.world_xz()
            tx,tz=vessel.facing.world_xz()
            root.rotation_y=degrees(atan2(tx-x,tz-z))
            marker=self.hull_markers.get(vessel.id)
            if marker is None:
                marker=Entity(parent=root,model=selection_ring(.66,.09),position=(0,.045,0),
                              double_sided=True,enabled=False)
                self.hull_markers[vessel.id]=marker
            marker.enabled=vessel.hull_strain>0
            marker.color=color.rgb32(*( (255,164,54) if vessel.hull_strain==1 else (255,73,96)))
            if match.shared_vessels:
                flags=self.helm_markers.get(vessel.id)
                if flags is None:
                    flags=[cube(root,(210,218,224),(0,.59,-.37),(.14,.12,.12)) for _ in range(4)]
                    self.helm_markers[vessel.id]=flags
                helm=match.helm_teams(vessel.id)
                colors=[t.rgb for t in helm] or [(210,218,224)]
                for i,flag in enumerate(flags):
                    flag.enabled=i<len(colors)
                    if flag.enabled:
                        flag.position=((i-(len(colors)-1)/2)*.15,.60,-.38)
                        flag.color=color.rgb32(*colors[i])
        for tile in self.board.land:
            self.decorations[tile.coord].enabled=(match.tide.is_land(tile.coord)
                                                    and match.crew_at(tile.coord) is None)
        for state in match.crew.values():
            root=self.crew_visuals[state.crew.id]
            float_ring=self.float_rings.get(state.crew.id)
            if float_ring is not None:
                float_ring.enabled=False
            if state.resolved:
                root.enabled=False
            elif state.land is not None:
                root.enabled=True
                root.parent=self.visuals[state.land]
                root.position=(0,0,0)
                root.rotation=(0,0,0)
                root.scale=(1,1,1)
            elif state.water is not None:
                root.enabled=True
                root.parent=self.visuals[state.water]
                root.position=(0,.01,0)
                root.rotation=(0,0,0)
                root.scale=(.82,.82,.82)
                if float_ring is None:
                    float_ring=Entity(parent=root,model=selection_ring(.54,.13),
                                      position=(0,.19,0),double_sided=True)
                    self.float_rings[state.crew.id]=float_ring
                float_ring.color=color.rgb32(*( (108,239,221) if state.flotation>2
                                                 else (255,184,76) if state.flotation==2
                                                 else (255,78,89)))
                float_ring.enabled=True
        for vessel in match.vessels.values():
            for i,state in enumerate(match.passengers(vessel.id)):
                root=self.crew_visuals[state.crew.id]
                root.enabled=True
                root.parent=self.vessel_visuals[vessel.id]
                root.position=((-1 if i%2==0 else 1)*.135,.31,(-.09 if i<2 else .18))
                root.rotation=(0,0,0)
                root.scale=(.30,.30,.30)

        self._sync_discoveries()
        self._sync_artifacts()
        self._sync_creatures()

    def _sync_creatures(self):
        for cid,root in self.creature_visuals.items():
            if cid not in self.match.creatures:
                root.enabled=False
        for creature in self.match.creatures.values():
            if creature.id not in self.creature_visuals:
                self.creature_visuals[creature.id]=creature_piece(self.visuals[creature.coord],creature)
            root=self.creature_visuals[creature.id]
            root.parent=self.visuals[creature.coord]
            root.position=(0,0,0)
            x,z=creature.coord.world_xz()
            tx,tz=creature.facing.world_xz()
            root.rotation_y=degrees(atan2(tx-x,tz-z))

    def _refresh_marine_markers(self):
        for marker in self.marine_markers:
            marker.enabled=False
            destroy(marker)
        self.marine_markers=[]
        creature=self.match.next_creature
        if not creature:
            return
        coords=self.match.marine_range() if self.marine_range_view else (creature.coord,)
        for h in coords:
            active=h==creature.coord
            marker=Entity(parent=self.board_root,
                          model=selection_ring(.79 if active else .57,.085 if active else .045),
                          position=self.visuals[h].position+Vec3(0,.062,0),
                          color=color.rgb32(*( (255,242,232) if active else (241,125,187))),
                          double_sided=True)
            self.marine_markers.append(marker)

    def _sync_artifacts(self):
        sites={} if self.match is None else self.match.artifact_sites
        for coord in tuple(self.artifact_visuals):
            if coord not in sites or sites[coord]!=self._artifact_visual_state[coord]:
                root=self.artifact_visuals.pop(coord)
                root.enabled=False
                destroy(root)
                self._artifact_visual_state.pop(coord)
        for coord,site in sites.items():
            if coord not in self.artifact_visuals:
                self.artifact_visuals[coord]=artifact_marker(self.visuals[coord],site)
                self._artifact_visual_state[coord]=site

    def _sync_discoveries(self):
        for marker in self.discovery_markers:
            destroy(marker)
        self.discovery_markers=[]
        for coord, card in self.match.pickups.items():
            root=Entity(parent=self.visuals[coord],position=(.49,.13,-.32))
            self.discovery_markers.append(root)
            rgb=(255,207,85) if card.kind is DiscoveryKind.CACHE else (
                (90,238,201) if card.kind is DiscoveryKind.PROVISIONS else (127,204,255) if card.kind is DiscoveryKind.TACTIC else (205,174,255))
            cube(root,(43,67,78),(0,0,0),(.36,.25,.32))
            cube(root,rgb,(0,.135,0),(.38,.055,.34))
            cube(root,rgb,(0,.022,-.17),(.095,.14,.025))
            Entity(parent=root,model=selection_ring(.27,.055),position=(0,-.075,0),
                   color=color.rgb32(*rgb),double_sided=True)
        for coord in self.match.wreckage:
            root=Entity(parent=self.visuals[coord])
            self.discovery_markers.append(root)
            for angle in (40,-50):
                cube(root,(156,103,65),(0,.13,0),(.90,.10,.17),(0,angle,0))
            Entity(parent=root,model=selection_ring(.68,.08),position=(0,.05,0),
                   color=color.rgb32(240,151,69),double_sided=True)

    def _refresh_equipment(self):
        match=self.match
        self.equipment_header.text=(f"{match.active_team.name.upper()} EQUIPMENT | 1 AP"
                                    if not match.finished else "EQUIPMENT | MATCH OVER")
        stock=match.inventory()
        active=match.equipment_status(self.actor_id) if self.actor_id is not None else ()
        for key,kind in EQUIPMENT_KEYS.items():
            btn=self.equipment_buttons[kind]
            count=stock.get(kind,0)
            usable=match.equipment_error(kind,self.actor_id) is None
            suffix=f"  x{count}" + (" ON" if kind in active else "")
            btn.text=f"{key}  {kind.value}{suffix}"
            btn.color=color.rgb32(*( (36,112,103) if kind in active
                                      else (33,94,103) if usable else (35,51,62)))
            btn.text_entity.color=color.rgb32(*( (235,249,242) if usable or kind in active
                                                  else (156,182,193)))
        self.equipment_help.text=("Select target; click item or press 5-9"
                                  if not match.finished else "Press R twice to restart.")

    def _use_equipment(self,kind):
        self.artifact_mode=False
        self.specialty_mode=False
        self.salvage_mode=False
        self.abandon_mode=False
        if self.match is None:
            return
        self.pending_reset=None
        try:
            message=self.match.use_equipment(kind,self.actor_id)
        except ManeuverError as exc:
            message=str(exc)
        else:
            self._sync_pieces()
        self._refresh_match(message)

    def _clear_highlights(self):
        for marker in self.action_markers:
            marker.enabled=False
            destroy(marker)
        self.action_markers=[]

    def _phase_hud(self):
        match=self.match
        if not match.structured_turns:
            return
        phase=match.phase
        if phase is TurnPhase.COMPLETE:
            self.setup_header.text="EXPEDITION COMPLETE"
            line1="O: final results   |   R/N/2/3/4 twice: restart   |   Click: inspect"
            line2="Review the final board or begin another expedition."
        else:
            self.setup_header.text=f"{PHASE_ORDER.index(phase)+1}/4  {phase.value.upper()}"
            if phase is TurnPhase.PREPARATION:
                line1="Enter: begin Maneuver   |   V: forecast   |   O: scores   |   Click: inspect"
                line2="Review crew, terrain and equipment   |   R/N/2/3/4 twice: reset"
            elif phase is TurnPhase.MANEUVER:
                line1="Click: select / move   |   Tab: boat / crew   |   Enter: Coastal Collapse   |   O: scores"
                line2=("5-9: gear   |   G: recover / cancel   |   C: clear   |   V: forecast   |   Rings: 1 / 2 / 3 AP"
                       if match.discoveries_enabled else "5-9: equipment   |   V: forecast   |   Green / amber / violet: 1 / 2 / 3 AP")
            elif phase is TurnPhase.COASTAL_COLLAPSE:
                line1="Click: select coastal hex   |   Enter: confirm stress   |   V: forecast   |   O: scores"
                line2="Cyan: weaken by 1 integrity   |   Orange: immediately submerges   |   Pink: tide risk"
                if not match.collapse_targets:
                    line1="No eligible coast   |   Enter: Ocean Activity   |   V: forecast   |   O: scores"
                    line2="Coastal stress skipped; normal round-end rules still apply."
            else:
                line1="Enter: resolve / advance team   |   V: forecast   |   O: scores   |   Click: inspect"
                line2="Tide and ocean drift resolve at the end of the round   |   R/N/2/3/4 twice: reset"
        if match.marine.enabled and not match.finished:
            if phase is TurnPhase.MANEUVER:
                line2="5-9: gear | G: recover | H: repair | M: marine range | V: weather | C: clear"
            elif phase is TurnPhase.OCEAN_ACTIVITY:
                line2=("Next creature activates once; tide and weather resolve at round end. M: range"
                       if match.marine_due else "Quiet marine turn; tide and weather still resolve at round end.")
            elif phase is TurnPhase.PREPARATION:
                line2="Review forecast and next creature | M: marine range | R/N/2/3/4 twice: reset"
        if match.shared_vessels and phase is TurnPhase.MANEUVER:
            line2="5-9: gear | G: recover | H: repair | B: abandon | M: range | V: weather | C: clear"
            if not match.marine.enabled:
                line2="5-9: gear | G: recover | H: repair | B: abandon | V: weather | C: clear"
        if match.tactics_enabled and not match.finished:
            if phase is TurnPhase.PREPARATION:
                line1="Enter: begin Maneuver   |   T: field notes   |   O: scores   |   Click: inspect"
                if self.tactic_mode:
                    line1="Click blue target   |   C / T: cancel targeting   |   Enter: Maneuver"
            elif phase is TurnPhase.MANEUVER:
                line1="Click: select / move   |   Tab: cycle   |   T: notes   |   Enter: Collapse   |   O: scores"
        if match.specializations_enabled and not match.finished:
            if phase is TurnPhase.MANEUVER:
                line1="Click: select/move | Tab: cycle | I: crew guide | T: notes | Enter: Collapse | O: scores"
                line2="K: specialty | G: recover | H: repair | B: enter water | 5-9: gear | M: range | V: forecast | C: clear"
            elif phase is TurnPhase.PREPARATION:
                line2="I: crew guide | V: forecast | M: marine range | R/N/2/3/4 twice: reset"
        if match.artifacts_enabled and phase is TurnPhase.MANEUVER:
            line2=line2.replace("G: recover","G: supplies").replace("V: weather","V: forecast")+" | J: treasure | P: deposit"
        self.controls.text=(line1+"\n"+line2+"\n"
                            "WASD: pan   |   Arrows: orbit / tilt   |   Scroll: zoom   |   Home: camera   |   Esc: menu")

    def _clear_selection(self):
        self.artifact_mode=False
        self.specialty_mode=False
        self.tactic_mode=None
        self.salvage_mode=False
        self.abandon_mode=False
        self.actor_id=None
        self.selected=None
        self.marker.enabled=False
        self.inspector.text="No tile selected.\nClick a hex to inspect it."
        self._set_inspector_identity(None)

    def _advance_structured_phase(self):
        match=self.match
        phase=match.phase
        if phase is TurnPhase.COMPLETE:
            self._show_scorecard()
            return
        if phase is TurnPhase.COASTAL_COLLAPSE and match.collapse_targets:
            if self.selected not in match.collapse_targets:
                self._refresh_match("Choose a cyan or orange coastal target, then press Enter.")
                return
            previously_seen=set(match.artifact_sites)
            try:
                outcome=match.collapse(self.selected)
            except ManeuverError as exc:
                self._refresh_match(str(exc))
                return
            self._sync_tide()
            self._sync_ocean()
            self._sync_pieces()
            stress=outcome.stress
            if stress.submerged:
                message=f"Coast submerged! {len(outcome.stranded)} stranded. Enter to advance."
                if match.last_discoveries:
                    detail=match.last_discoveries[0].detail
                    self.last_event_message=detail
                    message=f"Coast submerged. {detail}. Enter to advance."
            else:
                message=f"Coast weakened: {stress.before} to {stress.after} integrity. Press Enter to advance."
            if set(match.artifact_sites)-previously_seen:
                message=message.replace(" Enter to advance.", "")+" Treasure surfaced! Enter to advance."
            self.actor_id=None
            self._refresh_match(message)
            return
        try:
            next_phase=match.advance_phase()
        except ManeuverError as exc:
            self._refresh_match(str(exc))
            return
        self._clear_selection()
        if next_phase is TurnPhase.MANEUVER:
            message=f"Maneuver: select crew or a vessel. Spend up to {match.turn_budget} AP."
        elif next_phase is TurnPhase.COASTAL_COLLAPSE:
            message=("Select a highlighted coast hex, then press Enter to apply one stress."
                     if match.collapse_targets else "No eligible coast. Press Enter to skip.")
        else:
            message="Ocean Activity: press Enter to advance; round-end hazards resolve when due."
        self._refresh_match(message)

    def _view_actions(self, actor_id):
        return tuple(a for a in self.match.legal_actions(actor_id)
                     if (a.kind in WATER_ENTRY_ACTIONS)==self.abandon_mode)

    def _refresh_surge_hud(self):
        match=self.match
        stage=match.surge_stage
        palette={SurgeStage.STABLE:(130,205,207),SurgeStage.UNSTABLE:(249,208,106),
                 SurgeStage.CRITICAL:(255,155,79),SurgeStage.WARNING:(255,103,98),
                 SurgeStage.FINAL_ROUND:(255,103,98),SurgeStage.STRUCK:(255,103,98)}
        self.tide_text.color=color.rgb32(*palette.get(stage,(130,205,207)))
        if match.surge.enabled:
            n=len(match.tide.flooded)
            until=match.tide.rounds_until_rise
            risk={SurgeStage.WARNING:"SURGE WARNING",SurgeStage.FINAL_ROUND:"FINAL ROUND",
                  SurgeStage.STRUCK:"SURGE STRUCK"}.get(stage,stage.value.upper())
            first=f"Tide {match.tide.level} | {n}/{len(match.board.land)} flooded"
            second=f"{match.flooded_percent}% | {risk}"
            if stage in (SurgeStage.STABLE,SurgeStage.UNSTABLE,SurgeStage.CRITICAL):
                second+=f" | Rise: {until}r"
            self.tide_text.text=first+"\n"+second
        self.surge_banner.enabled=(stage in (SurgeStage.WARNING,SurgeStage.FINAL_ROUND,SurgeStage.STRUCK)
                                   and (not match.finished or match.last_surge is not None))
        if self.surge_banner.enabled:
            self.surge_head.text=("THE GREAT SURGE" if stage is SurgeStage.STRUCK else "CATASTROPHE IMMINENT")
            self.surge_detail.text=(
                f"Final round begins next | Round {match.surge.final_round}" if stage is SurgeStage.WARNING else
                f"FINAL ROUND {match.round} | Evacuate before round ends" if stage is SurgeStage.FINAL_ROUND else
                "Island submerged | Banked treasure and rescued crew are safe")
        if match.last_surge:
            self.ocean_header.text="GREAT SURGE"
            self.ocean_text.text=f"{len(match.last_surge.lost)} crew lost in surge.\n{len(match.last_surge.vessels)} vessels destroyed."
            self.last_event_text.text="Rescue stations remain safe."

    def _refresh_match(self,message=""):
        match=self.match
        self._clear_highlights()
        self._refresh_ocean_hud()
        self._refresh_marine_markers()
        self._phase_hud()
        tide=match.tide
        self.count_text.text=f"{len(self.board.land)-len(tide.flooded)} dry | {len(match.vessels)} boats | {len(self.board.stations)} stations"
        if tide.enabled:
            until=tide.rounds_until_rise
            self.tide_text.text=f"Tide {tide.level} | {len(tide.flooded)}/{len(self.board.land)} flooded\nNext rise: {until} round(s)"
        else:
            self.tide_text.text="Calm-water practice mode"
        self._refresh_surge_hud()
        if match.finished:
            self.active_text.text=(("Great Surge struck." if match.last_surge else "Evacuation complete.")+
                                   f"\n{match.rescued_count()} safe | {match.lost_count()} lost")
            self.active_text.color=color.rgb32(130,205,207)
            self.actor_id=None
        else:
            team=match.active_team
            ap=(f"{match.points}/{match.turn_budget} AP remaining" if match.phase is TurnPhase.MANEUVER
                else f"{match.turn_budget} AP ready" if match.phase is TurnPhase.PREPARATION
                else "Maneuver closed")
            self.active_text.text=f"{team.name} | Round {match.round}\n{ap}"
            self.active_text.color=color.rgb32(*team.rgb)
        for i,(dot,label) in enumerate(self.team_rows):
            dot.enabled=label.enabled=i<len(match.teams)
            if i<len(match.teams):
                team=match.teams[i]
                dot.color=color.rgb32(*team.rgb)
                score=match.score(team)
                label.text=f"{team.name}  {score.total} pts | {score.rescued} safe / {score.lost} lost"
                label.scale=.78
        if match.phase is TurnPhase.COASTAL_COLLAPSE:
            self.actor_id=None
            targets=match.collapse_targets
            self.actor_text.text=(f"{len(targets)} eligible coastal hexes\nSelect one, then press Enter."
                                  if targets else "No eligible coastal land.\nEnter: skip coastal collapse.")
            for coord in targets:
                rgb=(255,150,66) if tide.integrity[coord]==1 else (102,244,245)
                marker=Entity(parent=self.board_root,model=selection_ring(.77,.12),
                              position=self.visuals[coord].position+Vec3(0,.045,0),
                              color=color.rgb32(*rgb),double_sided=True)
                self.action_markers.append(marker)
        elif match.phase is TurnPhase.PREPARATION:
            self.actor_id=None
            if self.tactic_mode is not None:
                targets=match.tactic_targets(self.tactic_mode)
                self.actor_text.text=f"{self.tactic_mode.value} target\n{len(targets)} eligible hex(es)"
                for coord in targets:
                    self.action_markers.append(Entity(parent=self.board_root,model=selection_ring(.85,.13),
                        position=self.visuals[coord].position+Vec3(0,.045,0),color=color.rgb32(127,204,255),double_sided=True))
            elif match.tactics_enabled:
                self.actor_text.text=f"T: field notes ({sum(match.tactics_hand().values())}/{HAND_LIMIT})\n"+(
                    "Preparation note played." if match.tactic_played else "Enter: begin Maneuver.")
            else:
                self.actor_text.text="Review forecast and supplies.\nEnter: begin Maneuver."
        elif match.phase is TurnPhase.OCEAN_ACTIVITY:
            self.actor_id=None
            collapse=match.last_collapse
            if collapse is None:
                detail="No coastal stress this turn."
            else:
                st=collapse.stress
                detail=(f"Flooded: ({st.coord.q},{st.coord.r})" if st.submerged
                        else f"Stress: {st.before} to {st.after} integrity")
            next_creature=match.next_creature
            self.actor_text.text=(detail+"\nNext: "+next_creature.kind.value if next_creature
                                  else detail+("\nQuiet marine turn." if match.marine_upcoming else "\nEnter: resolve / advance."))
        elif self.actor_id is not None:
            if self.actor_id in match.crew:
                crew=match.crew[self.actor_id].crew
                name=f"{crew.team.name} {crew.display_role}"
            else:
                name=f"Vessel {self.actor_id}"
            if self.artifact_mode:
                depositing=self.artifact_mode=="deposit"
                targets=match.deposit_targets(self.actor_id) if depositing else match.artifact_targets(self.actor_id)
                self.actor_text.text=(f"Deposit: {name}\n{len(targets)} station(s) | 1 AP" if depositing
                                      else f"Artifact: {name}\n{len(targets)} site(s) | 1 AP")
                for coord in targets:
                    self.action_markers.append(Entity(parent=self.board_root,model=selection_ring(.89,.13),
                        position=self.visuals[coord].position+Vec3(0,.042,0),color=color.rgb32(*ARTIFACT_TARGET),double_sided=True))
                actions=()
            elif self.specialty_mode:
                targets=match.specialty_targets(self.actor_id)
                self.actor_text.text=f"{match.specialty_name(self.actor_id)}: {name}\n{len(targets)} target(s) | 1 AP"
                for coord in targets:
                    self.action_markers.append(Entity(parent=self.board_root,model=selection_ring(.89,.13),
                        position=self.visuals[coord].position+Vec3(0,.042,0),color=color.rgb32(*SPECIALTY_COLOR),double_sided=True))
                actions=()
            elif self.salvage_mode:
                targets=match.recoverable(self.actor_id)
                self.actor_text.text=f"Recover: {name}\n{len(targets)} pickup(s) | 1 AP"
                for coord in targets:
                    marker=Entity(parent=self.board_root,model=selection_ring(.89,.13),
                                  position=self.visuals[coord].position+Vec3(0,.042,0),
                                  color=color.rgb32(255,222,91),double_sided=True)
                    self.action_markers.append(marker)
                actions=()
            else:
                actions=self._view_actions(self.actor_id)
                vessel=match.vessels.get(self.actor_id)
                if self.abandon_mode:
                    self.actor_text.text=f"Enter water: {name}\n{len(actions)} hex(es) | {actions[0].cost if actions else 0} AP"
                elif vessel and match.shared_vessels and not match.can_command(vessel.id):
                    self.actor_text.text=f"Selected: {name}\nService only | Tab: crew"
                elif vessel and vessel.hull_strain:
                    self.actor_text.text=f"Selected: {name} | H: {match.repair_cost(vessel.id)} AP\nHull {vessel.hull_strain}/2 | {len(actions)} moves"
                else:
                    self.actor_text.text=f"Selected: {name}\n{len(actions)} reachable destination(s)"
                    if match.deposit_targets(self.actor_id):
                        self.actor_text.text=f"Selected: {name}\nP: deposit | Click station: evacuate"
            if self.actor_id==match.route_target and not (self.salvage_mode or self.specialty_mode or self.abandon_mode or self.artifact_mode):
                self.actor_text.text=f"Selected: {name}\nRoute: next costly move -1 AP"
            for action in actions:
                marker=Entity(parent=self.board_root,model=selection_ring(.89,.13),
                              position=self.visuals[action.destination].position+Vec3(0,.042,0),
                              color=color.rgb32(*((255,112,104) if self.abandon_mode else {1:(98,255,175),2:(255,163,65),3:(196,154,253),4:(255,96,155)}[action.cost])),
                              double_sided=True)
                self.action_markers.append(marker)
        else:
            self.actor_text.text="Select a crew member or vessel." if not match.finished else "O: results | R twice: restart."
        self._refresh_equipment()
        self.status_text.text=message
        if self.selected is not None:
            self.select(self.selected)
        self._refresh_crew_identity()
        if match.finished and not self.results_shown:
            self.results_shown=True
            self._show_scorecard()

    def click_tile(self, coord):
        if self.scorecard.enabled or self.tactical_panel.enabled or self.role_panel.enabled:
            return
        self.pending_reset=None
        if self.match is None:
            self.select(coord)
            self._refresh_crew_identity()
            return
        match=self.match
        if match.phase is TurnPhase.PREPARATION and self.tactic_mode is not None:
            try:
                message=match.play_tactic(self.tactic_mode,coord)
            except ManeuverError as exc:
                self._refresh_match(str(exc))
                return
            self.tactic_mode=None
            self._sync_pieces()
            self.select(coord)
            self._refresh_match(message)
            return
        if match.phase is not TurnPhase.MANEUVER:
            self.actor_id=None
            self.select(coord)
            if match.phase is TurnPhase.COASTAL_COLLAPSE:
                if coord in match.collapse_targets:
                    before=match.tide.integrity[coord]
                    message=("Press Enter to submerge this hex and strand any occupant." if before==1
                             else f"Press Enter to reduce integrity from {before} to {before-1}.")
                else:
                    message="Not eligible for coastal stress. Choose a highlighted dry coastal hex."
            else:
                message="Inspecting tile. Enter advances the current phase." if not match.finished else "O: final results."
            self._refresh_match(message)
            return
        if self.artifact_mode and self.actor_id is not None:
            try:
                message=(match.deposit_artifacts(self.actor_id,coord) if self.artifact_mode=="deposit"
                         else match.recover_artifact(self.actor_id,coord))
            except ManeuverError as exc:
                self._refresh_match(str(exc))
                return
            self.artifact_mode=False
            self._sync_pieces()
            # Keep the actor's tile selected for cargo details and passenger cycling.
            self.select(match.location(self.actor_id))
            self._refresh_match(message)
            return
        if self.specialty_mode and self.actor_id is not None:
            try:
                message=match.use_specialty(self.actor_id,coord)
            except ManeuverError as exc:
                self._refresh_match(str(exc))
                return
            self.specialty_mode=False
            self._sync_tide()
            self._sync_pieces()
            self.select(coord)
            # Retain selection of the acting crew on its own hex after a targeted action,
            # but inspect the target so the Survey result is visible.
            self._refresh_match(message)
            return
        if self.salvage_mode and self.actor_id is not None:
            try:
                message=match.recover(self.actor_id,coord)
            except ManeuverError as exc:
                self._refresh_match(str(exc))
                return
            self.salvage_mode=False
            self._sync_pieces()
            self._refresh_match(message)
            return
        if self.actor_id is not None:
            # Only highlighted destinations perform a move. Other clicks inspect
            # or switch actors, and do not consume action points.
            action=next((a for a in self._view_actions(self.actor_id) if a.destination==coord),None)
            if action is not None:
                try:
                    previous_score=match.score(match.active_team).total
                    previously_seen=set(match.artifact_sites)
                    result=match.perform(self.actor_id,coord)
                except ManeuverError as exc:
                    self._refresh_match(str(exc))
                    return
                self.abandon_mode=False
                self._sync_pieces()
                message=f"{result.kind.value}: {result.cost} AP spent."
                if result.kind==ActionKind.EVACUATE:
                    rescued=match.crew[result.actor_id].crew
                    gained=match.score(rescued.team).total-previous_score
                    cargo_points=match.artifact_value(result.actor_id)
                    self.actor_id=None
                    message=f"{rescued.display_role} safely evacuated. +{gained} points"+(f" incl. {cargo_points} artifact pts." if cargo_points else ".")
                elif result.kind in (ActionKind.BOARD, ActionKind.TRANSFER):
                    dest_boat=match.vessel_at(coord)
                    verb="Transferred" if result.kind==ActionKind.TRANSFER else "Boarded"
                    message=f"{verb}. "+("Click vessel or Tab to steer." if match.can_command(dest_boat.id)
                                          else "Rival helm. Tab for crew / vessel service.")
                elif result.kind in WATER_ENTRY_ACTIONS:
                    reserve=match.crew[result.actor_id].flotation
                    message=f"Entered water: {reserve} flotation | {result.cost} AP."
                new_treasure=set(match.artifact_sites)-previously_seen
                if new_treasure:
                    message+=f" Treasure discovered: {len(new_treasure)}!"
                self.select(coord)
                if match.finished:
                    message=f"Evacuation complete: {match.rescued_count()} safe, {match.lost_count()} lost."
                elif match.points==0:
                    message+=" Press Enter for Coastal Collapse." if match.structured_turns else " Press Enter to end turn."
                self._refresh_match(message)
                return
        if self.abandon_mode:
            self._refresh_match("Choose a coral-highlighted water hex, or press B to cancel.")
            return
        self.select(coord)
        actors=match.actors_at(coord)
        self.actor_id=actors[0] if actors else None
        if match.finished:
            message="Evacuation complete. Press R twice to restart."
        elif not actors:
            message="Inspecting tile. Select your crew or an available vessel."
        elif self.actor_id in match.vessels and not match.can_command(self.actor_id):
            message="Rival helm. H repairs, G recovers supplies, Tab selects passenger."
        elif not self._view_actions(self.actor_id) and (match.shared_vessels or match.specializations_enabled) and any(
                a.kind in WATER_ENTRY_ACTIONS for a in match.legal_actions(self.actor_id)):
            message="B: deliberately enter clear water. Tab: cycle selection."
        elif not self._view_actions(self.actor_id):
            message=("Hull disabled. Press H to repair if your crew is aboard."
                     if self.actor_id in match.vessels and match.vessels[self.actor_id].hull_strain>=MAX_HULL_STRAIN
                     else "No affordable destination. Select another actor or press Enter.")
        else:
            message="Click a highlighted destination."
            if len(actors)>1:
                message+=" Tab cycles vessel / own passengers."
        self._refresh_match(message)

    def _match_input(self,key):
        match=self.match
        self.pending_reset=None
        if key=='i':
            self._show_roles()
        elif key=='p':
            self.salvage_mode=self.specialty_mode=self.abandon_mode=False
            if self.artifact_mode=="deposit":
                self.artifact_mode=False
                self._refresh_match("Deposit targeting cancelled.")
            else:
                self.artifact_mode=False
                error=match.deposit_error(self.actor_id)
                if error:
                    self._refresh_match(error)
                else:
                    self.artifact_mode="deposit"
                    self._refresh_match("P: click a gold station to deposit all cargo (1 AP); crew stays aboard or swimming.")
        elif key=='j':
            self.salvage_mode=self.specialty_mode=self.abandon_mode=False
            if self.artifact_mode=="recover":
                self.artifact_mode=False
                self._refresh_match("Artifact targeting cancelled.")
            else:
                self.artifact_mode=False
                error=match.artifact_error(self.actor_id,choosing=True)
                if error:
                    self._refresh_match(error)
                elif not match.artifact_targets(self.actor_id):
                    self._refresh_match("No known artifact within excavation or salvage range.")
                else:
                    self.artifact_mode="recover"
                    self._refresh_match("J: click a pale-gold artifact target. 1 AP; J cancels.")
        elif key=='k':
            self.artifact_mode=False
            self.salvage_mode=self.abandon_mode=False
            if self.specialty_mode:
                self.specialty_mode=False
                self._refresh_match("Specialty targeting cancelled.")
            else:
                error=match.specialty_error(self.actor_id,choosing=True)
                if error:
                    self._refresh_match(error)
                else:
                    self.specialty_mode=True
                    self._refresh_match("Choose a turquoise specialty target. K cancels.")
        elif key=='t':
            if match.finished or not match.tactics_enabled:
                self._refresh_match("Field notes unavailable in this match.")
            else:
                self._show_tactics()
        elif key=='enter':
            self.artifact_mode=False
            self.specialty_mode=False
            self.tactic_mode=None
            self.salvage_mode=False
            self.abandon_mode=False
            if match.structured_turns and match.phase is not TurnPhase.OCEAN_ACTIVITY:
                self._advance_structured_phase()
                return
            previously_seen=set(match.artifact_sites)
            match.end_turn()
            outcome=match.last_tide
            if outcome is not None:
                self.forecast_view=False
                self._sync_tide()
                self._sync_ocean()
                ocean=match.last_ocean
                if ocean is not None:
                    self.last_event_message=(f"Last: {len(ocean.moves)} drift / {len(ocean.blocked)} block / {len(ocean.anchored)} hold"
                                             if ocean.event.kind in (EventKind.CURRENT,EventKind.WHIRLPOOL)
                                             else f"Last: {ocean.event.kind.value} ended")
                elif match.ocean.enabled:
                    self.last_event_message="Ocean phase ended."
                if match.last_discoveries:
                    self.last_event_message=f"New discoveries: {len(match.last_discoveries)}"
            reveals=set(match.artifact_sites)-previously_seen
            if reveals or match.last_expired_artifacts:
                self.last_event_message=(f"Treasure found: {len(reveals)} | Sank: {len(match.last_expired_artifacts)}")
            self._sync_pieces()
            self.actor_id=None
            self.selected=None
            self.marker.enabled=False
            self.inspector.text="No tile selected.\nClick a hex to inspect it."
            self._set_inspector_identity(None)
            if match.finished:
                message=f"Evacuation complete: {match.rescued_count()} safe, {match.lost_count()} lost."
            else:
                message=(f"{match.active_team.name}'s turn. Enter to begin Maneuver."
                         if match.structured_turns else f"{match.active_team.name}'s turn.")
            if outcome is not None and match.tide.enabled:
                f=outcome.flood
                message=(f"Tide {f.level} | {len(f.eroded)} eroded, {len(f.submerged)} flooded, "
                         f"{len(outcome.stranded)} stranded, {len(outcome.lost)} lost. "+message)
            if match.last_marine:
                event=match.last_marine
                if outcome is not None and match.tide.enabled and not match.finished:
                    message=(f"{event.detail} | Tide {outcome.flood.level}: {len(outcome.flood.submerged)} flooded, "
                             f"{len(outcome.lost)} lost | {match.active_team.name}: Enter to move.")
                else:
                    message=event.detail+". "+message
            if match.last_surge:
                message=f"THE GREAT SURGE: {len(match.last_surge.lost)} lost. Final results."
            elif match.surge_stage is SurgeStage.FINAL_ROUND:
                message=f"FINAL ROUND: {match.active_team.name}'s last turn. Enter: Maneuver."
            self._refresh_match(message)
        elif key=='o':
            self._show_scorecard()
        elif key in EQUIPMENT_KEYS:
            self.specialty_mode=False
            self._use_equipment(EQUIPMENT_KEYS[key])
        elif key=='v':
            if not match.ocean.enabled:
                self._refresh_match("Ocean events are disabled.")
                return
            self.forecast_view=not self.forecast_view
            self._sync_ocean()
            self._refresh_match("Forecast overlay only; moves still use current conditions."
                                if self.forecast_view else "Showing current ocean conditions.")
        elif key=='m':
            if not match.marine.enabled:
                self._refresh_match("Marine hazards are disabled.")
            elif not match.marine_due:
                self.marine_range_view=False
                self._refresh_match("No creature activates this turn.")
            else:
                self.marine_range_view=not self.marine_range_view
                self._refresh_match("Pink inner rims show next creature's water range."
                                    if self.marine_range_view else "Marine range hidden.")
        elif key=='h':
            self.artifact_mode=False
            self.specialty_mode=False
            self.salvage_mode=False
            self.abandon_mode=False
            try:
                message=match.repair(self.actor_id)
            except ManeuverError as exc:
                message=str(exc)
            else:
                self._sync_pieces()
            self._refresh_match(message)
        elif key=='b':
            self.artifact_mode=False
            self.specialty_mode=False
            self.salvage_mode=False
            if self.abandon_mode:
                self.abandon_mode=False
                self._refresh_match("Water entry cancelled.")
            elif not (match.shared_vessels or match.specializations_enabled):
                self._refresh_match("Deliberate water entry is disabled in this mode.")
            elif not any(a.kind in WATER_ENTRY_ACTIONS for a in match.legal_actions(self.actor_id)):
                self._refresh_match("Select your passenger or coastal crew with clear adjacent water and enough AP.")
            else:
                self.abandon_mode=True
                self._refresh_match("Click a coral water hex to enter water (1 AP from vessel, 2 AP from land). B cancels.")
        elif key=='g':
            self.artifact_mode=False
            self.specialty_mode=False
            self.abandon_mode=False
            if self.salvage_mode:
                self.salvage_mode=False
                self._refresh_match("Recovery cancelled.")
            elif match.phase is not TurnPhase.MANEUVER or self.actor_id is None:
                self._refresh_match("Select your crew or staffed vessel during Maneuver.")
            elif not match.recoverable(self.actor_id):
                self._refresh_match(f"No eligible supplies nearby (range {match.recovery_range(self.actor_id)}, 1 AP).")
            else:
                self.salvage_mode=True
                self._refresh_match("Click a gold pickup hex to recover for 1 AP. G cancels.")
        elif key=='tab':
            self.artifact_mode=False
            self.specialty_mode=False
            self.salvage_mode=False
            self.abandon_mode=False
            if match.phase is not TurnPhase.MANEUVER:
                self._refresh_match("Crew selection is available during Maneuver.")
                return
            if self.selected is None:
                self._refresh_match("Select a vessel with your crew aboard.")
                return
            actors=match.actors_at(self.selected)
            if actors:
                i=actors.index(self.actor_id) if self.actor_id in actors else -1
                self.actor_id=actors[(i+1)%len(actors)]
                if self.actor_id in match.vessels and not match.can_command(self.actor_id):
                    self._refresh_match("Service only: H repairs, G recovers supplies, 5-9 uses gear.")
                elif self.actor_id in match.vessels and match.vessels[self.actor_id].hull_strain>=MAX_HULL_STRAIN:
                    self._refresh_match("Hull disabled. Press H to repair if your crew is aboard.")
                elif self._view_actions(self.actor_id):
                    self._refresh_match("Click a highlighted destination.")
                elif match.shared_vessels and any(a.kind in WATER_ENTRY_ACTIONS for a in match.legal_actions(self.actor_id)):
                    self._refresh_match("B: deliberately enter clear water. Tab: cycle selection.")
                else:
                    self._refresh_match("No affordable destination. Tab cycles selection.")
            else:
                self._refresh_match("No controllable actor on this tile.")
        elif key=='c':
            self.artifact_mode=False
            self.specialty_mode=False
            self.tactic_mode=None
            self.salvage_mode=False
            self.abandon_mode=False
            self.actor_id=None
            self.selected=None
            self.marker.enabled=False
            self.inspector.text="No tile selected.\nClick a hex to inspect it."
            self._set_inspector_identity(None)
            self._refresh_match("Selection cleared.")
        elif key in ('f','backspace','space'):
            self._refresh_match("Deployment is finished. Click highlighted destinations.")

    def _reset_request(self,key):
        if self.match is not None and self.pending_reset!=key:
            self.pending_reset=key
            self._refresh_match(f"Press {key.upper()} again to discard this match and restart.")
            return
        if key in ('2','3','4'):
            self.players=int(key)
        self.rebuild(self.board.seed+1 if key=='n' else self.board.seed)

    def reset_camera(self):
        self.target=Vec3(0,0,0)
        self.yaw=-30
        self.pitch=55
        self.zoom=28
        camera.orthographic=True
        self._apply_camera()

    def _apply_camera(self):
        yaw,pitch=radians(self.yaw),radians(self.pitch)
        distance=40
        camera.position=self.target+Vec3(distance*cos(pitch)*sin(yaw),distance*sin(pitch),
                                          -distance*cos(pitch)*cos(yaw))
        camera.look_at(self.target)
        camera.fov=self.zoom

    def input(self,key):
        # Confirmation requires consecutive reset commands, not simply two
        # presses sometime during the match. Ignore key-release/hold events.
        if self.pending_reset is not None and key in (
                "i","space","backspace","f","enter","tab","c","v","o","g","h",
                "m","b","t","k","j","p","left mouse down","scroll up","scroll down",
                "home","w","a","s","d","left arrow","right arrow","up arrow",
                "down arrow","escape",*EQUIPMENT_KEYS):
            self.pending_reset=None
            if self.match is not None:
                self._refresh_match("Restart cancelled.")
        if self.role_panel.enabled:
            if key in ('i','escape'):
                self._hide_roles()
            return
        if self.tactical_panel.enabled:
            if key in ('t','escape'):
                self._hide_tactics()
            elif key in ('1','2','3','4','5'):
                self._choose_tactic(tuple(TacticKind)[int(key)-1])
            return
        if self.scorecard.enabled:
            if key in ('o','escape'):
                self._hide_scorecard()
            return
        if key=='left mouse down':
            a=window.aspect_ratio
            if ((mouse.x < -a/2+.388 and mouse.y > -.318)
                    or (mouse.x > a/2-.338 and mouse.y > .482-self.right_panel.scale_y)
                    or (abs(mouse.x) < .715 and mouse.y < -.352)):
                return
            hovered=mouse.hovered_entity
            coord=getattr(hovered,'tile_coord',None)
            if coord is not None and self.visuals.get(coord) is hovered:
                self.click_tile(coord)
        elif key=='i':
            self._show_roles()
        elif key in ('space','backspace','f','enter','tab','c','v','o','g','h','m','b','t','k','j','p',*EQUIPMENT_KEYS):
            if self.match is None:
                self._setup_action(key)
            else:
                self._match_input(key)
        elif key in ('2','3','4','n','r'):
            self._reset_request(key)
        elif key=='scroll up':
            self.zoom=max(9,self.zoom-2)
        elif key=='scroll down':
            self.zoom=min(42,self.zoom+2)
        elif key=='home':
            self.reset_camera()
        elif key=='escape':
            if self.on_menu is not None:
                self.on_menu()
            else:
                application.quit()

    def update(self):
        if self.role_panel.enabled:
            self.role_panel.resize()
            return
        if self.tactical_panel.enabled:
            self.tactical_panel.resize()
            return
        if self.scorecard.enabled:
            self.scorecard.resize()
            return
        dt=min(time.dt,.1)
        self.yaw+=(held_keys['right arrow']-held_keys['left arrow'])*70*dt
        self.pitch=max(28,min(85,self.pitch+(held_keys['up arrow']-held_keys['down arrow'])*45*dt))
        a=radians(self.yaw)
        forward=Vec3(-sin(a),0,cos(a))
        right=Vec3(cos(a),0,sin(a))
        move=(forward*(held_keys['w']-held_keys['s'])+right*(held_keys['d']-held_keys['a']))
        self.target+=move*dt*self.zoom*.36
        self.target.x=max(-19,min(19,self.target.x))
        self.target.z=max(-19,min(19,self.target.z))
        self._apply_camera()
        self._place_hud()
        self._refresh_crew_identity()
        if self.match is not None and not self.match.finished:
            hovered=next((kind for kind,button in self.equipment_buttons.items()
                          if button.hovered),None)
            self.equipment_help.text=(EQUIPMENT_HINTS[hovered] if hovered is not None
                                      else "Select target; click item or press 5-9")
