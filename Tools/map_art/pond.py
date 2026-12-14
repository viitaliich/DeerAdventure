"""The park pond, redrawn after photos of the real one and tilted like the theatre.

    python3 Tools/map_art/pond.py

Writes the pond's textures (map_pond*, map_pier, map_reedbed_*, map_willow_big_*)
and prints where each one stands in LakeLevel.sks. The level itself is not touched:
its nodes are placed by hand in Xcode, so rerun this only to change the art.
"""
import json
import math
import os

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
TEX_DIR = os.path.normpath(os.path.join(HERE, "..", "..", "DeerAdventure", "GameV2", "Assets", "Textures", "Map"))

PPT = 2                      # texture pixels per point
OUT = PPT * 2                # drawn at twice that, then reduced
BOX = (-960, -400, 280, 340)                   # map area of the pond texture (pt: left, bottom, right, top)
W, H = (BOX[2] - BOX[0]) * OUT, (BOX[3] - BOX[1]) * OUT

# MARK: - Plan
# Ground coordinates (x, y before the tilt, pt); traced from the aerial photo.

CENTER = (-296.0, -45.0)
TILT = 0.775                 # how much the tilt shortens depth on the ground ...
RISE = 0.785                 # ... and height above it
SHORE = [(-463.1, -277.6), (-540.7, -190.9), (-575.9, -121.6), (-582.5, -62.8), (-561.4, -9.0), (-521.6, 34.2),
         (-466.3, 60.2), (-402.7, 79.0), (-340.6, 87.3), (-272.9, 93.4), (-208.4, 92.9), (-142.1, 90.4),
         (-77.1, 99.5), (-22.1, 119.7), (34.8, 158.2), (92.7, 215.8), (144.2, 280.5), (200.3, 340.1),
         (250.9, 385.7), (308.3, 411.6), (363.2, 405.1), (414.5, 371.8), (453.6, 316.8), (479.4, 247.4),
         (488.1, 172.7), (477.4, 100.9), (449.3, 29.4), (405.1, -43.4), (352.6, -107.1), (280.1, -168.8),
         (207.6, -210.2), (131.1, -255.3), (51.9, -295.5), (-14.8, -318.9), (-83.5, -325.9), (-152.1, -347.4),
         (-222.2, -363.0), (-288.8, -369.3), (-355.8, -356.8), (-413.8, -323.5)]
DEPTH = 21.0                 # water level below the grass
SLAB = 51.7                  # length of the concrete slabs on the ground

# Map coordinates (pt).
WILLOWS = [(-781.2, 49.4, 232), (-616.0, 71.1, 252), (-393.8, 81.5, 222), (-151.3, 250.7, 222), (-55.0, 331.9, 238)]
LAMPS = [(-897.6, -20.5), (-503.2, 73.2), (-244.3, 157.5), (176.3, 258.0)]
LAMP_SIZE = (22.9, 64)
REEDS = [  # (bed, polygon, plants, share of dry ones, min and max height)
    (0, [(-773.2, -258.1), (-864.6, -162.0), (-862.4, -86.1), (-810.3, -41.2), (-764.6, -49.1), (-773.9, -115.1),
         (-712.6, -215.8), (-639.7, -272.8), (-590.7, -307.9), (-649.6, -333.6)], 270, 0.25, 34, 54),
    (0, [(-719.6, -263.3), (-671.4, -242.8), (-578.3, -309.2), (-637.9, -331.1)], 45, 0.6, 34, 54),
    (1, [(-540.6, 2.3), (-471.1, 5.4), (-399.7, 7.0), (-393.4, -14.1), (-451.6, -34.9), (-534.8, -26.3)], 46, 0.3, 28, 44),
    (2, [(-390.1, -270.4), (-325.0, -276.0), (-260.7, -265.2), (-225.9, -263.6), (-259.6, -278.6), (-323.9, -289.5),
         (-368.4, -292.1)], 34, 0.15, 28, 46),
    (3, [(24.2, 247.3), (67.7, 245.8), (109.6, 223.3), (104.6, 205.6), (49.7, 221.9)], 22, 0.35, 26, 40),
]
REED_BAND = 55               # a bed is cut into strips this deep so animals sort against it properly

