"""Props for the beach, the lake and the meadow (front view unless noted)."""
import math

import numpy as np

import paint
from paint import Canvas, rgb, mix, circles, ellipse, polygon, stroke
from objects import ground_shadow, crown

INK = rgb("#2c2621")


def _wavelets(c, cx, cy, rx, alpha=0.6):
    for k, s in enumerate((1.0, 0.7)):
        ring = ellipse(cx, cy, rx * s, rx * s * 0.28)
        inner = ellipse(cx, cy - 0.6, rx * s - 1.6, rx * s * 0.28 - 1.0)
        band = paint.Patch(np.clip(ring.m - _resize_like(inner, ring), 0, 1), ring.x0, ring.y0)
        c.fill(band, rgb("#e6f4f6"), alpha * (1 - 0.35 * k))


def _resize_like(p, frame):
    out = np.zeros_like(frame.m)
    return frame.m * 0 + paint.Patch(out, frame.x0, frame.y0).union(p).times(frame).m


# MARK: - Lake

def deck(rng, w_pt=180, h_pt=96, ppt=3):
    """Top-down wooden platform with planks running along its length and a front edge."""
    W, H = int(w_pt * ppt), int(h_pt * ppt)
    c = Canvas(W, H)
    edge = 6 * ppt
    top = polygon([(0, 0), (W, 0), (W, H - edge), (0, H - edge)])
    c.fill(polygon([(0, H - edge), (W, H - edge), (W, H), (0, H)]), rgb("#6b4f33"))         # front face
    c.fill(top, rgb("#5a4129"))
    plank = 12 * ppt
    y = 2
    while y < H - edge - 2:
        hgt = min(plank - 2, H - edge - 2 - y)
        x = 0
        while x < W:
            ln = rng.uniform(70, 140) * ppt
            p = polygon([(x + 1, y), (min(W, x + ln) - 1, y), (min(W, x + ln) - 1, y + hgt), (x + 1, y + hgt)])
            col = mix("#c4a77c", "#a68559", rng.random()) * rng.uniform(0.95, 1.05)
            c.fill_shaded(p, col, light=(0, -1), center=(x + ln / 2, y + hgt / 2), radius=hgt, lit=0.12, shade=0.12)
            for _ in range(int(ln / (14 * ppt))):     # grain
                gx = x + rng.uniform(4, ln - 4)
                gy = y + rng.uniform(3, hgt - 3)
                c.fill(stroke([(gx, gy), (gx + rng.uniform(8, 20) * ppt, gy + rng.normal(0, 0.6))], [1.0, 0.6]).times(p),
                       col * 0.78, 0.6)
            for nx in (x + 6, min(W, x + ln) - 6):    # nails
                for ny in (y + hgt * 0.3, y + hgt * 0.7):
                    c.fill(circles([(nx, ny, 1.4)]), rgb("#5b4a3a"), 0.9)
            x += ln
        y += plank
    frame = polygon([(0, 0), (W, 0), (W, H), (0, H)])
    c.fill(paint.Patch(frame.m - _resize_like(polygon([(5, 5), (W - 5, 5), (W - 5, H - edge - 3), (5, H - edge - 3)]), frame),
                       frame.x0, frame.y0), rgb("#4a3420"), 0.85)
    return c.image()


