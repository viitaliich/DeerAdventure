"""A boy and a girl sitting on the pier, backs to the camera, their feet down in the water.

    python3 Tools/map_art/pier_couple.py --mock DIR     # mockup pictures only
    python3 Tools/map_art/pier_couple.py                # textures, and the nodes if the level lacks them

Next to the girl: an iced matcha and a bouquet of lilies; next to the boy: a coffee.
They sit in the middle of the pier's leftmost seat, at its water edge. Places come
from the pier's own geometry in pond.py, so they line up with map_pier as long as
the Pier node stays where pond.py put it. In the level they are one group,
Lake/Couple, to move in Xcode as a whole; once it is there, reruns only redraw
the textures.
"""
import argparse
import math
import os

import numpy as np
from PIL import Image

import paint
import pond
from paint import Canvas, rgb, mix, polygon, ellipse, circles, stroke

HERE = os.path.dirname(os.path.abspath(__file__))
TEX_DIR = pond.TEX_DIR
LEVEL = os.path.normpath(os.path.join(HERE, "..", "..", "DeerAdventure", "GameV2", "Scenes", "Levels", "LakeLevel.sks"))
PPT = 6                      # texture pixels per point

INK = rgb("#3a2a22")
SKIN, SKIN_DARK = rgb("#f2c8a6"), rgb("#d39a78")
SHADOW = rgb("#2e2216")

# MARK: - Drawing helpers (points, y down, inside a canvas of w x h points)

class Art:
    def __init__(self, w, h):
        self.c = Canvas(int(w * PPT), int(h * PPT))

    @staticmethod
    def P(pts):
        return [(x * PPT, y * PPT) for x, y in pts]

    def blob(self, pts, n=8):
        return polygon(self.P(pond.smooth(pts, n).tolist()))

    def poly(self, pts):
        return polygon(self.P(pts))

    def oval(self, cx, cy, rx, ry, angle=0.0):
        return ellipse(cx * PPT, cy * PPT, rx * PPT, ry * PPT, angle)

    def line(self, pts, widths):
        return stroke(self.P(pts), [w * PPT for w in widths])

    def dots(self, cs):
        return circles([(x * PPT, y * PPT, r * PPT) for x, y, r in cs])

    def shape(self, patch, color, ink=INK, ow=0.28, light=(-0.55, -0.85), lit=0.18, shade=0.28, center=None, radius=None):
        """Outlined, softly shaded fill."""
        if ink is not None:
            self.c.outline(patch, ink, ow * PPT)
        if center is not None:
            center = (center[0] * PPT, center[1] * PPT)
        self.c.fill_shaded(patch, color, light=light, lit=lit, shade=shade, center=center,
                           radius=radius and radius * PPT)

    def fill(self, patch, color, alpha=1.0):
        self.c.fill(patch, color, alpha)

    def shadow(self, cx, cy, rx, ry, alpha=0.35, soft=0.8):
        self.c.fill(self.oval(cx, cy, rx, ry).blurred(soft * PPT * paint.SS), SHADOW, alpha)

    def image(self):
        return self.c.image()


# MARK: - People (base of the hips at (W / 2, BASE))

PW, PH, BASE = 26, 34, 31


