"""Original miniature treasure pedestals and floating relic markers."""
from ursina import Entity, color
from graphics.pieces import cube
from graphics.geometry import selection_ring

ARTIFACT_TARGET=(255,244,178)
GOLD=(255,211,97)


def artifact_marker(parent,site):
    root=Entity(parent=parent,position=(-.48,.06,.32),name=site.artifact.id)
    rgb=site.artifact.kind.rgb
    # A gold pedestal plus a large faceted gemstone; distinct from supply crates.
    if site.floating:
        cube(root,(75,59,45),(0,.045,0),(.50,.10,.41))
        Entity(parent=root,model=selection_ring(.34,.06),position=(0,.018,0),
               double_sided=True,color=color.rgb32(*GOLD))
    else:
        cube(root,(53,51,48),(0,.065,0),(.46,.13,.39))
        cube(root,GOLD,(0,.15,0),(.39,.055,.33))
    cube(root,rgb,(0,.32,0),(.29,.29,.29),(0,45,45))
    cube(root,GOLD,(0,.46,0),(.13,.08,.13),(0,45,0))
    return root
