"""Original procedurally modeled terrain, with per-face palette shading."""
from math import cos, sin, pi
from ursina import Mesh, color

def tone(rgb, factor):
    return color.rgb32(*(max(0, min(255, round(c * factor))) for c in rgb))


def ring_points(radius, y, sides=6, start=pi/6):
    return [(radius*cos(start + i*2*pi/sides), y,
             radius*sin(start + i*2*pi/sides)) for i in range(sides)]


def prism(rgb, radius=.96, bottom=-.35, bevel=.055, sides=6):
    """Vertex-colored, bevelled prism with a flat top at y=0."""
    top = ring_points(radius - bevel, 0, sides)
    edge = ring_points(radius, -bevel, sides)
    base = ring_points(radius, bottom, sides)
    vertices, colors = [], []
    def face(a,b,c,shade):
        vertices.extend([a,b,c])
        colors.extend([tone(rgb, shade)]*3)
    for i in range(sides):
        j = (i+1) % sides
        # Double-sided rendering is also used to avoid platform-specific culling.
        face((0,0,0), top[j], top[i], 1.0)
        face(top[i], top[j], edge[j], .88)
        face(top[i], edge[j], edge[i], .88)
        shade = .47 + .20*(1+cos(i*2*pi/sides + .8))/2
        face(edge[i], edge[j], base[j], shade)
        face(edge[i], base[j], base[i], shade)
    return Mesh(vertices=vertices, colors=colors, static=True)


def cone(rgb, radius=.2, height=.5, sides=5):
    """Low-poly decorative tree canopy or rock."""
    points = ring_points(radius, 0, sides)
    verts, cols = [], []
    for i in range(sides):
        verts.extend([points[i], points[(i+1)%sides], (0,height,0)])
        cols.extend([tone(rgb,.68+.32*(1+cos(i*2*pi/sides))/2)]*3)
    return Mesh(vertices=verts, colors=cols, static=True)


def selection_ring(radius=.98, width=.07):
    outer = ring_points(radius,0)
    inner = ring_points(radius-width,0)
    v = []
    for i in range(6):
        j=(i+1)%6
        v.extend([outer[i],outer[j],inner[j],outer[i],inner[j],inner[i]])
    return Mesh(vertices=v, static=True)
