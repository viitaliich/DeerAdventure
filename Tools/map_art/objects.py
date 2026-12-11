"""Front-view map objects: trees, bushes, reeds and props, in a cartoon style
with dark outlines and soft top-left lighting.

Trees follow the layout of the existing Tree.sks art so TreeNode's default
physics insets fit: trunk centred at 45 % of the width, standing on ~88 % of
the height, crown above ~60 %. Each tree returns (whole tree, crown only); the
crown image only holds what is drawn in front of the trunk, so overlaying it
never changes how the tree looks.
"""
import math

import numpy as np

import paint
from paint import Canvas, rgb, mix, circles, ellipse, polygon, stroke

OUTLINE_LEAF = rgb("#284a19")
OUTLINE_WOOD = rgb("#3a2312")
BARK = rgb("#8b5a31")


# MARK: - Building blocks

def ground_shadow(c, cx, cy, rx, ry, alpha=0.3):
    c.fill(ellipse(cx, cy, rx, ry).blurred(3 * paint.SS), rgb("#1d3510"), alpha)


def trunk(c, bx, by, top_y, width, rng, bark=BARK, branches=4, roots=3, lean=0.0, spread=1.0):
    """Trunk with roots on the ground and branches forking up into the crown."""
    hgt = by - top_y
    n = 8
    main = [(bx + lean * hgt * u + math.sin(u * 2.6 + 0.5) * width * 0.2, by - hgt * u) for u in np.linspace(0, 1, n + 1)]
    widths = [width * (1.0 - 0.5 * u) for u in np.linspace(0, 1, n + 1)]
    shape = stroke(main, widths)
    for k in range(roots):
        side = [-1, 1, -0.4, 0.5][k % 4]
        ln = width * rng.uniform(0.7, 1.1)
        p = [(bx + side * width * 0.2, by - width * 0.35), (bx + side * (width * 0.45 + ln * 0.5), by - 2),
             (bx + side * (width * 0.45 + ln), by + 1.5)]
        shape = shape.union(stroke(p, [width * 0.45, width * 0.25, width * 0.08]))
    tips = []
    for k in range(branches):
        u0 = rng.uniform(0.55, 0.9)
        sx, sy = main[int(u0 * n)]
        side = [-1, 1, -1, 1, 0.3][k % 5]
        ln = hgt * rng.uniform(0.45, 0.7) * spread
        ang = -math.pi / 2 + side * rng.uniform(0.5, 0.95)
        pts = [(sx + math.cos(ang) * ln * u + side * 6 * math.sin(u * 2.4), sy + math.sin(ang) * ln * u * (1 - 0.15 * u))
               for u in np.linspace(0, 1, 6)]
        shape = shape.union(stroke(pts, [width * 0.42 * (1 - 0.75 * u) for u in np.linspace(0, 1, 6)]))
        mx, my = pts[3]
        ang2 = ang - side * rng.uniform(0.3, 0.6)
        sub = [(mx + math.cos(ang2) * ln * 0.45 * u, my + math.sin(ang2) * ln * 0.45 * u) for u in np.linspace(0, 1, 4)]
        shape = shape.union(stroke(sub, [width * 0.18 * (1 - 0.6 * u) for u in np.linspace(0, 1, 4)]))
        tips.append(pts[-1])
    c.outline(shape, OUTLINE_WOOD, 2.0)
    c.fill_shaded(shape, bark, light=(-1, -0.2), center=(bx, by - hgt / 2), radius=width * 1.1, lit=0.3, shade=0.4)
    for _ in range(int(hgt / 5)):          # bark grooves
        x = bx + rng.normal(0, width * 0.16)
        y = rng.uniform(top_y + hgt * 0.15, by - 3)
        ln = rng.uniform(5, 12)
        c.fill(stroke([(x, y), (x + rng.normal(0, 1), y - ln)], [1.3, 0.5]).times(shape), bark * 0.6, 0.75)
    light_edge = stroke([(bx - width * 0.28, by - width * 0.4), (bx - width * 0.2 + lean * hgt * 0.6, by - hgt * 0.6)],
                        [width * 0.16, width * 0.06])
    c.fill(light_edge.times(shape), np.clip(bark * 1.35, 0, 1), 0.45)
    return shape, tips


