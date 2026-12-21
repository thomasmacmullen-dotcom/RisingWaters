"""Crew specialty reference panel."""
from ursina import Entity, Text, Button, color, camera, window
from game.balance import BASELINE
from game.deployment import CREW_ROLES
from graphics.crew_identity import ROLE_CODES

INK=color.rgb32(233,247,245)
MUTED=color.rgb32(161,190,199)
ACCENT=color.rgb32(105,231,221)
ROWS=(
    ("Scout", "Uphill walking costs 1 AP.", "K: survey adjacent dry land for 1 AP; result is private to your team."),
    ("Engineer", "H: one free hull repair per turn while aboard the vessel.", "K: restore 1 integrity to adjacent damaged land while ashore (1 AP)."),
    ("Medic", "Enters water with +1 flotation, up to 4.", "K: give an adjacent friendly swimmer +1 flotation (1 AP)."),
    ("Researcher", "Reveals adjacent treasure. G/J: floating recovery within 2 hexes.", "J: adjacent dry site; carry 2 artifacts, +1 each deposited or evacuated."),
)

class RolePanel(Entity):
    def __init__(self,close,parent=None):
        super().__init__(parent=camera.ui if parent is None else parent,z=-.12,enabled=False)
        self.shade=Entity(parent=self,model="quad",scale=(2,1.1),color=color.rgba32(4,16,25,210),z=.06)
        Entity(parent=self,model="quad",scale=(1.24,.82),color=color.rgb32(13,32,44),z=.03)
        Entity(parent=self,model="quad",position=(0,.407,.02),scale=(1.24,.006),color=ACCENT)
        Text(parent=self,text="CREW SPECIALIZATIONS",origin=(0,0),y=.355,scale=1.18,color=ACCENT)
        self.summary=Text(parent=self,origin=(0,0),y=.300,scale=.87,color=MUTED)
        self.values={}
        self.targeted={}
        for i,(role,passive,targeted) in enumerate(ROWS):
            row=Entity(parent=self,y=.211-i*.136)
            Entity(parent=row,model="quad",position=(0,-.029,.025),scale=(1.13,.123),color=color.rgb32(24,45,57))
            Text(parent=row,text=f"{role} ({ROLE_CODES[role]})" + (f" x{CREW_ROLES.count(role)} per team" if CREW_ROLES.count(role)>1 else ""),x=-.54,y=.021,scale=1.04,color=INK)
            self.values[role]=Text(parent=row,text=f"{BASELINE.rescue_values[role]} rescue pts",x=.54,y=.018,origin=(.5,0),scale=.84,color=color.rgb32(255,210,120))
            Text(parent=row,text=passive,x=-.54,y=-.019,scale=.82,color=MUTED)
            self.targeted[role]=Text(parent=row,text=targeted,x=-.54,y=-.054,scale=.79,color=MUTED)
        Text(parent=self,text="K/G/J/B: explicit targeting; C cancels. Use specialty actions in Maneuver.",x=-.55,y=-.325,scale=.76,color=ACCENT)
        Text(parent=self,text="I / Esc to close",x=-.55,y=-.373,origin=(-.5,0),scale=.72,color=MUTED)
        Button(parent=self,text="Back to game",position=(.407,-.373,-.025),scale=(.31,.045),
               text_size=.88,color=color.rgb32(35,86,94),highlight_color=color.rgb32(53,119,126),radius=.08,on_click=close)

    def resize(self):
        scale=min(1,(window.aspect_ratio-.035)/1.24)
        self.scale=scale
        self.shade.scale=(window.aspect_ratio/scale+.02,1/scale+.02)

    def show(self,enabled,balance=BASELINE):
        self.summary.text=(balance.label+" | Select your own crew during Maneuver." if enabled else
                           balance.label+" | Specialties disabled in this practice mode.")
        for role,points in balance.rescue_values.items():
            self.values[role].text=f"{points} rescue pts"
        self.targeted["Medic"].text=f"K: give an adjacent friendly swimmer +{balance.medical_aid} flotation, max 4 (1 AP)."
        self.targeted["Researcher"].text=("J: adjacent dry site; carry 2 artifacts"+
            (f", +{balance.researcher_bonus} each secured." if balance.researcher_bonus else "; standard artifact prices."))
        self.resize()
        self.enabled=True
