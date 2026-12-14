"""The grass bank the open-air theatre stands on, after the photo of the real one.

    python3 Tools/map_art/theater_hill.py

Writes Assets/Textures/TheaterHill.png and prints where its node stands in
Theater.sks. The hill is drawn in the theatre's own texture space (the 665 x 536
canvas of TheaterNoColBottom and friends): the stage and the shell sit on a flat
top, the front slope runs down at the angle of the two stairs, and the other
sides fall gently into the lawn.

Its grass is the map's own grass from under the theatre, so the foot of the hill
melts into the lawn. The theatre's place is read from LakeLevel.sks: after
moving the theatre far, rerun this to match the grass again.
"""
import math
import os
import plistlib

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
GAME = os.path.normpath(os.path.join(HERE, "..", "..", "DeerAdventure", "GameV2"))
TEX_DIR = os.path.join(GAME, "Assets", "Textures")
LEVEL = os.path.join(GAME, "Scenes", "Levels", "LakeLevel.sks")

TEX_W, TEX_H = 665, 536      # the theatre textures; the hill uses their pixel grid
PPT = 2                      # hill pixels per theatre-texture pixel
SS = 2                       # drawn at twice that, then reduced
K = PPT * SS
CANVAS = (-400, -20, 1260, 700)                # drawing area in theatre-texture px (x0, y0, x1, y1)
W, H = (CANVAS[2] - CANVAS[0]) * K, (CANVAS[3] - CANVAS[1]) * K

# MARK: - Shape
# The theatre art in a simple 3D frame: u runs along the stage front, v goes back
# from it, height goes up. Measured on the stairs and the shell of the textures.

EX = np.array([0.9497, 0.3135])                # one step of u on the texture
EY = np.array([0.861, -0.509])                 # one step of v
ORIGIN = np.array([80.0, 336.0])               # u = v = 0 on the lawn; the left stair starts above it
HEIGHT = 51.0                                  # the stage edge above the lawn
TOP = (-70.0, 520.0, 0.0, 180.0)               # flat top: u from, u to, v from (stage front), v to
RUN_FRONT = 91.0                               # front slope, as long as the stairs
RUN_SIDES = 280.0                              # left and right: gentle
RUN_BACK = 220.0
KNEE = 0.6                                     # straight slope, then it eases into the lawn
SHOULDER = 0.15                                # rounded crest
LIGHT = np.array([-0.42, 0.5, 0.76])           # from the back left, above
SHADE = 1.25                                   # how dark the slopes turned from the light get


def height(u, v):
    du = np.where(u < TOP[0], (TOP[0] - u) / RUN_SIDES, np.where(u > TOP[1], (u - TOP[1]) / RUN_SIDES, 0))
    dv = np.where(v < TOP[2], (TOP[2] - v) / RUN_FRONT, np.where(v > TOP[3], (v - TOP[3]) / RUN_BACK, 0))
    t = np.clip(np.sqrt(du ** 2 + dv ** 2), 0, 1)          # 0 on the top, 1 at the foot
    c = 2 / (1 + KNEE)
    g = np.where(t <= KNEE, c * t, c * KNEE + c * (t - KNEE) - c * (t - KNEE) ** 2 / (2 * (1 - KNEE)))
    gs = c * SHOULDER / 2
    g = np.where(t < SHOULDER, c * t * t / (2 * SHOULDER), g - gs) / (1 - gs)
    return HEIGHT * (1 - g), t