def clump(c, x, y, rc, col, dark, light, rng, outline=OUTLINE_LEAF, ow=1.3, light_dir=(-0.55, -0.85)):
    """A cauliflower-like leaf clump: a scalloped blob with rippled highlights."""
    ring = rng.integers(8, 11)
    cs = [(x, y, rc * 0.74)]
    for k in range(ring):
        a = k / ring * 2 * math.pi + rng.normal(0, 0.15)
        cs.append((x + math.cos(a) * rc * 0.64, y + math.sin(a) * rc * 0.6, rc * rng.uniform(0.32, 0.42)))
    p = circles(cs)
    c.outline(p, outline, ow)
    c.fill_shaded(p, col, light=light_dir, center=(x, y), radius=rc, lit=0.28, shade=0.55, lo=dark)
    for _ in range(rng.integers(5, 8)):        # little scallops catching the light
        sx = x + rng.uniform(-0.6, 0.25) * rc
        sy = y + rng.uniform(-0.65, 0.05) * rc
        r = rc * rng.uniform(0.15, 0.24)
        under = circles([(sx + r * 0.25, sy + r * 0.35, r * 1.05)]).times(p)
        c.fill(under, dark, 0.35)
        c.fill(circles([(sx, sy, r)]).times(p), light, 0.75)
    return p


def crown(c, cx, cy, rx, ry, rng, base, n=34, size=0.25, outline=OUTLINE_LEAF, fruit=None, blossom=None,
          back=True):
    base = rgb(base)
    dark = base * 0.5
    light = np.clip(base * 1.28 + 0.07, 0, 1)
    R = min(rx, ry)
    pts = []
    for i in range(n):
        a = rng.random() * 2 * math.pi
        # most clumps sit on the rim and give the crown its scalloped outline
        r = rng.uniform(0.72, 0.9) if i < n * 0.45 else math.sqrt(rng.random()) * 0.74
        pts.append((cx + math.cos(a) * rx * r, cy + math.sin(a) * ry * r, R * size * rng.uniform(0.85, 1.2)))
    pts.sort(key=lambda p: p[1] - (p[0] - cx) * 0.1)
    if back:   # dark mass behind the clumps so gaps read as deep foliage
        mass = ellipse(cx, cy, rx * 0.78, ry * 0.78).union(circles([(x, y, rc * 0.8) for x, y, rc in pts]))
        c.outline(mass, outline, 1.6)
        c.fill(mass, dark * 0.95)
    for x, y, rc in pts:
        near = np.clip((y - (cy - ry)) / (2 * ry), 0, 1)
        col = mix(base * 0.78, base * 1.06, near) * rng.uniform(0.95, 1.05)
        p = clump(c, x, y, rc, col, dark, light, rng, outline)
        if fruit is not None and rng.random() < 0.5:
            fx, fy, fr = x + rng.normal(0, rc * 0.3), y + rng.normal(0, rc * 0.25), rc * 0.2
            fp = circles([(fx, fy, fr)])
            c.outline(fp, rgb("#5a1410"), 0.9)
            c.fill_shaded(fp, fruit, center=(fx, fy), radius=fr, lit=0.35, shade=0.4)
            c.fill(circles([(fx - fr * 0.35, fy - fr * 0.35, fr * 0.3)]), rgb("#ffffff"), 0.75)
        if blossom is not None:
            for _ in range(rng.integers(1, 4)):
                fx, fy = x + rng.normal(0, rc * 0.35), y + rng.normal(0, rc * 0.3)
                for k in range(5):
                    a = k / 5 * 2 * math.pi
                    c.fill(circles([(fx + math.cos(a) * 2.2, fy + math.sin(a) * 2.2, 1.9)]).times(p), rgb(blossom))
                c.fill(circles([(fx, fy, 1.2)]).times(p), rgb("#f5c542"))