def lamp(rng, w=80, h=224):
    c = Canvas(w, h)
    cx = w / 2
    ground_shadow(c, cx, h - 8, 18, 4, alpha=0.3)
    pole = polygon([(cx - 4, h - 14), (cx + 4, h - 14), (cx + 3, 58), (cx - 3, 58)])
    base = polygon([(cx - 11, h - 6), (cx + 11, h - 6), (cx + 8, h - 22), (cx - 8, h - 22)])
    for p in (pole, base):
        c.outline(p, INK, 1.4)
        c.fill_shaded(p, rgb("#3c4a3e"), light=(-1, 0), lit=0.5, shade=0.4)
    cap = polygon([(cx - 12, 60), (cx + 12, 60), (cx + 7, 50), (cx - 7, 50)])
    glow = circles([(cx, 32, 30)]).blurred(10)
    c.fill(glow, rgb("#fff3c4"), 0.35)
    globe = circles([(cx, 32, 19)])
    c.outline(globe, rgb("#6d6a5c"), 1.4)
    c.fill_shaded(globe, rgb("#fbf7e8"), center=(cx - 4, 26), radius=22, lit=0.05, shade=0.18)
    c.fill(circles([(cx - 7, 24, 5)]), rgb("#ffffff"), 0.9)
    c.outline(cap, INK, 1.2)
    c.fill_shaded(cap, rgb("#3c4a3e"), light=(-1, 0), lit=0.5, shade=0.4)
    return c.image()


def swan(rng, w=144, h=120):
    c = Canvas(w, h)
    _wavelets(c, w * 0.48, h * 0.86, w * 0.42)
    body = ellipse(w * 0.46, h * 0.68, w * 0.34, h * 0.17).union(
        polygon([(w * 0.7, h * 0.6), (w * 0.9, h * 0.5), (w * 0.82, h * 0.72)]))
    neck = stroke([(w * 0.24, h * 0.62), (w * 0.17, h * 0.45), (w * 0.2, h * 0.28), (w * 0.27, h * 0.18), (w * 0.3, h * 0.16)],
                  [13, 10, 8, 8, 9])
    head = ellipse(w * 0.31, h * 0.16, 9, 7)
    shape = body.union(neck).union(head)
    c.outline(shape, rgb("#6d7680"), 1.6)
    c.fill_shaded(shape, rgb("#fbfcfd"), center=(w * 0.4, h * 0.45), radius=w * 0.5, lit=0.0, shade=0.12)
    wing = ellipse(w * 0.55, h * 0.62, w * 0.22, h * 0.1, angle=-0.18)
    c.fill(wing, rgb("#e3e8ee"))
    for k in range(3):
        c.fill(stroke([(w * (0.45 + 0.08 * k), h * 0.6), (w * (0.55 + 0.08 * k), h * 0.66)], [1.4, 0.8]), rgb("#b8c2cc"), 0.8)
    beak = polygon([(w * 0.35, h * 0.13), (w * 0.47, h * 0.17), (w * 0.35, h * 0.2)])
    c.outline(beak, rgb("#5a2c10"), 1.0)
    c.fill(beak, rgb("#f08a24"))
    c.fill(circles([(w * 0.33, h * 0.15, 3.2)]), INK)
    c.fill(circles([(w * 0.3, h * 0.14, 1.6)]), INK)
    c.fill(circles([(w * 0.295, h * 0.135, 0.6)]), rgb("#ffffff"))
    return c.image()