def girl(lean=1):
    """Long chestnut hair, a yellow sundress; her head leans a little toward the boy (1: to our right)."""
    a, x = Art(PW, PH), PW / 2
    a.shadow(x + 1.2, BASE - 0.6, 10.5, 2.6, 0.38)
    dress, dress_dark = rgb("#f5d466"), rgb("#d7ab3c")
    hair, hair_dark, hair_lit = rgb("#7b4127"), rgb("#4c2414"), rgb("#a9643a")
    # skirt spread on the boards
    skirt = a.blob([(x - 8.6, BASE - 1.2), (x - 6.4, BASE + 0.5), (x, BASE + 0.9), (x + 6.6, BASE + 0.5),
                    (x + 8.8, BASE - 1.1), (x + 7.0, BASE - 4.8), (x + 4.4, BASE - 8.4), (x - 4.4, BASE - 8.4),
                    (x - 6.8, BASE - 4.8)])
    a.shape(skirt, dress, center=(x - 3, BASE - 6), radius=10)
    for k in (-4.2, -1.4, 1.6, 4.4):                                     # folds
        a.fill(a.line([(x + k * 0.8, BASE - 7.6), (x + k * 1.25, BASE - 0.4)], [0.35, 0.6]), dress_dark, 0.55)
    # bodice
    body = a.blob([(x - 4.3, BASE - 8.6), (x - 4.9, BASE - 12.5), (x - 5.4, BASE - 16.2), (x - 4.6, BASE - 18.2),
                   (x + 4.6, BASE - 18.2), (x + 5.4, BASE - 16.2), (x + 4.9, BASE - 12.5), (x + 4.3, BASE - 8.6)], 6)
    a.shape(body, dress, center=(x - 2.5, BASE - 15), radius=8)
    a.fill(a.line([(x - 4.2, BASE - 9.0), (x + 4.2, BASE - 9.0)], [0.45, 0.45]), dress_dark, 0.8)   # waist seam
    # bare shoulders with thin straps
    back = a.blob([(x - 4.7, BASE - 17.6), (x - 6.3, BASE - 19.2), (x - 4.8, BASE - 20.7), (x - 1.6, BASE - 21.3),
                   (x + 1.6, BASE - 21.3), (x + 4.8, BASE - 20.7), (x + 6.3, BASE - 19.2), (x + 4.7, BASE - 17.6)], 6)
    a.shape(back, SKIN, center=(x - 3, BASE - 21), radius=7, shade=0.22)
    for s in (-1, 1):
        a.fill(a.line([(x + s * 3.4, BASE - 18.0), (x + s * 3.0, BASE - 21.0)], [0.55, 0.5]), dress_dark)
    # arms at her sides, hands in her lap
    for s in (-1, 1):
        arm = a.line([(x + s * 5.6, BASE - 19.4), (x + s * 6.5, BASE - 15.5), (x + s * 6.2, BASE - 11.4),
                      (x + s * 4.9, BASE - 9.6)], [2.5, 2.3, 2.1, 1.8])
        a.shape(arm, SKIN, center=(x + s * 5.2 - 1.5, BASE - 17), radius=6, shade=0.25)
    # neck and head, tilted toward the boy
    tilt = 0.17 * lean
    hx, hy = x + 0.9 * lean, BASE - 25.4
    a.shape(a.oval(x + 0.3 * lean, BASE - 21.6, 1.5, 1.6), SKIN)
    a.shape(a.oval(hx, hy, 4.3, 4.7, tilt), hair, ink=INK)
    # long hair down her back, wavy ends
    locks = [(hx - 4.6, hy - 0.4), (hx - 4.5, hy + 3.4), (x - 4.6, BASE - 17.8), (x - 4.8, BASE - 14.6),
             (x - 3.6, BASE - 12.4), (x - 2.0, BASE - 13.2), (x - 0.4, BASE - 11.8), (x + 1.4, BASE - 12.9),
             (x + 3.0, BASE - 12.0), (x + 4.1, BASE - 14.2), (x + 3.9, BASE - 17.6), (hx + 4.4, hy + 3.6),
             (hx + 4.2, hy - 1.0), (hx + 2.8, hy - 4.0), (hx, hy - 4.9), (hx - 3.0, hy - 3.8)]
    mane = a.blob(locks, 7)
    a.shape(mane, hair, center=(hx - 2.0, hy - 2.5), radius=12, lit=0.22, shade=0.38)
    for k in range(9):                                                   # a few soft strands
        t = (k + 0.5) / 9
        x0 = hx - 3.2 + t * 6.4
        x1 = x - 3.4 + t * 6.8
        y1 = BASE - 13.4 - abs(math.sin(k * 2.3)) * 0.8
        a.fill(a.line([(x0, hy - 2.6 + abs(t - 0.5) * 2.2), (x0 + (x1 - x0) * 0.35, hy + 3.0), (x1, y1)],
                      [0.12, 0.22, 0.1]), hair_dark, 0.45)
    for k in range(4):                                                   # sheen
        t = (k + 0.5) / 4
        x0 = hx - 2.8 + t * 4.4
        a.fill(a.line([(x0, hy - 3.4), (x0 - 0.3, hy - 0.6), (x0 - 0.8 + t * 0.6, hy + 4.5)], [0.15, 0.4, 0.1]),
               hair_lit, 0.45)
    a.fill(a.line([(hx - 2.6, hy - 2.8), (hx - 0.4, hy - 3.9), (hx + 1.6, hy - 3.6)], [0.4, 0.8, 0.3]), hair_lit, 0.6)
    # a white flower clip in her hair
    fx, fy = hx - 2.4 * lean, hy - 1.2
    for k in range(5):
        ang = k / 5 * 2 * math.pi
        a.shape(a.oval(fx + math.cos(ang) * 0.8, fy + math.sin(ang) * 0.8, 0.7, 0.7), rgb("#fffdf6"), ow=0.16)
    a.fill(a.dots([(fx, fy, 0.45)]), rgb("#f2b630"))
    return a.image()