def _tree(size, layers, rng):
    """layers: [(draw_fn, in_crown)], drawn in order. Returns (whole, crown-only) images."""
    seed = int(rng.integers(1 << 30))
    full, top = Canvas(*size), Canvas(*size)
    for i, (fn, in_crown) in enumerate(layers):
        fn(full, np.random.default_rng(seed + i))
        if in_crown:
            fn(top, np.random.default_rng(seed + i))
    return full.image(), top.image()


# MARK: - Trees (400 x 400 px = 100 pt unless noted)

def oak(rng, base="#5d9e2e"):
    W = H = 400
    bx, by = W * 0.45, H * 0.88

    def t(c, r):
        ground_shadow(c, bx, by, 80, 14)
        trunk(c, bx, by, H * 0.42, 32, r, branches=4, roots=4)

    def cr(c, r):
        crown(c, bx + 4, H * 0.33, 156, 112, r, base, n=58, size=0.24)
    return _tree((W, H), [(t, False), (cr, True)], rng)


def apple(rng):
    W = H = 400
    bx, by = W * 0.45, H * 0.88

    def t(c, r):
        ground_shadow(c, bx, by, 64, 12)
        trunk(c, bx, by, H * 0.48, 26, r, bark=rgb("#7a4f2e"), branches=4, roots=3, lean=0.04)

    def cr(c, r):
        crown(c, bx + 2, H * 0.37, 138, 98, r, "#79b33c", n=50, size=0.25, fruit=rgb("#d8342a"))
    return _tree((W, H), [(t, False), (cr, True)], rng)


def blossom_tree(rng):
    W = H = 400
    bx, by = W * 0.45, H * 0.88

    def t(c, r):
        ground_shadow(c, bx, by, 64, 12)
        trunk(c, bx, by, H * 0.47, 26, r, bark=rgb("#6e4a2f"), branches=4, roots=3, lean=-0.03)

    def cr(c, r):
        crown(c, bx, H * 0.37, 136, 100, r, "#6aa83a", n=50, size=0.25, blossom="#f7c6d6")
    return _tree((W, H), [(t, False), (cr, True)], rng)


def birch(rng):
    W = H = 400
    bx, by = W * 0.45, H * 0.9

    def t(c, r):
        ground_shadow(c, bx, by, 50, 10)
        shape, _ = trunk(c, bx, by, H * 0.3, 20, r, bark=rgb("#efebe2"), branches=4, roots=2, spread=0.8)
        for _ in range(30):  # black lenticels
            x = bx + r.normal(0, 4)
            y = r.uniform(H * 0.32, by - 6)
            ln = r.uniform(5, 11)
            c.fill(stroke([(x - ln / 2, y), (x + ln / 2, y + r.normal(0, 0.8))], [2.2, 1.3]).times(shape), rgb("#2b2b2b"), 0.9)

    def cr(c, r):
        for dx, dy, rx, ry, n in [(-40, -5, 74, 88, 24), (46, 12, 68, 78, 22), (2, -76, 72, 64, 22)]:
            crown(c, bx + dx, H * 0.34 + dy, rx, ry, r, "#8cc64b", n=n, size=0.3)
    return _tree((W, H), [(t, False), (cr, True)], rng)


def poplar(rng):
    W = H = 400
    bx, by = W * 0.45, H * 0.9

    def t(c, r):
        ground_shadow(c, bx, by, 46, 10)
        trunk(c, bx, by, H * 0.5, 22, r, bark=rgb("#86684a"), branches=2, roots=2, spread=0.5)

    def cr(c, r):
        crown(c, bx + 2, H * 0.37, 66, 150, r, "#4f9a3a", n=48, size=0.4)
    return _tree((W, H), [(t, False), (cr, True)], rng)


