"""Original low-poly tabletop marine miniatures, deliberately unlike the boats."""
from ursina import Entity, Mesh, color
from graphics.geometry import cone, selection_ring
from game.marine import CreatureKind

MARINE_COLORS = {
    CreatureKind.STALKER: (86,218,172),
    CreatureKind.LEVIATHAN: (189,124,239),
    CreatureKind.MANTA: (102,224,255),
}


def ellipsoid(parent, rgb, pos, scale, rotation=(0,0,0)):
    return Entity(parent=parent,model="sphere",position=pos,scale=scale,
                  rotation=rotation,color=color.rgb32(*rgb))


def fin(parent, rgb, points):
    return Entity(parent=parent,model=Mesh(vertices=points,triangles=[(0,1,2)],
                  static=True),color=color.rgb32(*rgb),double_sided=True)


def creature_piece(parent, creature):
    root=Entity(parent=parent,name=creature.id)
    rgb=MARINE_COLORS[creature.kind]
    Entity(parent=root,model=selection_ring(.69,.085),position=(0,.035,0),
           color=color.rgb32(*rgb),double_sided=True)
    if creature.kind is CreatureKind.STALKER:
        ellipsoid(root,(38,106,92),(0,.22,0),(.40,.29,.91))
        ellipsoid(root,rgb,(0,.235,.24),(.35,.24,.43))
        fin(root,(225,143,60),((0,.24,-.23),(0,.69,-.05),(0,.27,.32)))
        for side in (-1,1):
            fin(root,(55,165,132),((0,.17,.05),(side*.47,.14,-.20),(0,.16,-.30)))
            fin(root,rgb,((0,.24,-.38),(side*.29,.38,-.62),(0,.17,-.65)))
    elif creature.kind is CreatureKind.LEVIATHAN:
        for i,(x,z) in enumerate(((-.27,-.39),(-.08,-.15),(.16,.10),(.24,.39))):
            ellipsoid(root,(104+12*i,65+10*i,161+12*i),(x,.22+.07*i,z),(.43,.42,.42))
        ellipsoid(root,rgb,(.24,.50,.48),(.38,.34,.42))
        for x in (-.12,.12):
            Entity(parent=root,model=cone((232,196,251),.08,.24,4),
                   position=(.24+x,.61,.40),double_sided=True)
        fin(root,(155,108,223),((-.27,.19,-.35),(-.62,.32,-.60),(-.10,.15,-.56)))
    else:
        ellipsoid(root,(55,142,183),(0,.22,.03),(.35,.25,.71))
        for side in (-1,1):
            fin(root,rgb,((0,.32,.28),(side*.68,.35,-.09),(0,.12,-.36)))
            fin(root,(44,113,168),((0,.13,.28),(side*.68,.35,-.09),(0,.12,-.36)))
            fin(root,(184,245,255),((0,.32,.28),(side*.68,.35,-.09),(side*.30,.32,.08)))
        fin(root,(94,191,228),((-.045,.22,-.30),(.045,.22,-.30),(.04,.18,-.75)))
    return root