def crane_sculpture(rng, w=176, h=224):
    """The origami crane on a concrete block standing in the water."""
    c = Canvas(w, h)
    cx = w * 0.5
    _wavelets(c, cx, h * 0.93, w * 0.38)
    block = polygon([(cx - 22, h - 14), (cx + 22, h - 14), (cx + 20, h * 0.55), (cx - 20, h * 0.55)])
    c.outline(block, rgb("#4a4a46"), 1.6)
    c.fill_shaded(block, rgb("#b9b8b0"), light=(-1, -0.2), lit=0.25, shade=0.3)
    for k in range(3):
        y = h * 0.6 + k * 18
        c.fill(stroke([(cx - 20, y), (cx + 20, y + 1)], [1.2, 1.2]), rgb("#8f8e86"), 0.7)
    # origami crane: faceted body, raised wings, thin neck and tail
    facets = [
        ([(cx - 30, h * 0.5), (cx, h * 0.42), (cx + 30, h * 0.5), (cx, h * 0.56)], "#e9ebe8"),
        ([(cx - 30, h * 0.5), (cx, h * 0.56), (cx - 4, h * 0.46)], "#c9ccc8"),
        ([(cx - 4, h * 0.45), (cx - 46, h * 0.12), (cx - 16, h * 0.44)], "#f4f5f2"),
        ([(cx + 4, h * 0.45), (cx + 40, h * 0.1), (cx + 18, h * 0.44)], "#d6d9d5"),
        ([(cx - 28, h * 0.5), (cx - 62, h * 0.3), (cx - 54, h * 0.28), (cx - 22, h * 0.48)], "#e1e3df"),
        ([(cx + 28, h * 0.5), (cx + 60, h * 0.36), (cx + 64, h * 0.4), (cx + 24, h * 0.52)], "#cfd2ce"),
        ([(cx - 62, h * 0.3), (cx - 70, h * 0.33), (cx - 58, h * 0.27)], "#bfc2be"),
    ]
    shape = None
    for pts, _ in facets:
        p = polygon(pts)
        shape = p if shape is None else shape.union(p)
    c.outline(shape, rgb("#5d605c"), 1.5)
    for pts, col in facets:
        c.fill(polygon(pts), rgb(col))
    return c.image()


def lily_pad(rng, flower=False, size=88):
    """Top-down floating leaf, optionally with a water lily."""
    c = Canvas(size, size)
    cx = cy = size / 2
    r = size * 0.4
    a0 = rng.uniform(0, 2 * math.pi)
    pts = [(cx, cy)] + [(cx + math.cos(a) * r, cy + math.sin(a) * r * 0.82) for a in np.linspace(a0 + 0.35, a0 + 2 * math.pi - 0.35, 30)]
    pad = polygon(pts)
    c.fill(ellipse(cx + 2, cy + 3, r, r * 0.82).blurred(3), rgb("#0b2a34"), 0.35)
    c.outline(pad, rgb("#24461a"), 1.3)
    c.fill_shaded(pad, rgb("#4f9a3a"), center=(cx, cy), radius=r, lit=0.25, shade=0.3)
    for a in np.linspace(a0 + 0.6, a0 + 2 * math.pi - 0.6, 7):
        c.fill(stroke([(cx, cy), (cx + math.cos(a) * r * 0.85, cy + math.sin(a) * r * 0.7)], [1.4, 0.5]).times(pad),
               rgb("#7fc05a"), 0.7)
    if flower:
        fx, fy = cx + rng.normal(0, 4), cy - 4
        for ring, (n, rr, col) in enumerate([(8, 9, "#f2b8cc"), (6, 6, "#fbe0ea")]):
            for k in range(n):
                a = k / n * 2 * math.pi + ring * 0.3
                p = ellipse(fx + math.cos(a) * rr * 0.6, fy + math.sin(a) * rr * 0.6, rr * 0.6, rr * 0.3, angle=a)
                c.outline(p, rgb("#b05a7a"), 0.7)
                c.fill(p, rgb(col))
        c.fill(circles([(fx, fy, 2.8)]), rgb("#f5c542"))
    return c.image()


def bench(rng, w=176, h=112):
    c = Canvas(w, h)
    ground_shadow(c, w / 2, h - 10, w * 0.42, 6)
    for x in (w * 0.18, w * 0.82):
        leg = polygon([(x - 5, h - 10), (x + 5, h - 10), (x + 4, h * 0.42), (x - 4, h * 0.42)])
        c.outline(leg, INK, 1.2)
        c.fill(leg, rgb("#3c4a3e"))
    for k, y in enumerate((h * 0.16, h * 0.3, h * 0.5, h * 0.62)):
        slat = polygon([(8, y), (w - 8, y), (w - 8, y + 9), (8, y + 9)])
        c.outline(slat, rgb("#4a2e18"), 1.2)
        c.fill_shaded(slat, rgb("#b07a45"), light=(0, -1), lit=0.18, shade=0.2)
    return c.image()


