"""Modal inventory of the active expedition's tactical field notes."""
from ursina import Entity, Text, Button, camera, window, color
from game.tactics import TacticKind, DEFENSIVE_TACTICS, HAND_LIMIT, TACTIC_HINTS
from game.phases import TurnPhase

INK = color.rgb32(233,247,245)
MUTED = color.rgb32(161,190,199)
ACCENT = color.rgb32(127,204,255)

class TacticalPanel(Entity):
    def __init__(self, close, choose, parent=None):
        super().__init__(parent=camera.ui if parent is None else parent,z=-.12,enabled=False)
        self.shade=Entity(parent=self,model='quad',scale=(2,1.1),color=color.rgba32(4,16,25,210),z=.06)
        Entity(parent=self,model='quad',scale=(1.24,.82),color=color.rgb32(13,32,44),z=.03)
        Entity(parent=self,model='quad',position=(0,.407,.02),scale=(1.24,.006),color=ACCENT)
        Text(parent=self,text="TACTICAL FIELD NOTES",origin=(0,0),y=.355,scale=1.15,color=ACCENT)
        self.summary=Text(parent=self,origin=(0,0),y=.302,scale=.90,color=INK)
        self.slot=Text(parent=self,x=-.55,y=.249,scale=.78,color=MUTED)
        self.rows={}
        for i,kind in enumerate(TacticKind):
            root=Entity(parent=self,y=.188-i*.104)
            Entity(parent=root,model='quad',position=(0,-.017,.025),scale=(1.13,.097),
                   color=color.rgb32(24,45,57))
            name=Text(parent=root,x=-.54,y=.01,scale=.92,color=INK)
            Text(parent=root,text=TACTIC_HINTS[kind],x=-.54,y=-.027,scale=.76,color=MUTED)
            button=Button(parent=root,position=(.427,.006,-.025),scale=(.23,.044),
                          text_size=.82,radius=.08,highlight_color=color.rgb32(53,119,126))
            button.on_click=lambda k=kind: choose(k)
            self.rows[kind]=(name,button)
        self.message=Text(parent=self,x=-.55,y=-.325,scale=.76,color=ACCENT)
        self.close_button=Button(parent=self,text="Back to game",position=(.407,-.373,-.025),
                                 scale=(.31,.045),text_size=.88,color=color.rgb32(35,86,94),
                                 highlight_color=color.rgb32(53,119,126),radius=.08,on_click=close)
        Text(parent=self,text="1-5: choose  |  T / Esc: close",x=-.55,y=-.373,origin=(-.5,0),scale=.72,color=MUTED)

    def resize(self):
        scale=min(1,(window.aspect_ratio-.035)/1.24)
        self.scale=scale
        self.shade.scale=(window.aspect_ratio/scale+.02,1/scale+.02)

    def show(self, match, message=""):
        self.summary.text=f"{match.active_team.name} | {match.phase.value} | {sum(match.tactics_hand().values())}/{HAND_LIMIT} notes"
        self.summary.color=color.rgb32(*match.active_team.rgb)
        self.slot.text="Preparation note used this turn" if match.tactic_played else "One Preparation note per turn; armed reactions are separate."
        for i,(kind,(name,button)) in enumerate(self.rows.items(),1):
            stock=match.tactics_hand()[kind]
            name.text=f"{i}   {kind.value}  x{stock}"
            name.color=INK if stock else MUTED
            if kind in DEFENSIVE_TACTICS:
                armed=match.defense_armed(kind)
                label=("Armed / hold" if armed else "Held / arm") if stock else "Not collected"
                available=bool(stock and match.phase is TurnPhase.PREPARATION)
                if stock and not available:
                    label="Armed" if armed else "Held"
            else:
                available=not match.tactic_error(kind,choosing=True)
                label=("Play" if kind is TacticKind.RALLY else "Choose target") if available else ("Unavailable" if stock else "Not collected")
            button.text=label
            button.color=color.rgb32(35,86,94) if available else color.rgb32(40,53,61)
        self.message.text=message or "Recover blue field-note crates with G during Maneuver."
        self.resize()
        self.enabled=True
