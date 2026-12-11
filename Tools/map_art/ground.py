"""Tileable ground textures: grass tiles, ocean and beach bands, road pieces."""
import math

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

import paint
from paint import fbm, rgb

GRASS_DARK = rgb("#4f8a2a")
GRASS_MID = rgb("#6fa83a")
GRASS_LIGHT = rgb("#93c04e")
GRASS_SUN = rgb("#b3cf5a")


def _ramp(t, stops):
    """Piecewise-linear colour ramp; t is (H, W), stops [(pos, rgb), ...]."""
    out = np.zeros(t.shape + (3,), np.float32)
    for (p0, c0), (p1, c1) in zip(stops[:-1], stops[1:]):
        m = (t >= p0) & (t <= p1)
        u = ((t - p0) / max(p1 - p0, 1e-6))[..., None]
        out = np.where(m[..., None], c0 * (1 - u) + c1 * u, out)
    out = np.where((t < stops[0][0])[..., None], stops[0][1], out)
    return np.where((t > stops[-1][0])[..., None], stops[-1][1], out)


def _wrap_offsets(x, y, w, h, margin):
    offs = [(0, 0)]
    for dx in (-w, 0, w):
        for dy in (-h, 0, h):
            if (dx, dy) != (0, 0) and -margin < x + dx < w + margin and -margin < y + dy < h + margin:
                offs.append((dx, dy))
    return offs


def grass_field(size, rng, blades=True, flowers=True):
    """Periodic grass texture of `size` px (square). Returns an RGB PIL image."""
    s2 = size * 2
    t = fbm(s2, s2, (3, 3), 5, rng)
    t2 = fbm(s2, s2, (8, 8), 3, rng)
    tone = np.clip((t - 0.5) * 0.95 + 0.5 + (t2 - 0.5) * 0.75, 0, 1)
    base = _ramp(tone, [(0.1, GRASS_DARK), (0.45, GRASS_MID), (0.75, GRASS_LIGHT), (0.95, GRASS_SUN)])
    img = Image.fromarray((np.clip(base, 0, 1) * 255).astype(np.uint8), "RGB")
    if blades:
        d = ImageDraw.Draw(img)
        n = int(size * size / 26)
        for _ in range(n):
            x, y = rng.random() * s2, rng.random() * s2
            local = tone[int(y) % s2, int(x) % s2]
            ln = rng.uniform(5, 13)
            ang = rng.normal(0, 0.35) - math.pi / 2
            light = rng.random() < 0.55
            c = (GRASS_LIGHT if light else GRASS_DARK) * (0.85 + 0.3 * local) + rng.normal(0, 0.03, 3)
            col = tuple(int(v) for v in np.clip(c, 0, 1) * 255)
            for dx, dy in _wrap_offsets(x, y, s2, s2, 30):
                x0, y0 = x + dx, y + dy
                d.line([(x0, y0), (x0 + math.cos(ang) * ln, y0 + math.sin(ang) * ln)], fill=col, width=2)
    if flowers:
        d = ImageDraw.Draw(img)
        for _ in range(int(size * size / 9000)):
            x, y = rng.random() * s2, rng.random() * s2
            col = [(250, 250, 240), (255, 230, 90), (250, 200, 220)][rng.integers(3)]
            for k in range(rng.integers(1, 4)):
                fx, fy = x + rng.normal(0, 6), y + rng.normal(0, 6)
                r = rng.uniform(2.0, 3.2)
                for dx, dy in _wrap_offsets(fx, fy, s2, s2, 8):
                    d.ellipse([fx + dx - r, fy + dy - r, fx + dx + r, fy + dy + r], fill=col)
                    d.ellipse([fx + dx - 0.9, fy + dy - 0.9, fx + dx + 0.9, fy + dy + 0.9], fill=(240, 190, 60))
    return img.resize((size, size), Image.LANCZOS)


def grass_tiles(tile_px, grid, rng):
    """Cut a periodic field into grid x grid seamless tiles."""
    field = grass_field(tile_px * grid, rng)
    return [[field.crop((c * tile_px, r * tile_px, (c + 1) * tile_px, (r + 1) * tile_px))
             for c in range(grid)] for r in range(grid)]


# MARK: - Coast