def boy(p=1):
    """Short dark hair, a light blue T-shirt and beige trousers. He leans on the hand on side `p`
    (1: his right, which is our right too, as we see his back), next to the coffee."""
    a, x = Art(PW, PH), PW / 2
    q = -p
    a.shadow(x + 0.6, BASE - 0.4, 11.5, 2.8, 0.38)
    shirt, shirt_dark = rgb("#86b4dd"), rgb("#5d88b6")
    pants = rgb("#cdb68c")
    hair, hair_lit = rgb("#3a2a21"), rgb("#6a4e3c")
    # the arm propped on the boards behind him
    arm = a.line([(x + p * 6.6, BASE - 19.0), (x + p * 8.6, BASE - 12.0), (x + p * 9.8, BASE - 4.2),
                  (x + p * 10.2, BASE - 0.6)], [2.9, 2.5, 2.2, 2.0])
    a.shape(arm, SKIN, center=(x + p * 10 - 1.5, BASE - 14), radius=10, shade=0.24)
    hand = a.blob([(x + p * 11.3, BASE - 1.4), (x + p * 9.1, BASE - 1.4), (x + p * 8.8, BASE + 0.2),
                   (x + p * 9.6, BASE + 1.1), (x + p * 11.0, BASE + 1.0), (x + p * 11.7, BASE - 0.2)], 4)   # flat on the boards
    a.shape(hand, SKIN, ow=0.22)
    for k in (10.6, 10.0, 9.4):
        a.fill(a.line([(x + p * k, BASE + 0.1), (x + p * (k + 0.1), BASE + 0.9)], [0.12, 0.12]), SKIN_DARK, 0.9)
    # trousers on the boards
    seat = a.blob([(x - 7.6, BASE - 1.0), (x - 6.0, BASE + 0.6), (x, BASE + 0.9), (x + 6.0, BASE + 0.6),
                   (x + 7.6, BASE - 1.0), (x + 6.4, BASE - 5.6), (x - 6.4, BASE - 5.6)], 6)
    a.shape(seat, pants, center=(x - 3, BASE - 4), radius=9)
    a.fill(a.line([(x, BASE - 5.2), (x + 0.1, BASE - 0.4)], [0.3, 0.3]), mix(pants, INK, 0.4), 0.6)
    # T-shirt, creased toward the arm he leans on
    tee = a.blob([(x - 6.6, BASE - 4.6), (x - 6.8, BASE - 10.5), (x - 7.4, BASE - 16.8), (x - 7.2, BASE - 19.6),
                  (x - 4.2, BASE - 21.0), (x + 4.2, BASE - 21.0), (x + 7.2, BASE - 19.6), (x + 7.4, BASE - 16.8),
                  (x + 6.8, BASE - 10.5), (x + 6.6, BASE - 4.6)], 6)
    a.shape(tee, shirt, center=(x - 3.5, BASE - 17), radius=10)
    a.fill(a.line([(x + p * 5.4, BASE - 6.0), (x + p * 4.6, BASE - 9.5), (x + p * 1.0, BASE - 12.0)], [0.3, 0.4, 0.2]),
           shirt_dark, 0.55)
    a.fill(a.line([(x - p * 1.5, BASE - 8.0), (x - p * 4.4, BASE - 13.5)], [0.2, 0.4]), shirt_dark, 0.5)
    a.fill(a.line([(x - 6.5, BASE - 5.0), (x + 6.5, BASE - 5.0)], [0.4, 0.4]), shirt_dark, 0.8)       # hem
    a.shape(a.blob([(x + p * 4.8, BASE - 20.8), (x + p * 8.2, BASE - 19.4), (x + p * 9.0, BASE - 15.6),
                    (x + p * 6.6, BASE - 15.2), (x + p * 6.0, BASE - 18.0)], 5), shirt,
            center=(x + p * 7.5 - 1, BASE - 19), radius=4)                                  # sleeve
    # the other arm, hanging toward the girl
    arm = a.line([(x + q * 7.0, BASE - 16.5), (x + q * 8.0, BASE - 11.5), (x + q * 7.6, BASE - 7.2),
                  (x + q * 6.2, BASE - 5.6)], [2.5, 2.3, 2.1, 1.8])
    a.shape(arm, SKIN, center=(x + q * 5 - 1, BASE - 15), radius=6, shade=0.25)
    a.shape(a.blob([(x + q * 4.8, BASE - 20.8), (x + q * 8.2, BASE - 19.4), (x + q * 8.7, BASE - 15.6),
                    (x + q * 6.4, BASE - 15.2), (x + q * 6.0, BASE - 18.0)], 5), shirt,
            center=(x + q * 5 - 1, BASE - 20), radius=4)                                    # sleeve
    # neck, ears, head
    hx, hy = x - 0.2, BASE - 25.6
    a.shape(a.oval(x - 0.1, BASE - 21.6, 1.9, 1.5), SKIN, shade=0.3)
    for s in (-1, 1):
        a.shape(a.oval(hx + s * 4.3, hy + 0.4, 0.9, 1.4, s * 0.2), SKIN, ow=0.2)
    head = a.oval(hx, hy, 4.4, 4.8)
    a.shape(head, SKIN)
    cut = a.blob([(hx - 4.5, hy + 1.6), (hx - 4.7, hy - 1.4), (hx - 3.4, hy - 4.2), (hx, hy - 5.2),
                  (hx + 3.4, hy - 4.2), (hx + 4.7, hy - 1.4), (hx + 4.5, hy + 1.6), (hx + 2.6, hy + 3.2),
                  (hx + 1.0, hy + 4.2), (hx - 1.0, hy + 4.2), (hx - 2.6, hy + 3.2)], 6)
    a.shape(cut, hair, center=(hx - 2, hy - 3), radius=7, lit=0.35, shade=0.3)
    for k in range(7):                                                   # short tufts
        t = (k + 0.5) / 7
        tx = hx - 3.6 + t * 7.2
        ty = hy - 3.0 + abs(t - 0.5) * 3.0 + (k % 2) * 1.6
        a.fill(a.line([(tx - 0.5, ty), (tx + 0.3, ty + 1.4), (tx + 0.1, ty + 2.2)], [0.12, 0.3, 0.1]), INK, 0.35)
    a.fill(a.line([(hx - 2.8, hy - 3.2), (hx - 0.6, hy - 4.3), (hx + 1.4, hy - 4.0)], [0.4, 0.9, 0.3]), hair_lit, 0.55)
    a.fill(a.line([(hx - 2.4, hy + 3.0), (hx, hy + 3.8), (hx + 2.4, hy + 3.0)], [0.2, 0.3, 0.2]), INK, 0.4)   # nape
    return a.image()