def spruce(rng):
    W = H = 400
    bx, by = W * 0.45, H * 0.9

    def t(c, r):
        ground_shadow(c, bx, by, 60, 12)
        trunk(c, bx, by, H * 0.62, 22, r, bark=rgb("#6b4429"), branches=0, roots=3)

    def cr(c, r):
        tiers = 7
        for i in range(tiers):
            u = i / (tiers - 1)
            top = H * (0.03 + 0.105 * i)
            bottom = top + H * (0.16 + 0.04 * u)
            half = 26 + 100 * u
            pts = [(bx, top)]
            k = 11
            for j in range(k + 1):     # ragged drooping lower edge
                x = bx - half + 2 * half * j / k
                y = bottom + (7 if j % 2 else -3) - abs(x - bx) / half * 14 + r.normal(0, 1.2)
                pts.append((x, y))
            p = polygon(pts)
            c.outline(p, rgb("#173323"), 1.8)
            c.fill_shaded(p, rgb("#2d6a3c") * (0.88 + 0.16 * u), light=(-0.95, -0.3), center=(bx, (top + bottom) / 2),
                          radius=half, lit=0.32, shade=0.5)
            for _ in range(int(half / 2.5)):    # needle tufts
                x = r.uniform(bx - half * 0.85, bx + half * 0.85)
                y = r.uniform(top + (bottom - top) * 0.3, bottom - 2)
                lit = x < bx
                c.fill(stroke([(x, y), (x + r.normal(0, 3), y + r.uniform(5, 9))], [2.0, 0.6]).times(p),
                       rgb("#6dab5f") if lit else rgb("#1e4a2c"), 0.55)
    return _tree((W, H), [(t, False), (cr, True)], rng)


def willow(rng):
    """Weeping willow, 480 x 480 px = 120 pt: back curtain, trunk, front curtain, dome."""
    W = H = 480
    bx, by = W * 0.45, H * 0.88
    cx, dome_y = bx + 8, H * 0.3
    base = rgb("#a4c23a")

    def strands(c, r, count, shade, spread, gap=0.0):
        for _ in range(count):
            u = r.uniform(-1, 1)
            if abs(u) < gap:
                continue
            x0 = cx + u * 168 * spread
            y0 = dome_y + 30 - math.sqrt(max(0.0, 1 - u * u)) * 60 + r.uniform(0, 30)
            ln = (0.62 - 0.16 * u * u) * H * r.uniform(0.78, 1.04) - (y0 - H * 0.12) * 0.25
            sway = r.normal(0, 6)
            k = 12
            pts = [(x0 + sway * v * v + math.sin(v * 4 + x0) * 2.5, y0 + ln * v) for v in np.linspace(0, 1, k)]
            col = base * shade * r.uniform(0.9, 1.06)
            curtain = stroke(pts, [r.uniform(11, 16) * (1 - 0.6 * v) for v in np.linspace(0, 1, k)])
            c.outline(curtain, rgb("#3c5414"), 1.0)
            c.fill_shaded(curtain, col, light=(-1, -0.3), center=(x0, y0 + ln * 0.4), radius=ln * 0.5, lit=0.2, shade=0.3)
            for v in np.linspace(0.02, 1.0, 22):   # leaf texture along the strand
                i = min(int(v * (k - 1)), k - 2)
                f = v * (k - 1) - i
                lx = pts[i][0] + (pts[i + 1][0] - pts[i][0]) * f + r.normal(0, 2.5)
                ly = pts[i][1] + (pts[i + 1][1] - pts[i][1]) * f
                leaf = ellipse(lx, ly, 1.6, 4.5, angle=r.normal(0, 0.45))
                lit = r.random() < 0.6
                c.fill(leaf.times(curtain), np.clip(col * (1.3 if lit else 0.7), 0, 1), 0.8)

    def back(c, r):
        ground_shadow(c, bx, by, 100, 16)
        strands(c, r, 46, 0.7, 0.95)

    def t(c, r):
        trunk(c, bx, by, H * 0.36, 40, r, bark=rgb("#7b5a3a"), branches=4, roots=4, lean=0.06)

    def front(c, r):
        strands(c, r, 40, 1.0, 1.0, gap=0.18)

    def dome(c, r):
        crown(c, cx, dome_y - 4, 172, 76, r, base * 0.95, n=56, size=0.3, outline=rgb("#3c5414"))
    return _tree((W, H), [(back, False), (t, False), (front, True), (dome, True)], rng)