WATER_DEEP = rgb("#1f6fa8")
WATER_MID = rgb("#2a8fbf")
WATER_SHALLOW = rgb("#53c3cf")
FOAM = rgb("#f4fbfb")
SAND = rgb("#ecd7a0")
SAND_DARK = rgb("#d6b77a")
SAND_WET = rgb("#c9a96c")


def _profile(width, period_px, rng, amp, harmonics=4):
    """Periodic 1-D wiggle sampled at `width` px (period = width)."""
    x = np.arange(width) / width * 2 * math.pi
    out = np.zeros(width)
    for k in range(1, harmonics + 1):
        out += rng.normal(0, 1) / k ** 1.2 * np.sin(k * x + rng.random() * 2 * math.pi)
    return out / np.abs(out).max() * amp


def ocean_strip(width_pt, height_pt, ppt, rng):
    """Water from the top down to a wavy shoreline with foam; transparent below.

    Returns (image, waterline_pt) where waterline is the shoreline depth from the
    top per final pixel column, in points. The strip is periodic horizontally.
    """
    w, h = int(width_pt * ppt), int(height_pt * ppt)
    line = height_pt - 70 + _profile(w, w, rng, 34)          # pt from top
    yy = np.arange(h)[:, None] / ppt
    depth = (line[None, :] - yy)                             # pt above the shoreline
    n = fbm(h, w, (3, 6), 4, rng)
    t = np.clip(depth / 260.0 + (n - 0.5) * 0.25, 0, 1)
    col = np.where((t < 0.25)[..., None],
                   WATER_SHALLOW + (WATER_MID - WATER_SHALLOW) * (t / 0.25)[..., None],
                   WATER_MID + (WATER_DEEP - WATER_MID) * ((t - 0.25) / 0.75)[..., None])
    # shallow water fades out over the sand
    alpha = np.clip(depth / 22.0, 0, 1) * 0.55 + np.clip(depth / 60.0, 0, 1) * 0.45
    img = np.dstack([col, alpha]).astype(np.float32)
    pil = Image.fromarray((np.clip(img, 0, 1) * 255).astype(np.uint8), "RGBA")

    # Waves: soft light crests that wrap around horizontally.
    over = Image.new("RGBA", (w * 2, h * 2), (0, 0, 0, 0))
    d = ImageDraw.Draw(over)
    for _ in range(int(w * h / 1400)):
        x, y = rng.random() * w, rng.random() * h
        dep = line[int(x) % w] - y / ppt
        if dep < 25:
            continue
        ln = rng.uniform(10, 34) * ppt / 1.5
        a = int(np.clip(rng.uniform(60, 140) * (0.6 + 0.4 * min(1, dep / 200)), 0, 255))
        pts = [(x + i * ln / 6, y + math.sin(i / 6 * math.pi) * -2.5) for i in range(7)]
        for dx in (-w, 0, w):
            d.line([((px + dx) * 2, py * 2) for px, py in pts], fill=(225, 245, 250, a), width=3)
    for _ in range(int(w * h / 6000)):  # sparkles
        x, y = rng.random() * w, rng.random() * h
        if line[int(x) % w] - y / ppt < 30:
            continue
        r = rng.uniform(1.2, 2.4)
        for dx in (-w, 0, w):
            d.ellipse([(x + dx - r) * 2, (y - r * 0.6) * 2, (x + dx + r) * 2, (y + r * 0.6) * 2], fill=(255, 255, 255, 200))
    over = over.resize((w, h), Image.LANCZOS)
    pil = Image.alpha_composite(pil, over)

    # Wet sand just below the waterline (stays below the 0.5 collision alpha).
    below = -depth
    wet = np.clip(1 - below / 26.0, 0, 1) * (below > -2)
    wet_img = np.dstack([np.broadcast_to(SAND_WET * 0.82, (h, w, 3)), wet * 0.45]).astype(np.float32)
    pil = Image.alpha_composite(Image.fromarray((np.clip(wet_img, 0, 1) * 255).astype(np.uint8), "RGBA"), pil)

    # Foam: an uneven soft band with bubbles, plus a fainter line further out.
    foam = Image.new("RGBA", (w * 2, h * 2), (0, 0, 0, 0))
    d = ImageDraw.Draw(foam)
    thick = 2.5 + 2.5 * fbm(1, w, (1, 18), 3, rng)[0]
    wob = _profile(w, w, rng, 3, 8)
    for x in range(w):
        y = (line[x] + wob[x] - 1.0) * ppt
        r = thick[x] * ppt
        d.ellipse([(x - r * 0.7) * 2, (y - r) * 2, (x + r * 0.7) * 2, (y + r * 0.6) * 2], fill=(244, 251, 251, 225))
    for _ in range(int(w / ppt * 1.4)):
        x = rng.random() * w
        y = (line[int(x)] - rng.uniform(1, 10)) * ppt
        r = rng.uniform(0.8, 2.2) * ppt
        for dx in (-w, 0, w):
            d.ellipse([(x + dx - r) * 2, (y - r * 0.7) * 2, (x + dx + r) * 2, (y + r * 0.7) * 2], fill=(244, 251, 251, 190))
    wob2 = _profile(w, w, rng, 5, 7)
    pts = [(x * 2, (line[x % w] - 16 + wob2[x % w]) * ppt * 2) for x in range(-4, w + 5, 3)]
    d.line(pts, fill=(235, 248, 250, 110), width=int(3 * ppt * 2), joint="curve")
    foam = foam.resize((w, h), Image.LANCZOS).filter(ImageFilter.GaussianBlur(0.5))
    pil = Image.alpha_composite(pil, foam)
    return pil, line