# MARK: - Things next to them (base at the bottom centre)

def matcha():
    """An iced matcha latte in a clear cup: green on top of milk, a green straw."""
    w, h = 7, 11
    a, x, b = Art(w, h), w / 2, h - 1.2
    a.shadow(x + 0.6, b - 0.1, 2.6, 0.8, 0.35, 0.4)
    cup = a.poly([(x - 2.05, b - 6.0), (x + 2.05, b - 6.0), (x + 1.55, b), (x - 1.55, b)])
    a.c.outline(cup, rgb("#6f7f7c"), 0.22 * PPT)
    a.fill(cup, rgb("#eef6ef"))
    milk = a.poly([(x - 1.85, b - 2.8), (x + 1.85, b - 2.8), (x + 1.5, b - 0.2), (x - 1.5, b - 0.2)])
    a.fill(milk, rgb("#f6f3e2"))
    green = a.poly([(x - 1.95, b - 5.5), (x + 1.95, b - 5.5), (x + 1.85, b - 2.8), (x - 1.85, b - 2.8)])
    a.c.fill_shaded(green, rgb("#8dbb4a"), light=(-1, 0), lit=0.15, shade=0.2)
    a.fill(a.line([(x - 1.8, b - 2.8), (x - 0.6, b - 3.3), (x + 0.6, b - 2.6), (x + 1.8, b - 3.1)], [0.5] * 4),
           rgb("#c3dc93"), 0.9)                                          # where the milk swirls into it
    a.fill(a.line([(x - 1.2, b - 5.4), (x - 0.9, b - 0.6)], [0.35, 0.25]), rgb("#ffffff"), 0.6)   # gloss
    lid = a.oval(x, b - 6.0, 2.2, 0.75)
    a.shape(lid, rgb("#f4f8f5"), ink=rgb("#6f7f7c"), ow=0.2, lit=0.0, shade=0.1)
    a.shape(a.line([(x + 0.4, b - 6.2), (x + 1.0, b - 9.0)], [0.55, 0.55]), rgb("#3f8a4a"), ink=rgb("#24502b"), ow=0.15)
    return a.image()


