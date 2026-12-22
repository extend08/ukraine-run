"""Breakaway stunt mannequin for the eight movie set facades. Coordinates in cm."""
from math import sin, cos, pi, sqrt
from pathlib import Path
from struct import pack

OUT = Path(__file__).resolve().parents[2]/"Unreal/UkraineRun/Content/DniproData/Models/Arcade/dummy.dmesh"
YELLOW, BLACK = (241, 160, 29), (26, 29, 28)


def surface(z1, z2, a, b, color, end=1.0):
    def vertex(i, high):
        angle = pi*i/8
        size = end if high else 1.0
        x, y = cos(angle), sin(angle)
        norm = sqrt((x/a)**2+(y/b)**2)
        return pack("<8f4B", a*size*x, b*size*y, z2 if high else z1, x/a/norm, y/b/norm, 0, 0, 0, *color, 255)
    return b''.join(vertex(i+j, high) for i in range(16)
                    for j, high in ((0,0),(0,1),(1,0),(1,0),(0,1),(1,1)))


def part(a, b, height, rings):
    points = [(0, .02, BLACK), (0.045, .7, BLACK), (.08, 1., YELLOW)] + rings
    points.extend([(.925, .8, YELLOW),(.98, .6, BLACK),(1, .02, BLACK)])
    buf = b''.join(surface((low-.5)*height,(high-.5)*height,a*w,b*w,c,s/w)
                   for (low,w,c),(high,s,_) in zip(points,points[1:]))
    return pack("<32sI", b"white", len(buf)//36) + buf


torso = part(13,19,68,[(.20,1.,BLACK),(.3,.87,YELLOW),(.67,1.12,BLACK),(.71,1.12,YELLOW)])
head = part(11,10,26,[(.47,1.,BLACK),(.61,1.,YELLOW)])
arm = part(5.8,5.6,68,[(.49,.94,BLACK),(.55,.85,YELLOW)])
leg = part(8.1,8,90,[(.15,.8,BLACK),(.2,.9,YELLOW),(.50,.84,BLACK),(.59,.93,YELLOW)])
OUT.write_bytes(pack("<4sI",b"DRN1",6)+torso+head+arm*2+leg*2)