def rock(rng, size=96):
    c = Canvas(size, size)
    ground_shadow(c, size / 2, size * 0.78, size * 0.4, size * 0.08)
    pts = []
    for k in range(9):
        a = k / 9 * 2 * math.pi
        rr = size * rng.uniform(0.28, 0.38)
        pts.append((size / 2 + math.cos(a) * rr, size * 0.56 + math.sin(a) * rr * 0.62))
    p = polygon(pts)
    c.outline(p, rgb("#3f3d3a"), 1.5)
    c.fill_shaded(p, rgb("#9c9a93"), center=(size / 2, size * 0.5), radius=size * 0.35, lit=0.3, shade=0.4)
    c.fill(ellipse(size * 0.42, size * 0.44, size * 0.1, size * 0.05).blurred(2), rgb("#ffffff"), 0.4)
    return c.image()


def grass_tuft(rng, size=72):
    c = Canvas(size, size)
    for _ in range(14):
        x = size / 2 + rng.normal(0, size * 0.1)
        h = size * rng.uniform(0.35, 0.65)
        lean = rng.normal(0, size * 0.12)
        p = stroke([(x, size * 0.86), (x + lean * 0.5, size * 0.86 - h * 0.6), (x + lean, size * 0.86 - h)], [3.2, 2.0, 0.6])
        c.outline(p, rgb("#2f5a1c"), 0.6)
        c.fill(p, mix("#4f8a2a", "#93c04e", rng.random()))
    return c.image()


# MARK: - Beach

def umbrella(rng, w=288, h=336):
    """Returns (whole umbrella, canopy only)."""
    full, top = Canvas(w, h), Canvas(w, h)
    cx = w * 0.5
    ground_shadow(full, cx + 10, h - 14, w * 0.4, 14, alpha=0.25)
    pole = polygon([(cx - 3.5, h - 12), (cx + 3.5, h - 12), (cx + 3, h * 0.3), (cx - 3, h * 0.3)])
    full.outline(pole, INK, 1.2)
    full.fill_shaded(pole, rgb("#e8e4dc"), light=(-1, 0), lit=0.1, shade=0.35)

    def canopy(c):
        apex = (cx, h * 0.08)
        rim_y = h * 0.36
        n = 8
        rim = [(cx + math.cos(a) * w * 0.47, rim_y + math.sin(a) * h * 0.07) for a in np.linspace(math.pi, 0, n + 1)]
        whole = polygon([apex] + rim + [(cx + w * 0.47, rim_y)])
        c.outline(whole, rgb("#5a1a14"), 1.8)
        for k in range(n):
            a, b = rim[k], rim[k + 1]
            mid = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2 + 9)       # scalloped edge
            p = polygon([apex, a, mid, b])
            col = "#e3392f" if k % 2 == 0 else "#fbf6ee"
            c.fill_shaded(p, rgb(col), light=(-0.8, -0.6), center=(cx - 30, h * 0.18), radius=w * 0.5, lit=0.15, shade=0.22)
        c.fill(circles([(apex[0], apex[1], 5)]), rgb("#d9d2c4"))
    canopy(full)
    canopy(top)
    return full.image(), top.image()


def beach_ball(rng, size=64):
    c = Canvas(size, size)
    cx, cy, r = size / 2, size * 0.46, size * 0.36
    c.fill(ellipse(cx + 3, size * 0.86, r * 0.9, r * 0.22).blurred(2), rgb("#5a4a2a"), 0.3)
    ball = circles([(cx, cy, r)])
    c.outline(ball, INK, 1.4)
    cols = ["#e8392f", "#ffffff", "#f5c542", "#ffffff", "#2f7fd8", "#ffffff"]
    for k, col in enumerate(cols):
        a0, a1 = k / 6 * 2 * math.pi - 0.4, (k + 1) / 6 * 2 * math.pi - 0.4
        pts = [(cx, cy)] + [(cx + math.cos(a) * r * 1.1, cy + math.sin(a) * r * 1.1 * 0.9) for a in np.linspace(a0, a1, 8)]
        c.fill(polygon(pts).times(ball), rgb(col))
    c.fill(ball, np.zeros(3), 0.0)
    shade = circles([(cx + r * 0.35, cy + r * 0.35, r * 0.9)]).times(ball)
    c.fill(shade, rgb("#000000"), 0.12)
    c.fill(circles([(cx - r * 0.35, cy - r * 0.4, r * 0.22)]).blurred(1.5), rgb("#ffffff"), 0.8)
    return c.image()