# MARK: - Bushes, flowers, reeds

def bush(rng, base="#4f9a35", blossom=None, berries=None, size=160):
    c = Canvas(size, size)
    ground_shadow(c, size * 0.5, size * 0.85, size * 0.38, size * 0.07)
    crown(c, size * 0.5, size * 0.6, size * 0.4, size * 0.25, rng, base, n=20, size=0.45, blossom=blossom, fruit=berries)
    return c.image()


def flowers(rng, petal="#ffffff", centre="#f2b630", size=80):
    c = Canvas(size, size)
    for _ in range(10):   # leaves
        x = size * 0.5 + rng.normal(0, 8)
        lp = stroke([(x, size * 0.86), (x + rng.normal(0, 7), size * rng.uniform(0.5, 0.62))], [3.6, 1.0])
        c.outline(lp, rgb("#24461a"), 0.7)
        c.fill(lp, rgb("#3f7f2a") * rng.uniform(0.85, 1.15))
    for _ in range(5):
        fx, fy = size * 0.5 + rng.normal(0, 11), size * rng.uniform(0.36, 0.55)
        c.fill(stroke([(fx, fy), (fx + rng.normal(0, 2), size * 0.84)], [1.5, 1.5]), rgb("#3f7f2a"))
        petals = None
        for k in range(6):
            a = k / 6 * 2 * math.pi
            pp = ellipse(fx + math.cos(a) * 4.2, fy + math.sin(a) * 4.2, 3.7, 2.3, angle=a)
            petals = pp if petals is None else petals.union(pp)
        c.outline(petals, rgb("#8e8576") if petal == "#ffffff" else rgb(petal) * 0.55, 0.8)
        c.fill_shaded(petals, rgb(petal), center=(fx, fy), radius=8, lit=0.1, shade=0.15)
        c.fill(circles([(fx, fy, 2.5)]), rgb(centre))
    return c.image()


def reeds(rng, size=(200, 240)):
    """Reeds with cattails for the lake edge (50 x 60 pt)."""
    W, H = size
    c = Canvas(W, H)
    base_y = H * 0.92
    ground_shadow(c, W * 0.5, base_y, W * 0.34, 8, alpha=0.22)
    for _ in range(40):
        x = W * 0.5 + rng.normal(0, W * 0.15)
        h = rng.uniform(0.42, 0.85) * H
        bend = rng.normal(0, 13)
        pts = [(x + bend * u * u, base_y - h * u) for u in np.linspace(0, 1, 7)]
        p = stroke(pts, [rng.uniform(4, 6.5) * (1 - 0.85 * u) for u in np.linspace(0, 1, 7)])
        c.outline(p, rgb("#2b4318"), 0.9)
        c.fill_shaded(p, rgb("#6e9a34") * rng.uniform(0.75, 1.1), light=(-1, 0), center=(x, base_y - 60), radius=60,
                      lit=0.25, shade=0.3)
    for _ in range(5):   # cattails
        x = W * 0.5 + rng.normal(0, W * 0.12)
        top = base_y - rng.uniform(0.72, 0.92) * H
        c.fill(stroke([(x, base_y - 20), (x + 2, top)], [2.4, 1.6]), rgb("#5b7a2a"))
        p = ellipse(x + 2, top + 16, 5.5, 15)
        c.outline(p, rgb("#2e1a0e"), 1.0)
        c.fill_shaded(p, rgb("#7a4a26"), center=(x + 2, top + 16), radius=15, lit=0.3, shade=0.35)
    return c.image()