def coffee():
    """A takeaway coffee: white paper cup, kraft sleeve, dark lid."""
    w, h = 7, 10
    a, x, b = Art(w, h), w / 2, h - 1.2
    a.shadow(x + 0.6, b - 0.1, 2.6, 0.8, 0.35, 0.4)
    cup = a.poly([(x - 2.0, b - 6.1), (x + 2.0, b - 6.1), (x + 1.5, b), (x - 1.5, b)])
    a.shape(cup, rgb("#fbfaf6"), ink=rgb("#5a514a"), ow=0.22, light=(-1, 0), lit=0.0, shade=0.15)
    sleeve = a.poly([(x - 1.9, b - 4.6), (x + 1.9, b - 4.6), (x + 1.7, b - 2.0), (x - 1.7, b - 2.0)])
    a.c.fill_shaded(sleeve, rgb("#b78a55"), light=(-1, 0), lit=0.12, shade=0.25)
    a.fill(a.dots([(x - 0.2, b - 3.3, 0.55)]), rgb("#7a5432"), 0.8)      # a little print on the sleeve
    lid = a.blob([(x - 2.25, b - 6.0), (x - 2.1, b - 6.8), (x - 1.2, b - 7.4), (x + 1.2, b - 7.4), (x + 2.1, b - 6.8),
                  (x + 2.25, b - 6.0), (x, b - 5.6)], 5)
    a.shape(lid, rgb("#3b302b"), ink=rgb("#1f1814"), ow=0.18, lit=0.45, shade=0.1)
    a.fill(a.oval(x - 0.7, b - 7.0, 0.45, 0.2), rgb("#120c09"))          # sip hole
    return a.image()