def surface():
    """Splat the height field onto the canvas, nearest point wins: slope (t) and light per pixel."""
    light = LIGHT / np.linalg.norm(LIGHT)
    step = 1.0 / (K * 2)
    us = np.arange(TOP[0] - RUN_SIDES - 4, TOP[1] + RUN_SIDES + 4, step, dtype=np.float32)
    vs = np.arange(TOP[2] - RUN_FRONT - 4, TOP[3] + RUN_BACK + 4, step, dtype=np.float32)
    depth = np.full(W * H, -1e9, np.float32)
    lit = np.ones(W * H, np.float32)
    slope = np.ones(W * H, np.float32)
    for i in range(0, len(vs), 400):
        u, v = np.meshgrid(us, vs[i:i + 400])
        h, t = height(u, v)
        keep = t < 1
        u, v, h, t = u[keep], v[keep], h[keep], t[keep]
        if not len(u):
            continue
        hu = (height(u + 0.5, v)[0] - height(u - 0.5, v)[0])
        hv = (height(u, v + 0.5)[0] - height(u, v - 0.5)[0])
        nz = 1 / np.sqrt(hu ** 2 + hv ** 2 + 1)
        lam = ((-hu * light[0] - hv * light[1] + light[2]) * nz * 0.5 + 0.5) / (light[2] * 0.5 + 0.5)
        shade = np.minimum(1 + SHADE * (lam - 1), 1.0)
        x = np.round((ORIGIN[0] + u * EX[0] + v * EY[0] - CANVAS[0]) * K).astype(np.int64)
        y = np.round((ORIGIN[1] + u * EX[1] + v * EY[1] - h - CANVAS[1]) * K).astype(np.int64)
        d = (u * EX[1] + v * EY[1]).astype(np.float32)
        ok = (x >= 0) & (x < W) & (y >= 0) & (y < H)
        idx, d, shade, t = (y * W + x)[ok], d[ok], shade[ok], t[ok]
        order = np.lexsort((d, idx))
        s = idx[order]
        pick = order[np.r_[s[1:] != s[:-1], True]]
        j = idx[pick]
        closer = d[pick] > depth[j]
        j, pick = j[closer], pick[closer]
        depth[j], lit[j], slope[j] = d[pick], shade[pick], t[pick]
    cover = Image.fromarray(((depth > -1e8) * 255).astype(np.uint8).reshape(H, W))
    cover = np.array(cover.filter(ImageFilter.MaxFilter(3)).filter(ImageFilter.MinFilter(3))) / 255.0
    return cover, lit.reshape(H, W), slope.reshape(H, W)


# MARK: - Grass

def theater_place():
    """Position and scale of the Theater node in the level."""
    p = plistlib.load(open(LEVEL, "rb"))
    o = p["$objects"]
    r = lambda x: o[x.data] if isinstance(x, plistlib.UID) else x
    for n in o:
        if isinstance(n, dict) and "_name" in n and r(n["_name"]) == "Theater":
            x, y = (float(a) for a in r(r(n["_position"])["NS.pointval"]).strip("{}").split(","))
            return (x, y), float(r(n["_xScale"]))
    raise SystemExit("no Theater node in " + LEVEL)


def lawn():
    """The map's grass tiles under the canvas, as they lie in the level."""
    (tx, ty), sc = theater_place()
    ppw = K / sc                                   # canvas px per map point
    left = tx + (CANVAS[0] - TEX_W / 2) * sc
    top = ty - (CANVAS[1] - TEX_H / 2) * sc
    img = Image.new("RGB", (W, H))
    tiles = {}
    for j in range(8):                             # same 12 x 8 grid as build_map.py
        for i in range(12):
            cx, cy = -1408 + 256 * i, -896 + 256 * j
            px, py = (cx - 128.5 - left) * ppw, (top - cy - 128.5) * ppw
            size = round(257 * ppw)
            if px > W or py > H or px + size < 0 or py + size < 0:
                continue
            name = "map_grass_%d%d" % (1 if j % 2 == 0 else 0, i % 2)
            if name not in tiles:
                tiles[name] = Image.open(os.path.join(TEX_DIR, "Map", name + ".png")).convert("RGB").resize((size, size), Image.LANCZOS)
            img.paste(tiles[name], (int(px), int(py)))
    return np.array(img).astype(np.float32) / 255


# MARK: - Paint

def contact_shadow(slope):
    """Under the stage plank and to the lower right of the stairs."""
    bottom = Image.open(os.path.join(TEX_DIR, "TheaterNoColBottom.png")).convert("RGBA").split()[3]
    m = Image.new("L", (CANVAS[2] - CANVAS[0], CANVAS[3] - CANVAS[1]), 0)
    m.paste(bottom, (-CANVAS[0], -CANVAS[1]))
    m = m.resize((W, H), Image.BILINEAR)
    moved = Image.new("L", m.size, 0)
    moved.paste(m, (7 * K, 4 * K))
    moved = np.array(moved.filter(ImageFilter.GaussianBlur(3.5 * K))) / 255.0
    return np.clip(moved - np.array(m) / 255.0, 0, 1) * 0.3 * (slope < 1)


