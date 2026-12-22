"""The bus stop «Їдальня №5» on prospekt Konstytutsii, across from music school No. 3.

Named by the user from memory; the shelter is a typical concrete one of the
seventies, as at the other stops along the avenue.
"""
from math import atan2
from random import Random
from shapely import Polygon
from .district import rect
from .yard import beam, frame

A, B = (486, 1419), (518, 1300)


def idalnia(g):
    t = (A[1] - 1344) / (A[1] - B[1])
    x, y = A[0] + (B[0] - A[0]) * t, 1344
    theta = atan2(B[1] - A[1], B[0] - A[0])
    f = frame(x, y, theta)  # u along the avenue, v towards the east kerb
    rng = Random(1955)

    def box(u, v, w, d, z0, z1, mat, top=None, block=True):
        p = rect(*f(u, v), w, d, theta)
        g.solid(p, z0, z1, mat, top)
        if block:
            g.solids.append(p)

    g.ground["dkpave"].append(Polygon(rect(*f(0, 8.2), 9, 4.6, theta)))
    g.obstacles.append(Polygon(rect(*f(0, 8.4), 10, 5.4, theta)))
    # Back and end walls of cast concrete, roof slab on top.
    box(0, 9.9, 5.2, .18, 0, 2.55, "dkcon", "dkcon")
    for u in (-2.5, 2.5):
        box(u, 9.15, .16, 1.5, 0, 2.55, "dkcon", "dkcon")
    box(0, 9.05, 5.9, 2.3, 2.55, 2.78, "dkcon", "dkfilth", False)
    g.wall("dkflaked", f(-2.55, 9.8), f(2.55, 9.8), .05, rng.uniform(.8, 1.4), 2, 1)
    g.wall("dkidal", f(-1.0, 7.89), f(1.0, 7.89), 2.57, 2.76)
    for k in range(3):
        g.wall("dkads" + str(k), f(-2.1 + k * 1.5, 9.79), f(-1.5 + k * 1.5, 9.79), 1.1, 1.9)
    # Bench of slats on steel legs.
    for u in (-1.7, 0, 1.7):
        box(u, 9.45, .07, .4, 0, .45, "dkmetal", block=False)
    for j in range(3):
        box(0, 9.3 + j * .13, 3.9, .09, .45, .5, "dkwood", block=False)
    # The stop sign on its own pole at the kerb.
    pole = f(3.6, 6.1)
    beam(g, "dkzinc", (*pole, 0), (*pole, 2.9), .035)
    g.wall("dkidal", f(3.15, 6.12), f(4.05, 6.12), 2.35, 2.62)
    g.wall("dkidal", f(4.05, 6.08), f(3.15, 6.08), 2.35, 2.62)
    g.wall("dkblue", f(3.3, 6.13), f(3.9, 6.13), 2.62, 3.05)
    g.solids.append(rect(*pole, .2, .2, theta))
    for k in range(5):
        g.trees.append((*f(rng.uniform(-4, 4), rng.uniform(10.6, 12)), rng.uniform(.6, 1.6), rng.choice((0, 4, 5))))