def lilies():
    """A bouquet of white lilies lying on the boards, blooms to the left, in pink paper with a ribbon."""
    w, h = 22, 12
    a = Art(w, h)
    sq = 0.78                                                           # flat on the boards: depth is shortened
    cy = h / 2 + 0.6

    def Y(y):
        return cy + (y - cy) * sq

    a.shadow(w / 2 + 0.8, cy + 1.2, 9.5, 2.8, 0.3, 0.7)
    leaf = rgb("#4f8f37")
    # stems
    for k, dy in enumerate((-1.6, -0.8, 0.0, 0.8, 1.5)):
        a.shape(a.line([(6.5, Y(cy + dy * 1.4)), (13.0, Y(cy + dy * 0.5)), (20.5, Y(cy + dy * 0.4))], [0.5, 0.5, 0.45]),
                rgb("#5c9a3c"), ink=rgb("#2f5520"), ow=0.12)
    # leaves
    for (x0, y0, x1, y1) in ((8, cy - 1.2, 3.5, cy - 4.0), (9, cy + 1.0, 4.5, cy + 4.2), (11, cy - 0.4, 6.5, cy + 2.2)):
        mx, my = (x0 + x1) / 2, (y0 + y1) / 2
        nx, ny = -(y1 - y0), (x1 - x0)
        ln = math.hypot(nx, ny)
        nx, ny = nx / ln * 0.9, ny / ln * 0.9
        a.shape(a.blob([(x0, Y(y0)), (mx + nx, Y(my + ny)), (x1, Y(y1)), (mx - nx, Y(my - ny))], 5), leaf,
                ink=rgb("#2f5520"), ow=0.14)
    # paper cone around the stems and a ribbon
    paper = rgb("#f4c6cf")
    cone = a.blob([(9.8, Y(cy - 3.4)), (15.2, Y(cy - 1.3)), (17.2, Y(cy - 0.6)), (17.2, Y(cy + 0.7)), (15.2, Y(cy + 1.5)),
                   (9.8, Y(cy + 3.6)), (10.6, Y(cy))], 5)
    a.shape(cone, paper, ink=rgb("#9b6a72"), ow=0.2, lit=0.2, shade=0.2)
    a.fill(a.line([(10.4, Y(cy - 2.6)), (15.0, Y(cy - 0.9))], [0.25, 0.2]), rgb("#ffffff"), 0.6)
    a.shape(a.line([(15.4, Y(cy - 1.4)), (15.6, Y(cy + 1.6))], [0.75, 0.75]), rgb("#d9546f"), ink=rgb("#7a2a3a"), ow=0.12)
    for end in ((17.6, cy + 2.8), (16.4, cy + 3.3)):
        a.shape(a.line([(15.6, Y(cy + 0.6)), (end[0], Y(end[1]))], [0.5, 0.35]), rgb("#d9546f"), ink=rgb("#7a2a3a"), ow=0.1)
    # buds
    for bx, by, ang in ((2.2, cy - 3.4, 0.5), (3.4, cy + 3.6, -0.4)):
        a.shape(a.oval(bx, Y(by), 2.0, 0.75, ang), rgb("#e9f0d6"), ink=rgb("#7d8a5a"), ow=0.14)
    # open blooms: six pointed petals, a greenish throat and orange stamens
    for bx, by, r, rot in ((8.8, cy - 2.8, 3.4, 0.4), (4.6, cy - 0.6, 4.1, 0.2), (8.2, cy + 2.4, 3.7, 0.9)):
        petals = []
        for k in range(6):
            ang = rot + k * math.pi / 3
            rr = r * (1.0 if k % 2 == 0 else 0.88)
            ca, sa = math.cos(ang), math.sin(ang)
            wid = 0.95 if k % 2 == 0 else 0.75
            tip = (bx + ca * rr, by + sa * rr)
            l = (bx + ca * rr * 0.45 - sa * wid, by + sa * rr * 0.45 + ca * wid)
            rt = (bx + ca * rr * 0.45 + sa * wid, by + sa * rr * 0.45 - ca * wid)
            petals.append((k, [(bx, Y(by)), (l[0], Y(l[1])), (tip[0], Y(tip[1])), (rt[0], Y(rt[1]))]))
        for k, pts in sorted(petals, key=lambda p: p[0] % 2, reverse=True):
            pt = a.blob(pts, 4)
            a.shape(pt, rgb("#fffdf7"), ink=rgb("#9a9584"), ow=0.16, lit=0.0, shade=0.12,
                    center=(bx - 0.8, Y(by) - 0.6), radius=r)
            mid = pts[2]
            a.fill(a.line([(bx, Y(by)), ((bx + mid[0]) / 2, (Y(by) + mid[1]) / 2)], [0.45, 0.15]), rgb("#f2b8c6"), 0.7)
        a.fill(a.dots([(bx, Y(by), 0.6)]), rgb("#b8d47a"))
        for k in range(6):
            ang = rot + 0.5 + k * math.pi / 3
            sx, sy = bx + math.cos(ang) * 1.3, by + math.sin(ang) * 1.3
            a.fill(a.line([(bx, Y(by)), (sx, Y(sy))], [0.1, 0.1]), rgb("#c8d89a"), 0.9)
            a.fill(a.oval(sx, Y(sy), 0.34, 0.2, ang), rgb("#b4521e"))
    return a.image()


# MARK: - Layout

SEAT = pond.RIM + 4          # top of the seats built into the pier's rim


def on_pier(u, v, h=pond.RIM):
    """Map point of the pier's surface at (u along it, v from the water edge)."""
    x, y = pond.pier(u, v, h)
    return pond.BOX[0] + x / pond.OUT, pond.BOX[3] - y / pond.OUT


