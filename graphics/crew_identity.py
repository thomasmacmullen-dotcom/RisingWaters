"""Screen-space role tags that remain readable as the board orbits and zooms."""
from ursina import Entity, Text, application, camera, color, destroy, window
from panda3d.core import Point2, Point3

ROLE_CODES={"Scout":"SCT","Engineer":"ENG","Medic":"MED","Researcher":"RES"}
GOLD=color.rgb32(255,234,139)
WHITE=color.rgb32(245,251,250)
BACKGROUND=color.rgba32(12,31,44,245)


class CrewTag:
    def __init__(self,parent,crew,piece):
        self.crew=crew
        self.piece=piece
        self.anchor=Entity(parent=piece,position=(0,.90,0))
        # No colliders: tags cannot intercept board selection or movement clicks.
        self.root=Entity(parent=parent,enabled=False)
        self.outline=Entity(parent=self.root,model='quad',z=.006,color=GOLD)
        self.background=Entity(parent=self.root,model='quad',z=.003,color=BACKGROUND)
        self.stripe=Entity(parent=self.root,model='quad',z=0,color=color.rgb32(*crew.team.rgb))
        self.label=Text(parent=self.root,origin=(0,0),color=WHITE,z=-.002)
        self.style=None
        self.cargo_count=None
        self.width=0
        self.height=0

    def configure(self,style,cargo_count=0):
        if style==self.style and cargo_count==self.cargo_count:
            return
        self.style=style
        self.cargo_count=cargo_count
        expanded=style in ("selected","hover")
        code=ROLE_CODES[self.crew.role]
        if self.crew.scout_number is not None:
            code+=str(self.crew.scout_number)
        self.label.text=f"{self.crew.team.name} {self.crew.display_role}" if expanded else code
        if cargo_count:
            self.label.text+=f" [{cargo_count}]"
        self.label.scale=.94 if expanded else .77
        self.label.x=.005
        self.width=max(.048,self.label.width*self.label.scale_x+.024)
        self.height=.032 if expanded else .024
        self.background.scale=(self.width,self.height)
        self.outline.scale=(self.width+.005,self.height+.005)
        self.outline.enabled=style=="selected"
        self.stripe.scale=(.006,self.height-.006)
        self.stripe.x=-self.width/2+.006

    def destroy(self):
        destroy(self.root)
        destroy(self.anchor)


class CrewIdentityOverlay(Entity):
    """One tag for each on-board member; passenger tags expand only on selection."""
    def __init__(self,parent=None):
        super().__init__(parent=camera.ui if parent is None else parent,z=.08)
        self.role_tags={}

    def clear(self):
        for tag in self.role_tags.values():
            tag.destroy()
        self.role_tags.clear()

    @staticmethod
    def _overlap(a,b):
        return (abs(a[0]-b[0])<(a[2]+b[2])/2+.005 and
                abs(a[1]-b[1])<(a[3]+b[3])/2+.004)

    def refresh(self,crew_visuals,crew_by_id,passengers,selected_id=None,hovered_id=None,cargo_counts=None):
        """Place full labels first; suppress compact labels that would overlap."""
        for cid in tuple(self.role_tags):
            if cid not in crew_visuals or self.role_tags[cid].piece is not crew_visuals[cid]:
                self.role_tags.pop(cid).destroy()
        for cid,piece in crew_visuals.items():
            if cid not in self.role_tags:
                self.role_tags[cid]=CrewTag(self,crew_by_id[cid],piece)
        cargo_counts=cargo_counts or {}
        placed=[]
        order=sorted(self.role_tags,key=lambda cid:(0 if cid==selected_id else 1 if cid==hovered_id else 2,cid))
        left=-window.aspect_ratio/2+.39
        right=window.aspect_ratio/2-.34
        for cid in order:
            tag=self.role_tags[cid]
            selected=cid==selected_id
            hovered=cid==hovered_id
            tag.root.enabled=False
            if not tag.piece.enabled or (cid in passengers and not selected):
                continue
            tag.configure("selected" if selected else "hover" if hovered else "compact",cargo_counts.get(cid,0))
            # Ursina's Entity.screen_position uses camera.lens, which can remain
            # the perspective lens while this board uses the orthographic lens.
            # Project through the actual rendering camera instead.
            render_camera=application.base.cam
            pos=Point2()
            if not render_camera.node().get_lens().project(render_camera.get_relative_point(tag.anchor,Point3(0,0,0)),pos):
                continue
            pos.x*=window.aspect_ratio/2
            pos.y*=.5
            # Avoid covering the HUD or status bar and avoid moving a distant tag
            # into view when its crew is off screen.
            if not (left<pos.x<right and -.35<pos.y<.47):
                continue
            x=min(right-tag.width/2,max(left+tag.width/2,pos.x))
            y=pos.y+.012+tag.height/2
            if cid in passengers:
                y+=.018
            if y+tag.height/2>.478 or y-tag.height/2<-.35:
                continue
            rect=(x,y,tag.width,tag.height)
            if any(self._overlap(rect,other) for other in placed):
                continue
            tag.root.position=(x,y,0)
            tag.root.enabled=True
            placed.append(rect)