def strokes(col, cover, slope, rng):
    """Blades of grass along the fall line, and a fringe on the crest."""
    gy, gx = np.gradient(slope)
    gn = np.hypot(gx, gy) + 1e-9
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)

    def rgba(c, a):
        return tuple(int(v) for v in np.clip(c * 255, 0, 255)) + (int(255 * a),)

    spots = np.argwhere((slope > 0.02) & (slope < 0.88) & (cover > 0.5))
    for y, x in spots[rng.choice(len(spots), int(len(spots) / (K * K) / 8), replace=False)]:
        dx, dy = gx[y, x] / gn[y, x], gy[y, x] / gn[y, x]
        ln = rng.uniform(4, 9) * K * (1 - slope[y, x] * 0.5)
        jx, jy = rng.normal(0, 0.18, 2)
        tone = rng.uniform(0.72, 0.88) if rng.random() < 0.65 else rng.uniform(1.12, 1.25)
        draw.line([(x, y), (x + (dx + jx) * ln, y + (dy + jy) * ln)],
                  fill=rgba(col[y, x] * tone, rng.uniform(0.35, 0.65)), width=max(1, int(K * rng.uniform(0.7, 1.2))))
    crest = np.argwhere((slope > 0.0) & (slope < 0.035) & (cover > 0.5))
    for y, x in crest[rng.choice(len(crest), int(len(crest) / (K * K) / 6), replace=False)]:
        dx, dy = gx[y, x] / gn[y, x], gy[y, x] / gn[y, x]
        ln = rng.uniform(3, 6) * K
        a = rng.normal(0, 0.5)
        tip = (x + (dx * math.cos(a) - dy * math.sin(a)) * ln, y + (dx * math.sin(a) + dy * math.cos(a)) * ln - K)
        draw.line([(x, y), tip], fill=rgba(col[y, x] * rng.uniform(0.85, 1.12), rng.uniform(0.4, 0.7)), width=max(1, int(K * 0.9)))
    s = np.array(layer).astype(np.float32) / 255
    return col * (1 - s[..., 3:]) + s[..., :3] * s[..., 3:]


def build():
    rng = np.random.default_rng(7)
    cover, lit, slope = surface()
    grass = lawn()
    # even out the big light and dark patches of the lawn on the slopes, keep the blades
    low = np.array(Image.fromarray((grass * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(22 * K))).astype(np.float32) / 255
    even = np.clip(grass - low + low[cover > 0.5].mean(0), 0, 1)
    w = np.clip((0.95 - slope) / 0.3, 0, 1)[..., None]
    col = (grass * (1 - w) + even * w) * lit[..., None]
    rim = np.clip(1 - np.abs(slope - 0.06) / 0.08, 0, 1) * (slope > 0) * 0.07          # light on the crest
    crease = np.clip(1 - np.abs(slope - 0.93) / 0.12, 0, 1) * 0.10                    # dark where it meets the lawn
    col = col * (1 + rim[..., None]) * (1 - crease[..., None])
    col = np.clip(col * (1 - contact_shadow(slope)[..., None]), 0, 1)
    col = strokes(col, cover, slope, rng)
    alpha = cover * np.clip((1 - slope) / 0.18, 0, 1)
    img = Image.fromarray((np.dstack([col, alpha]) * 255).astype(np.uint8), "RGBA").resize((W // SS, H // SS), Image.LANCZOS)
    box = img.getbbox()
    img = img.crop(box)
    img.save(os.path.join(TEX_DIR, "TheaterHill.png"), optimize=True)
    x0, y0 = CANVAS[0] + box[0] / PPT, CANVAS[1] + box[1] / PPT
    w, h = img.width / PPT, img.height / PPT
    print("TheaterHill.png %dx%d" % img.size)
    print("Theater.sks node: position (%.1f, %.1f) size (%.1f, %.1f)" % (x0 + w / 2 - TEX_W / 2, TEX_H / 2 - (y0 + h / 2), w, h))


if __name__ == "__main__":
    build()
