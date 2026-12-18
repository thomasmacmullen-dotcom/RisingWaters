"""Original low-poly hazard glyphs with no colliders."""
from math import atan2, cos, degrees, pi, sin
from ursina import Entity, Mesh, color
from graphics.geometry import selection_ring
from game.board import Hex
from game.ocean import EventKind

COLORS = {
    EventKind.CURRENT: (126, 239, 250),
    EventKind.STORM: (178, 193, 249),
    EventKind.DEBRIS: (255, 155, 103),
    EventKind.WHIRLPOOL: (102, 246, 222),
}
FORECAST_COLOR = (225, 190, 255)


def arrow_mesh():
    """A flat arrow pointing along local +Z."""
    v=[(-.06,0,-.23),(.06,0,-.23),(.06,0,.04),
       (-.06,0,-.23),(.06,0,.04),(-.06,0,.04),
       (-.16,0,.025),(.16,0,.025),(0,0,.25)]
    return Mesh(vertices=v,static=True)


def bolt_mesh():
    """An angular weather symbol in the horizontal plane."""
    v=[(-.12,0,.23),(.13,0,.23),(-.02,0,.02),
       (-.12,0,.23),(-.02,0,.02),(-.17,0,.02),
       (-.02,0,.04),(.17,0,.04),(-.12,0,-.25)]
    return Mesh(vertices=v,static=True)


def spiral_mesh():
    """A two-turn flat ribbon for the whirlpool center."""
    vertices=[]
    for i in range(44):
        a=i*4*pi/44;b=(i+1)*4*pi/44
        ra=.06+.34*i/44;rb=.06+.34*(i+1)/44
        def p(r,t):return (r*cos(t),0,r*sin(t))
        x,y,z,w=p(ra,a),p(ra+.055,a),p(rb+.055,b),p(rb,b)
        vertices.extend([x,y,z,x,z,w])
    return Mesh(vertices=vertices,static=True)


def direction_degrees(origin, target):
    x,z=origin.world_xz()
    tx,tz=target.world_xz()
    return degrees(atan2(tx-x,tz-z))


def event_mark(parent, event, coord, forecast=False):
    root=Entity(parent=parent,name=f"event_{event.kind.name}_{coord.q}_{coord.r}")
    rgb=FORECAST_COLOR if forecast else COLORS[event.kind]
    tint=color.rgb32(*rgb)
    Entity(parent=root,model=selection_ring(.70,.055),
           position=(0,.052,0),color=tint,double_sided=True)
    if forecast and event.kind not in (EventKind.CURRENT, EventKind.WHIRLPOOL):
        # A small central diamond and pale ring are distinct from live
        # hazard symbols and movement costs. Drift forecasts retain arrows.
        Entity(parent=root,model='cube',position=(0,.085,0),
               scale=(.18,.045,.18),rotation_y=45,color=tint)
        return root
    if event.kind is EventKind.CURRENT:
        dq,dr=event.direction
        angle=direction_degrees(coord,Hex(coord.q+dq,coord.r+dr))
        Entity(parent=root,model=arrow_mesh(),position=(.33,.08,-.14),
               rotation_y=angle,color=tint,double_sided=True)
    elif event.kind is EventKind.STORM:
        Entity(parent=root,model=bolt_mesh(),position=(.30,.075,-.15),
               color=tint,double_sided=True)
    elif event.kind is EventKind.DEBRIS:
        for angle in (45,-45):
            Entity(parent=root,model='cube',position=(.23,.09,-.18),
                   scale=(.62,.11,.11),rotation_y=angle,color=tint)
    elif event.kind is EventKind.WHIRLPOOL:
        if coord==event.center:
            Entity(parent=root,model=spiral_mesh(),position=(0,.082,0),
                   color=tint,double_sided=True)
        else:
            # Point in the general direction of the center.
            Entity(parent=root,model=arrow_mesh(),position=(.30,.08,-.15),
                   rotation_y=direction_degrees(coord,event.center),
                   color=tint,double_sided=True)
    return root