def sand_strip(width_pt, height_pt, ppt, rng, grass_tiles):
    """Beach sand, periodic horizontally: wet at the top, a ragged grassy edge at the bottom."""
    w, h = int(width_pt * ppt), int(height_pt * ppt)
    edge = height_pt - 46 + _profile(w, w, rng, 22)            # sand ends here (pt from top)
    yy = np.arange(h)[:, None] / ppt
    n = fbm(h, w, (4, 8), 5, rng)
    grain = rng.random((h, w)).astype(np.float32)
    tone = np.clip((n - 0.5) * 1.6 + 0.5, 0, 1)
    col = SAND_DARK + (SAND - SAND_DARK) * tone[..., None]
    col = col * (0.95 + 0.1 * grain[..., None])
    wet = np.clip(1 - yy / 70.0, 0, 1)[..., None] ** 1.5      # darker under the surf
    col = col * (1 - wet) + SAND_WET * wet
    ragged = edge[None, :] + (fbm(h, w, (2, 24), 3, rng) - 0.5) * 18
    alpha = np.clip((ragged - yy) * ppt / 3.0, 0, 1)
    img = Image.fromarray((np.dstack([np.clip(col, 0, 1), alpha]) * 255).astype(np.uint8), "RGBA")

    d = ImageDraw.Draw(img)
    for _ in range(int(w * h / 1800)):                          # pebbles and shell bits
        x, y = rng.random() * w, rng.random() * h
        if y / ppt > edge[int(x)] - 6 or y / ppt < 50:
            continue
        r = rng.uniform(0.8, 2.0) * ppt / 2
        c = [(205, 180, 140), (240, 232, 215), (180, 160, 130), (232, 200, 190)][rng.integers(4)]
        d.ellipse([x - r, y - r * 0.7, x + r, y + r * 0.7], fill=c + (255,))

    # Grass blades leaning over the sand edge.
    tufts = Image.new("RGBA", (w * 2, h * 2), (0, 0, 0, 0))
    d = ImageDraw.Draw(tufts)
    for _ in range(int(w / ppt * 3.2)):
        x = rng.random() * w
        y = (edge[int(x)] + rng.uniform(-6, 10)) * ppt
        for _ in range(rng.integers(3, 8)):
            ln = rng.uniform(6, 15) * ppt
            ang = -math.pi / 2 + rng.normal(0, 0.45)
            c = (GRASS_MID if rng.random() < 0.6 else GRASS_DARK) * rng.uniform(0.9, 1.1)
            col = tuple(int(v) for v in np.clip(c, 0, 1) * 255) + (255,)
            bx = x + rng.normal(0, 3 * ppt)
            for dx in (-w, 0, w):
                d.line([((bx + dx) * 2, y * 2), ((bx + dx + math.cos(ang) * ln) * 2, (y + math.sin(ang) * ln) * 2)],
                       fill=col, width=int(2.2 * ppt))
    tufts = tufts.resize((w, h), Image.LANCZOS)
    return Image.alpha_composite(img, tufts), edge