def layout():
    """(name, texture, image, centre, size pt, z, custom class) of every node."""
    items = []

    def put(name, tex, im, base, base_off, z, cls=None):
        w, h = im.width / PPT, im.height / PPT
        cx, cy = base[0], base[1] + h / 2 - base_off
        items.append((name, tex, im, (round(cx, 1), round(cy, 1)), (round(w, 2), round(h, 2)), z, cls))

    # In the middle of the leftmost seat (u .07 - .30): the matcha and, in front of it, the lilies on
    # the girl's side, the coffee on the boy's.
    girl_at, boy_at = on_pier(.1525, .12, SEAT), on_pier(.2175, .12, SEAT)
    put("Matcha", "map_couple_matcha", matcha(), on_pier(.107, .09, SEAT), 1.2, -78)
    bouquet = lilies()
    bouquet = bouquet.resize((round(bouquet.width * .75), round(bouquet.height * .75)), Image.LANCZOS)
    put("Lilies", "map_couple_lilies", bouquet, on_pier(.097, .215, SEAT), bouquet.height / PPT / 2, -78)
    put("Coffee", "map_couple_coffee", coffee(), on_pier(.281, .1, SEAT), 1.2, -78)
    put("Girl", "map_couple_girl", girl(), girl_at, PH - BASE, 0, "DepthSortedNode")
    put("Boy", "map_couple_boy", boy(), boy_at, PH - BASE, 0, "DepthSortedNode")
    return items


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--mock", help="only write mockup pictures to this directory")
    args = ap.parse_args()
    items = layout()
    if args.mock:
        import level_preview as lp
        os.makedirs(args.mock, exist_ok=True)
        extra = []
        for name, tex, im, (x, y), (w, h), z, cls in items:
            if cls == "DepthSortedNode":
                z = lp.ground_z(y - h / 2 + h * 0.03)        # as DepthSortedNode does
            extra.append(lp.Sprite(tex, x, y, w, h, z, image=im))
        cx = sum(x for name, _, _, (x, _), _, _, _ in items if name in ("Girl", "Boy")) / 2
        lp.render(os.path.join(args.mock, "pier_couple_zoom.png"), 6, (cx - 60, -330, cx + 70, -250), extra)
        # the player deer on the pier, for scale (48 pt, feet 0.42 of its height below the centre)
        dx, dy = on_pier(.55, .72, pond.FLOOR)
        deer = lp.Sprite("deer_idle_side_00", dx, dy + 48 * .42, 48, 48, lp.ground_z(dy), flip_x=True)
        lp.render(os.path.join(args.mock, "pier_couple_near.png"), 2.5, (-760, -480, -100, -120), extra + [deer])
        lp.render(os.path.join(args.mock, "map_with_pier_couple.png"), 1, (-1500, -1000, 1500, 1000), extra)
        return
    for _, tex, im, _, _, _, _ in items:
        im.save(os.path.join(TEX_DIR, tex + ".png"), optimize=True)
    add_to_level(items)


def add_to_level(items):
    """Puts the nodes into the Lake group of LakeLevel.sks as one "Couple" group, unless it is there already:
    then only the textures change, and the places set in Xcode stay."""
    import sks
    level = sks.LevelPatch(LEVEL)
    lake = level.child(None, "Lake")
    if level.child(lake, "Couple") is not None:
        print("LakeLevel.sks already has Lake/Couple: kept as it is, textures updated")
        return
    people = [pos for name, _, _, pos, _, _, _ in items if name in ("Girl", "Boy")]
    ox, oy = round(sum(x for x, _ in people) / 2, 1), round(sum(y for _, y in people) / 2, 1)
    kids = [sks.Sprite(name, tex, (round(x - ox, 1), round(y - oy, 1)), size, im.size, z=z, custom_class=cls)
            for name, tex, im, (x, y), size, z, cls in items]
    level.add(lake, sks.Group("Couple", kids, pos=(ox, oy)))
    level.save()
    print("LakeLevel.sks: added Lake/Couple at (%s, %s): %s" % (ox, oy, ", ".join(k.name for k in kids)))

if __name__ == "__main__":
    main()