rng = np.random.default_rng(5)


# MARK: - Helpers

def on_map(p, h=0.0):
    """Ground point at height `h` -> map point."""
    return CENTER[0] + p[0], CENTER[1] + p[1] * TILT + h * RISE


def px(q):
    return (q[0] - BOX[0]) * OUT, (BOX[3] - q[1]) * OUT


def lw(n):
    """Line width given in half-points."""
    return max(1, round(n * OUT / 2))


def blur(im, half_points):
    return im.filter(ImageFilter.GaussianBlur(half_points * OUT / 2))


def mask(poly):
    m = Image.new("L", (W, H), 0)
    ImageDraw.Draw(m).polygon(poly, fill=255)
    return m


def rgb(h):
    return tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))


def mix(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def tone(c, v):
    return tuple(int(max(0, min(255, x * v))) for x in c) + (255,)


def layer():
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    return im, ImageDraw.Draw(im)


def smooth(pts, n=10):
    out, k = [], len(pts)
    for i in range(k):
        a, b, c, d = (np.array(pts[(i + j) % k], float) for j in (-1, 0, 1, 2))
        for t in np.linspace(0, 1, n, endpoint=False):
            out.append(.5 * ((2 * b) + (-a + c) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (-a + 3 * b - 3 * c + d) * t ** 3))
    return np.array(out)


def offset(poly, d):
    t = np.roll(poly, -1, 0) - np.roll(poly, 1, 0)
    t /= np.linalg.norm(t, axis=1, keepdims=True) + 1e-9
    n = np.stack([t[:, 1], -t[:, 0]], 1)
    if np.mean(((poly - poly.mean(0)) * n).sum(1)) < 0:
        n = -n
    return poly + n * d


shore = smooth(SHORE)
_seg = np.linalg.norm(np.diff(np.vstack([shore, shore[:1]]), axis=0), axis=1)
_cum = np.r_[0, np.cumsum(_seg)]
_curves = {}


def along(s, o):
    """Ground point `s` pt along the shore and `o` pt away from the water."""
    c = _curves.setdefault(o, offset(shore, o))
    s %= _cum[-1]
    i = min(np.searchsorted(_cum, s, side="right") - 1, len(c) - 1)
    t = (s - _cum[i]) / max(_seg[i], 1e-6)
    return c[i] * (1 - t) + c[(i + 1) % len(c)] * t


# MARK: - Pier (map points: u along it, v from the water to the grass, h up)

PIER_LEN, PIER_W, PIER_ANGLE, PIER_CORNER = 262, 92, math.radians(5), (-612, -374)
FLOOR, RIM, BACK = 9, 21, 0.36                 # floor and rim heights, share of the width under the rim
PIER_TILT = 0.62
UX = (math.cos(PIER_ANGLE) * PIER_LEN, math.sin(PIER_ANGLE) * PIER_LEN * PIER_TILT)
VX = (math.sin(PIER_ANGLE) * PIER_W, -math.cos(PIER_ANGLE) * PIER_W * PIER_TILT)
PIER_O = (PIER_CORNER[0] - VX[0], PIER_CORNER[1] - VX[1])
PIER_BOX = (-630, -394, -336, -276)
WOOD_LINE = (58, 46, 34, 255)


def pier(u, v, h=0):
    # The left end stands upright; the slant of the right end fades in by u = .85.
    w = max(0, min(1, 1 - u / .85))
    u += w * (2.6 + math.tan(math.radians(.5)) * ((RIM - h) * RISE - VX[1] * v) - VX[0] * v) / UX[0]
    return px((PIER_O[0] + UX[0] * u + VX[0] * v, PIER_O[1] + UX[1] * u + VX[1] * v + h * RISE))


def draw_pier():
    im, d = layer()

    def poly(p, c, line=WOOD_LINE, w=2):
        d.polygon(p, fill=c)
        d.line(p + [p[0]], fill=line, width=lw(w), joint="curve")

    def boards(u0, u1, v0, v1, h, n, base, along_u=True):
        for j in range(n):
            k, a, b = rng.uniform(.93, 1.06), j / n, (j + 1) / n
            if along_u:
                a, b = v0 + (v1 - v0) * a, v0 + (v1 - v0) * b
                q = [pier(u0, a, h), pier(u1, a, h), pier(u1, b, h), pier(u0, b, h)]
            else:
                a, b = u0 + (u1 - u0) * a, u0 + (u1 - u0) * b
                q = [pier(a, v0, h), pier(b, v0, h), pier(b, v1, h), pier(a, v1, h)]
            poly(q, tone(base, k), (96, 82, 64, 255), 1)

    def front(u0, u1, v, h0, h1, c, n=0):
        poly([pier(u0, v, h1), pier(u1, v, h1), pier(u1, v, h0), pier(u0, v, h0)], c)
        for j in range(1, n):
            u = u0 + (u1 - u0) * j / n
            d.line([pier(u, v, h1), pier(u, v, h0)], fill=WOOD_LINE, width=lw(1))

    def seat(u0, u1, v0, v1, along_u):
        front(u0, u1, v1, RIM, RIM + 4, (84, 70, 54, 255))
        boards(u0, u1, v0, v1, RIM + 4, 4, (146, 126, 100), along_u)
        edge = [pier(u0, v0, RIM + 4), pier(u1, v0, RIM + 4), pier(u1, v1, RIM + 4), pier(u0, v1, RIM + 4)]
        d.line(edge + [edge[0]], fill=WOOD_LINE, width=lw(2))

    front(0, 1, 1, 0, FLOOR, (112, 94, 72, 255), 22)
    boards(0, 1, BACK, 1, FLOOR, 10, (160, 140, 114))
    front(0, .85, BACK, FLOOR, RIM, (120, 101, 78, 255), 18)
    boards(0, 1, 0, BACK, RIM, 6, (182, 163, 136))
    poly([pier(.85, BACK, RIM), pier(.85, 1, RIM), pier(.85, 1, FLOOR), pier(.85, BACK, FLOOR)], (104, 87, 66, 255))
    front(.85, 1, 1, 0, RIM, (120, 101, 78, 255), 4)
    boards(.85, 1, BACK, 1, RIM, 6, (178, 159, 132), False)
    seat(.07, .30, .07, .29, True)
    seat(.46, .69, .07, .29, True)
    seat(.88, .97, .48, .88, False)
    for p in ([pier(0, 0, RIM), pier(1, 0, RIM), pier(1, 1, RIM)], [pier(0, 1, FLOOR), pier(.85, 1, FLOOR)],
              [pier(0, 0, RIM), pier(0, 1, FLOOR), pier(0, 1, 0)]):
        d.line(p, fill=WOOD_LINE, width=lw(3))
    return im


def finish_pier(wood):
    """Shadow on the grass in front and some grass along the edge."""
    im, _ = layer()
    sh = mask([pier(-.01, 1), pier(1, 1), pier(1, 1.09), pier(-.01, 1.09)]).point(lambda v: v * 120 // 255)
    im.paste((44, 72, 26, 255), mask=blur(sh, 5))
    im.alpha_composite(wood)
    d, s = ImageDraw.Draw(im), OUT / 2
    for _ in range(46):
        x, y = pier(rng.uniform(0, 1), 1)
        for _ in range(4):
            d.line([(x, y + 5 * s), (x + rng.uniform(-5, 5) * s, y - rng.uniform(2, 10) * s)],
                   fill=tone((96, 150, 50), rng.uniform(.85, 1.15)), width=lw(2))
    return im


# MARK: - Water and slabs

def draw_pond():
    """Returns (image, mask of the water)."""
    im, _ = layer()
    rim = blur(mask([px(on_map(p)) for p in offset(shore, SLAB + 9.5)]), 7)
    im.paste((74, 104, 44, 255), mask=rim.point(lambda v: v // 2))       # trampled grass
    im.paste((104, 98, 70, 255), mask=mask([px(on_map(p)) for p in offset(shore, SLAB - 1.4)]))

    water_edge = [px(on_map(p, -DEPTH)) for p in shore]
    water = mask(water_edge)
    wa = np.asarray(water, np.float32) / 255
    d = np.clip((np.asarray(blur(water, 80), np.float32) / 255 - .5) * 2.1, 0, 1)[..., None]
    shallow, deep = np.array([74, 128, 132], np.float32), np.array([36, 92, 124], np.float32)
    im.paste(Image.fromarray((shallow + (deep - shallow) * d).astype(np.uint8), "RGB"), mask=water)
    glints = Image.new("L", (W, H), 0)
    dg, s = ImageDraw.Draw(glints), OUT / 2
    xs, ys = [x for x, _ in water_edge], [y for _, y in water_edge]
    for _ in range(150):
        x, y = rng.uniform(min(xs), max(xs)), rng.uniform(min(ys), max(ys))
        if water.getpixel((int(x), int(y))):
            n = rng.uniform(26, 90) * s
            dg.line([(x - n, y), (x + n, y)], fill=int(rng.uniform(30, 80)), width=lw(rng.uniform(2, 4)))
    im.paste((176, 212, 220, 255), mask=ImageChops.multiply(blur(glints, 2.5), water))
    edge = np.clip((1 - np.asarray(blur(water, 13), np.float32) / 255) * 2, 0, 1) ** 1.3 * .62 * wa
    slabs = draw_slabs(shore_cuts())
    im.paste((158, 172, 160, 255), mask=Image.fromarray((edge * 255).astype(np.uint8), "L"))   # slabs under the shallows
    im.alpha_composite(slabs)
    return im, water


_slabs = []


def shore_cuts():
    """(start, end, brightness, skew) of every slab along the shore, the far bank first."""
    n = round(_cum[-1] / 59.8)
    cuts = np.linspace(0, _cum[-1], n + 1)
    cuts[1:-1] += rng.uniform(-9.5, 9.5, n - 1)
    for a, b in zip(cuts[:-1], cuts[1:]):
        g = rng.uniform(2.7, 6.1)
        _slabs.append((a + g / 2, b - g / 2, rng.uniform(.88, 1.05), rng.uniform(15, 21.8)))
    _slabs.sort(key=lambda q: -on_map(along((q[0] + q[1]) / 2, 0))[1])
    return _slabs


def on_slab(s, o):
    """`o` runs from SLAB at the grass down to 0 at the waterline."""
    return px(on_map(along(s, int(round(o))), -DEPTH * (1 - o / SLAB)))


def draw_slabs(slabs):
    im, d = layer()
    bands = [(1.0, .80, (206, 199, 184)), (.80, .60, (197, 190, 174)), (.60, .40, (187, 180, 164)),
             (.40, .20, (174, 167, 151)), (.20, .0, (150, 145, 131))]
    for a, b, v, skew in slabs:
        def sk(o):
            return skew * (1 - o / SLAB)

        def line(o):
            return [on_slab(a + (b - a) * t + sk(o), o) for t in np.linspace(0, 1, 5)]
        for hi, lo, c in bands:
            d.polygon(line(SLAB * hi) + line(SLAB * lo)[::-1], fill=tone(c, v))
        for _ in range(4):                                   # cracks
            t, o1 = rng.uniform(.08, .92), rng.uniform(SLAB * .45, SLAB * .95)
            o2 = max(0, o1 - rng.uniform(8, 22))
            x = a + (b - a) * t
            d.line([on_slab(x + sk(o1), o1), on_slab(x + sk(o2) + rng.uniform(-2.7, 2.7), o2)],
                   fill=tone((158, 151, 136), v), width=lw(2))
        up, down = line(SLAB), line(0)
        for k in (0, -1):
            d.line([up[k], down[k]], fill=(96, 92, 78, 255), width=lw(3))
        d.line(up, fill=tone((224, 218, 204), v), width=lw(3))
        d.line(down, fill=(206, 226, 226, 170), width=lw(2))
    s = OUT / 2
    for a, _, _, skew in slabs:                              # grass in the joints
        for _ in range(6):
            t = rng.uniform(0, 1)
            x, y = on_slab(a - 2 + skew * t, SLAB * (1 - t))
            for _ in range(3):
                d.line([(x, y + 2 * s), (x + rng.uniform(-4, 4) * s, y - rng.uniform(5, 11) * s)],
                       fill=tone((92, 138, 52), rng.uniform(.85, 1.15)), width=lw(2))
    return im


def draw_dry_grass(im):
    d, s = ImageDraw.Draw(im), OUT / 2
    for _ in range(60):                                      # at the foot of the far slabs
        at = rng.uniform(_cum[60], _cum[230])
        c = rgb(["#a8683c", "#b58a4e", "#7f9a42", "#94a850"][rng.integers(4)])
        x, y = px(on_map(along(at, -2.7), -DEPTH))
        for _ in range(6):
            d.line([(x + rng.uniform(-6, 6) * s, y + 3 * s), (x + rng.uniform(-11, 11) * s, y - rng.uniform(8, 17) * s)],
                   fill=c + (255,), width=lw(2))


# MARK: - Plants

def reed(seed, dry):
    r, q = np.random.default_rng(seed), 4
    im = Image.new("RGBA", (30 * q, 56 * q), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    pal = ["#b59a58", "#c9b06a", "#9c8a4a"] if dry else ["#4c7a2a", "#629233", "#83a940", "#9db84e"]
    for _ in range(18):
        x, n, b = r.uniform(6, 24) * q, r.uniform(26, 46) * q, r.uniform(-.32, .32)
        pts = [(x + b * n * t * t, 56 * q - 2 - n * t) for t in np.linspace(0, 1, 7)]
        c = rgb(pal[r.integers(len(pal))])
        d.line(pts, fill=mix(c, (28, 44, 14), .4) + (255,), width=int(q * 1.6))
        d.line(pts, fill=c + (255,), width=q)
        if r.random() < .16:                                 # feathery plume
            x, y = pts[-1]
            for _ in range(9):
                d.line([(x, y + q * 2), (x + r.uniform(-2.4, 2.4) * q + b * 8, y - r.uniform(1, 6) * q)],
                       fill=rgb(["#b98f5e", "#cfae7c", "#a67c50"][r.integers(3)]) + (255,), width=int(q * .8))
    return im


def grow_reeds(water, wood):
    """Returns {bed: [(x, base y, height, image, mirrored)]}, in the water and clear of the pier."""
    green, dry = [reed(k, False) for k in range(6)], [reed(k + 30, True) for k in range(4)]
    s = 8                                                    # the pier's mask is coarse, OUT / s px per pt
    near = wood.split()[3].point(lambda v: 255 if v else 0).resize((W // s, H // s))
    near = [near.filter(ImageFilter.MaxFilter(2 * int(g * OUT / s) + 1)) for g in (28, 34, 42, 52, 64)]
    beds = {}
    for bed, poly, count, share, lo, hi in REEDS:
        area = mask([px(p) for p in poly])
        xs, ys, n = [p[0] for p in poly], [p[1] for p in poly], 0
        for _ in range(20000):
            p = rng.uniform(min(xs), max(xs)), rng.uniform(min(ys), max(ys))
            h, (x, y) = rng.uniform(lo, hi), px(p)
            half = h * OUT * 30 / 56 / 2
            if not area.getpixel((int(x), int(y))) or not water.getpixel((int(x), int(min(H - 1, y + 2.5 * OUT)))):
                continue
            spot = (int((x - half) / s), int((y - h * OUT) / s), int((x + half) / s) + 1, int(y / s) + 1)
            if near[rng.integers(5)].crop(spot).getbbox():
                continue
            im = dry[rng.integers(4)] if rng.random() < share else green[rng.integers(6)]
            beds.setdefault(bed, []).append((p[0], p[1], h, im, rng.random() < .5))
            n += 1
            if n >= count:
                break
    return beds


def reed_strip(plants, ppt=3):
    """Composites plants into one image; returns (image, map rect)."""
    x0 = math.floor(min(x - h * 15 / 56 for x, _, h, _, _ in plants)) - 1
    x1 = math.ceil(max(x + h * 15 / 56 for x, _, h, _, _ in plants)) + 1
    y0 = math.floor(min(y - h * .04 for _, y, h, _, _ in plants))
    y1 = math.ceil(max(y + h * .96 for _, y, h, _, _ in plants)) + 1
    im = Image.new("RGBA", ((x1 - x0) * ppt, (y1 - y0) * ppt), (0, 0, 0, 0))
    for x, y, h, art, flip in sorted(plants, key=lambda p: -p[1]):
        t = art.resize((round(h * 30 / 56 * ppt), round(h * ppt)), Image.LANCZOS)
        t = t.transpose(Image.FLIP_LEFT_RIGHT) if flip else t
        im.alpha_composite(t, (max(0, round((x - x0) * ppt - t.width / 2)),
                               max(0, min(im.height - t.height, round((y1 - y) * ppt - t.height * .96)))))
    return im, (x0, y0, x1, y1)


def willow(seed, size=240, q=3):
    """A big weeping willow; the trunk meets the ground 5 % above the bottom edge."""
    r = np.random.default_rng(seed)
    n = size * q
    im = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    cx, by = n / 2, n * .95
    sd = Image.new("RGBA", im.size, (0, 0, 0, 0))
    ImageDraw.Draw(sd).ellipse([cx - n * .36, by - n * .055, cx + n * .36, by + n * .045], fill=(20, 40, 10, 120))
    im.alpha_composite(sd.filter(ImageFilter.GaussianBlur(6)))
    d, tw = ImageDraw.Draw(im), n * .045
    d.polygon([(cx - tw, by - n * .5), (cx + tw * .9, by - n * .5), (cx + tw * 1.1, by - n * .06),
               (cx + tw * 2.4, by + n * .012), (cx, by - n * .005), (cx - tw * 2.3, by + n * .015),
               (cx - tw * 1.2, by - n * .06)], fill=rgb("#5d4226"), outline=rgb("#2f2112"))
    for _ in range(5):
        x = cx + r.uniform(-tw * .8, tw * .6)
        d.line([(x, by - n * .4), (x + r.uniform(-4, 4), by - n * .05)], fill=rgb("#443019"), width=3)
    locks = []
    for _ in range(46):
        a, lev = r.uniform(-1, 1), r.uniform(0, 1)           # lev 0 = top and back, 1 = low and front
        locks.append((lev, cx + a * n * (.17 + .22 * lev), n * (.10 + .36 * lev + .10 * a * a) + r.uniform(-5, 5), a))
    for lev, x, y, a in sorted(locks):
        w = n * r.uniform(.055, .085)
        ln = min(n * r.uniform(.30, .42), by - n * .03 - y - abs(1 - abs(a)) * n * .07)
        if ln < n * .1:
            continue
        strands = []
        for i in range(15):
            u = (i / 14 * 2 - 1) + r.uniform(-.1, .1)
            m = ln * (1 - .28 * u * u) * r.uniform(.82, 1.05)
            ph = r.uniform(0, 6)
            strands.append([(x + u * w * min(1, t * 3.2) ** .55 + math.sin(ph + t * 6) * 2.2 * t,
                             y - w * .55 * (1 - u * u) * math.sin(min(1, t * 4) * math.pi / 2) + m * max(0, t - .02) ** 1.15)
                            for t in np.linspace(0, 1, 13)])
        for p in strands:
            d.line(p, fill=rgb("#3f5a14") + (255,), width=int(q * 3.4), joint="curve")
        shade = r.uniform(-.06, .1) + .10 * (1 - lev)
        for p in strands:
            for j in range(12):
                t = j / 11
                c = mix(rgb("#dbe15a"), rgb("#9fb52f"), min(1, t * 1.7))
                c = mix(c, rgb("#66861f"), max(0, (t - .45) * 1.6))
                c = tuple(max(0, min(255, int(v * (1 + shade + r.uniform(-.07, .07))))) for v in c) + (255,)
                (xa, ya), (xb, yb) = p[j], p[j + 1]
                d.line([(xa, ya), (xb, yb)], fill=c, width=int(q * r.uniform(1.1, 1.9)))
                if r.random() < .5:
                    d.line([(xb, yb), (xb + r.choice([-1, 1]) * q * 2.2, yb + q * 3)], fill=c, width=q)
    return im


# MARK: - Build

def build():
    """Writes the textures; returns the nodes that show them."""
    nodes = []

    def save(tex, im):
        im.save(os.path.join(TEX_DIR, tex + ".png"), optimize=True)
        return im.size

    def node(name, tex, tex_px, pos, size, z=0, cls=None, flip=False):
        nodes.append(dict(name=name, texture=tex, px=tex_px, pos=[round(v, 1) for v in pos], size=[round(v, 1) for v in size],
                          z=z, cls=cls, flip=flip))

    def place(name, tex, im, box, **kw):
        node(name, tex, save(tex, im), ((box[0] + box[2]) / 2, (box[1] + box[3]) / 2), (box[2] - box[0], box[3] - box[1]), **kw)

    pond, water = draw_pond()
    wood = draw_pier()
    pier_im = finish_pier(wood)
    beds = grow_reeds(water, wood)
    draw_dry_grass(pond)
    half = (W // 2, H // 2)
    place("Lake", "map_pond", pond.resize(half, Image.LANCZOS), BOX, z=-80)

    # Only there for its shape: the animals can't enter it. The pier is cut out so they can walk onto it.
    wet = ImageChops.subtract(water, wood.split()[3].point(lambda v: 255 if v else 0))
    shape = Image.new("RGBA", (W, H), (36, 92, 124, 0))
    shape.putalpha(wet)
    place("Lake Water", "map_pond_water", shape.resize((W // OUT, H // OUT), Image.BOX), BOX, z=-81, cls="WaterNode")

    crop = tuple(int(v) for v in px((PIER_BOX[0], PIER_BOX[3])) + px((PIER_BOX[2], PIER_BOX[1])))
    im = pier_im.crop(crop)
    place("Pier", "map_pier", im.resize((im.width // 2, im.height // 2), Image.LANCZOS), PIER_BOX, z=-79)

    strips = []
    for bed, plants in sorted(beds.items()):
        top = max(p[1] for p in plants)
        depth = top - min(p[1] for p in plants)
        n = max(1, round(depth / REED_BAND))
        for k in range(n):
            part = [p for p in plants if min(n - 1, int((top - p[1]) / (depth / n))) == k]
            if part:
                strips.append(reed_strip(part))
    for k, (im, box) in enumerate(strips):
        place("Reeds", "map_reedbed_%d" % k, im, box, cls="DepthSortedNode")

    lamp = Image.open(os.path.join(TEX_DIR, "map_lamp.png")).size
    for x, y in LAMPS:
        node("Lamp", "map_lamp", lamp, (x, y + LAMP_SIZE[1] * .47), LAMP_SIZE, cls="DepthSortedNode")
    for k in range(4):
        save("map_willow_big_%d" % k, willow(k + 1))
    for k, (x, y, h) in enumerate(WILLOWS):
        node("Willow", "map_willow_big_%d" % (k % 4), (720, 720), (x, y + h * .45), (h, h), cls="WillowNode", flip=k % 2 == 1)
    return nodes


if __name__ == "__main__":
    print(json.dumps(build(), indent=1))