def towel(rng, w=184, h=104):
    """Top-down striped beach towel with fringe."""
    c = Canvas(w, h)
    x0, x1, y0, y1 = 14, w - 14, 10, h - 10
    base = polygon([(x0, y0), (x1, y0), (x1, y1), (x0, y1)])
    c.fill(ellipse(w / 2 + 3, h / 2 + 4, w * 0.44, h * 0.42).blurred(3), rgb("#6a5530"), 0.25)
    c.outline(base, rgb("#1f3a5a"), 1.4)
    stripes = ["#2f7fd8", "#ffffff", "#2f7fd8", "#f5c542", "#2f7fd8", "#ffffff", "#2f7fd8"]
    sw = (x1 - x0) / len(stripes)
    for k, col in enumerate(stripes):
        c.fill(polygon([(x0 + k * sw, y0), (x0 + (k + 1) * sw, y0), (x0 + (k + 1) * sw, y1), (x0 + k * sw, y1)]), rgb(col))
    for x in (x0, x1):
        for y in np.linspace(y0 + 3, y1 - 3, 9):
            d = -1 if x == x0 else 1
            c.fill(stroke([(x, y), (x + d * 8, y + rng.normal(0, 0.8))], [1.4, 1.0]), rgb("#e9e4d6"))
    return c.image()


def shell(rng, size=40):
    c = Canvas(size, size)
    cx, cy = size / 2, size * 0.55
    pts = [(cx, cy + size * 0.28)] + [(cx + math.cos(a) * size * 0.32, cy + math.sin(a) * size * 0.28 - 4)
                                      for a in np.linspace(math.pi * 1.05, math.pi * 1.95, 12)]
    p = polygon(pts)
    c.outline(p, rgb("#8a6a55"), 1.0)
    c.fill_shaded(p, rgb("#f6d7c3"), center=(cx, cy - 4), radius=size * 0.3, lit=0.15, shade=0.2)
    for a in np.linspace(math.pi * 1.15, math.pi * 1.85, 6):
        c.fill(stroke([(cx, cy + size * 0.26), (cx + math.cos(a) * size * 0.28, cy + math.sin(a) * size * 0.25 - 4)], [1.0, 0.6]).times(p),
               rgb("#d9a88e"), 0.8)
    return c.image()


def starfish(rng, size=40):
    c = Canvas(size, size)
    cx, cy = size / 2, size / 2
    pts = []
    for k in range(10):
        a = k / 10 * 2 * math.pi - math.pi / 2 + rng.normal(0, 0.05)
        rr = size * (0.42 if k % 2 == 0 else 0.17)
        pts.append((cx + math.cos(a) * rr, cy + math.sin(a) * rr))
    p = polygon(pts)
    c.outline(p, rgb("#9a3a1c"), 1.0)
    c.fill_shaded(p, rgb("#f08a4b"), center=(cx, cy), radius=size * 0.4, lit=0.2, shade=0.25)
    for k in range(12):
        a = rng.uniform(0, 2 * math.pi)
        rr = rng.uniform(0, size * 0.3)
        c.fill(circles([(cx + math.cos(a) * rr, cy + math.sin(a) * rr, 0.9)]).times(p), rgb("#ffd2a8"), 0.9)
    return c.image()