# MARK: - Road

DIRT = rgb("#c9a46b")
DIRT_DARK = rgb("#a9824d")
DIRT_LIGHT = rgb("#dcbf8a")


def road_piece(width_pt, length_pt, ppt, rng):
    """A segment of rural dirt road running along the image's vertical axis.

    Edges are ragged and the two ends fade out, so overlapping pieces laid
    along a curve blend into one continuous road.
    """
    w, h = int(width_pt * ppt), int(length_pt * ppt)
    xs = (np.arange(w) + 0.5) / ppt - width_pt / 2                 # pt from centre line
    ys = (np.arange(h) + 0.5) / ppt
    n = fbm(h, w, (3, 2), 5, rng, periodic=False)
    n2 = fbm(h, w, (12, 6), 3, rng, periodic=False)
    tone = np.clip((n - 0.5) * 1.4 + 0.5 + (n2 - 0.5) * 0.5, 0, 1)
    col = DIRT_DARK + (DIRT_LIGHT - DIRT_DARK) * tone[..., None]
    X = np.broadcast_to(xs[None, :], (h, w))
    half = width_pt / 2
    edge_dark = np.clip(1 - (half - np.abs(X)) / 7.0, 0, 1)[..., None]
    col = col * (1 - 0.18 * edge_dark)
    for rut in (-half * 0.48, half * 0.48):                       # wheel ruts
        r = np.exp(-((X - rut) / 3.2) ** 2)[..., None]
        col = col * (1 - 0.16 * r)
    centre = np.exp(-(X / 4.5) ** 2) * np.clip((n2 - 0.35) * 2.2, 0, 1)
    col = col * (1 - centre[..., None] * 0.5) + GRASS_MID * centre[..., None] * 0.5
    ragged = half - 2.5 + (fbm(h, 2, (6, 1), 3, rng, periodic=False) - 0.5) * 9   # per side
    left = np.clip((X + ragged[:, :1]) * ppt / 2.5, 0, 1)
    right = np.clip((ragged[:, 1:] - X) * ppt / 2.5, 0, 1)
    fade = np.clip(np.minimum(ys, length_pt - ys) / (length_pt * 0.22), 0, 1)[:, None]
    fade = fade * fade * (3 - 2 * fade)
    alpha = left * right * fade
    img = Image.fromarray((np.dstack([np.clip(col, 0, 1), alpha]) * 255).astype(np.uint8), "RGBA")

    d = ImageDraw.Draw(img)
    for _ in range(int(width_pt * length_pt / 110)):              # pebbles
        x, y = rng.random() * w, rng.random() * h
        if alpha[int(y), int(x)] < 0.9:
            continue
        r = rng.uniform(0.5, 1.2) * ppt
        c = [(176, 150, 112), (205, 186, 150), (150, 128, 96)][rng.integers(3)]
        d.ellipse([x - r, y - r * 0.75, x + r, y + r * 0.75], fill=c + (255,))
    tufts = Image.new("RGBA", (w * 2, h * 2), (0, 0, 0, 0))
    d = ImageDraw.Draw(tufts)
    for _ in range(int(length_pt / 6)):                           # grass nibbling the edges
        side = rng.choice([-1, 1])
        y = rng.random() * h
        if fade[int(y), 0] < 0.6:
            continue
        x = (width_pt / 2 + side * (ragged[int(y), 0 if side < 0 else 1] - rng.uniform(0, 3))) * ppt
        for _ in range(rng.integers(2, 5)):
            ln = rng.uniform(4, 9) * ppt
            ang = -math.pi / 2 + rng.normal(0, 0.5) + side * -0.4
            c = (GRASS_MID if rng.random() < 0.6 else GRASS_DARK) * rng.uniform(0.9, 1.1)
            colr = tuple(int(v) for v in np.clip(c, 0, 1) * 255) + (255,)
            bx = x + rng.normal(0, 1.2 * ppt)
            d.line([(bx * 2, y * 2), ((bx + math.cos(ang) * ln) * 2, (y + math.sin(ang) * ln) * 2)],
                   fill=colr, width=int(1.8 * ppt * 2))
    return Image.alpha_composite(img, tufts.resize((w, h), Image.LANCZOS))
