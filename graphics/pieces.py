"""Original tabletop-style rescue craft and color-coded crew tokens."""
from math import atan2, degrees
from ursina import Entity, Mesh, color
from graphics.geometry import prism, tone

SKIN = (240, 206, 168)
DARK = (32, 53, 65)
WHITE = (235, 242, 232)


def cube(parent, rgb, position, scale, rotation=(0,0,0)):
    return Entity(parent=parent,model='cube',position=position,scale=scale,
                  rotation=rotation,color=color.rgb32(*rgb))


def crew_piece(parent, crew):
    root = Entity(parent=parent, name=crew.id)
    rgb = crew.team.rgb
    Entity(parent=root,model=prism(DARK,.39,-.10,.03),position=(0,.10,0),
           double_sided=True)
    Entity(parent=root,model=prism(rgb,.35,-.06,.02),position=(0,.16,0),
           double_sided=True)
    # Large, simple shapes remain readable in an orthographic tabletop view.
    cube(root,DARK,(-.085,.23,0),(.12,.20,.17))
    cube(root,DARK,(.085,.23,0),(.12,.20,.17))
    cube(root,rgb,(0,.44,0),(.29,.29,.20))
    cube(root,rgb,(-.19,.43,0),(.085,.24,.12),(0,0,-15))
    cube(root,rgb,(.19,.43,0),(.085,.24,.12),(0,0,15))
    Entity(parent=root,model='sphere',position=(0,.66,0),scale=.21,
           color=color.rgb32(*SKIN))
    # Role identifiers are visual only at this milestone.
    if crew.role == "Scout":
        cube(root,WHITE,(0,.76,0),(.27,.065,.27))
        cube(root,DARK,(0,.73,-.14),(.23,.035,.12))
    elif crew.role == "Engineer":
        cube(root,(249,218,109),(0,.76,0),(.27,.09,.23))
        cube(root,DARK,(0,.46,.14),(.19,.21,.10))
    elif crew.role == "Medic":
        cube(root,WHITE,(0,.75,0),(.25,.07,.25))
        cube(root,WHITE,(0,.45,-.12),(.16,.16,.045))
        cube(root,(205,57,69),(0,.45,-.15),(.11,.035,.04))
        cube(root,(205,57,69),(0,.45,-.15),(.035,.11,.04))
    else:
        cube(root,WHITE,(0,.75,0),(.25,.065,.23))
        cube(root,WHITE,(0,.45,.15),(.23,.24,.12))
    return root


def hull_mesh(rgb, outline, bottom, top):
    """Faceted, pointed-bow boat using a polygonal hull."""
    vertices,colors=[],[]
    def triangle(a,b,c,shading):
        vertices.extend((a,b,c)); colors.extend((tone(rgb,shading),)*3)
    upper=[(x,top,z) for x,z in outline]
    lower=[(x*.79,bottom,z*.83) for x,z in outline]
    for i in range(len(outline)):
        j=(i+1)%len(outline)
        triangle((0,top,0),upper[j],upper[i],1)
        triangle(upper[i],upper[j],lower[j],.64+.08*(i%3))
        triangle(upper[i],lower[j],lower[i],.64+.08*(i%3))
    return Mesh(vertices=vertices,colors=colors,static=True)


def vessel_piece(parent, vessel):
    root=Entity(parent=parent,name=vessel.id)
    x,z=vessel.coord.world_xz()
    tx,tz=vessel.facing.world_xz()
    root.rotation_y=degrees(atan2(tx-x,tz-z))
    outline=[(-.28,-.47),(.28,-.47),(.30,.14),(0,.63),(-.30,.14)]
    Entity(parent=root,model=hull_mesh((229,119,50),outline,.035,.25),
           double_sided=True)
    Entity(parent=root,model=hull_mesh((246,239,214),
           [(a*.79,b*.78) for a,b in outline],.25,.29),double_sided=True)
    cube(root,DARK,(0,.34,-.14),(.37,.11,.10))
    cube(root,DARK,(0,.34,.13),(.37,.11,.10))
    cube(root,WHITE,(0,.39,-.37),(.17,.22,.16))
    return root
