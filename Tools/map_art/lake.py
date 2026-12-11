"""The pond from the references: a bean-shaped pool with a stone curb."""
import math

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from paint import fbm, rgb

# Outline in the unit box (y down), traced from the aerial reference: a big
# round lobe on the left, a dip in the top edge and a narrower right lobe.
OUTLINE = [(0.04, 0.40), (0.09, 0.15), (0.22, 0.04), (0.36, 0.06), (0.45, 0.20), (0.53, 0.33),
           (0.65, 0.37), (0.81, 0.35), (0.93, 0.40), (0.99, 0.56), (0.95, 0.76), (0.83, 0.92),
           (0.62, 0.99), (0.40, 0.94), (0.22, 0.82), (0.09, 0.67)]

WATER_DEEP = rgb("#174f73")
WATER = rgb("#22688f")
WATER_EDGE = rgb("#3a8a99")
STONE = rgb("#cfc0a0")
STONE_DARK = rgb("#8d7d5f")


def smooth_closed(pts, n_per=24):
    """Closed Catmull-Rom curve through `pts`."""
    out = []
    k = len(pts)
    for i in range(k):
        p0, p1, p2, p3 = (np.asarray(pts[(i + j) % k], float) for j in (-1, 0, 1, 2))
        for t in np.linspace(0, 1, n_per, endpoint=False):
            t2, t3 = t * t, t * t * t
            out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2
                              + (-p0 + 3 * p1 - 3 * p2 + p3) * t3))
    return np.array(out)


def resample_closed(pts, step):
    closed = np.vstack([pts, pts[:1]])
    seg = np.linalg.norm(np.diff(closed, axis=0), axis=1)
    cum = np.concatenate([[0], np.cumsum(seg)])
    n = max(8, int(cum[-1] / step))
    t = np.linspace(0, cum[-1], n, endpoint=False)
    return np.stack([np.interp(t, cum, closed[:, 0]), np.interp(t, cum, closed[:, 1])], axis=1)


def lake(width_pt, height_pt, ppt, rng, curb=12.0, margin=10.0):
    """Returns (image, shoreline points in pt relative to the image centre, y up)."""
    W, H = int(width_pt * ppt), int(height_pt * ppt)
    SS = 2
    inner_w, inner_h = width_pt - 2 * (curb + margin), height_pt - 2 * (curb + margin)
    shore = smooth_closed([(margin + curb + x * inner_w, margin + curb + y * inner_h) for x, y in OUTLINE])
    shore = resample_closed(shore, 2.0)                     # pt, y down

    def mask_of(poly, grow=0.0):
        im = Image.new("L", (W * SS, H * SS), 0)
        ImageDraw.Draw(im).polygon([(x * ppt * SS, y * ppt * SS) for x, y in poly], fill=255)
        if grow > 0:
            r = int(grow * ppt * SS)
            im = im.filter(ImageFilter.MaxFilter(2 * r + 1))
        return im

    # Water: deep in the middle, lighter and a little greener at the edges.
    water_m = np.asarray(mask_of(shore).resize((W, H), Image.BOX), np.float32) / 255
    depth = np.asarray(Image.fromarray((water_m * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(40 * ppt)), np.float32) / 255
    depth = np.clip((depth - 0.5) * 2.2, 0, 1)
    n = fbm(H, W, (3, 5), 4, rng, periodic=False)
    t = np.clip(depth + (n - 0.5) * 0.35, 0, 1)[..., None]
    col = WATER_EDGE + (WATER - WATER_EDGE) * np.clip(t * 2, 0, 1) + (WATER_DEEP - WATER) * np.clip(t * 2 - 1, 0, 1)
    # Trees on the north bank darken the water along the top edge.
    yy = np.arange(H)[:, None] / ppt
    top_edge = np.array([shore[np.argmin(np.abs(shore[:, 0] - x / ppt) + (shore[:, 1] > height_pt / 2) * 1e6), 1]
                         for x in range(W)])
    north = np.clip(1 - (yy - top_edge[None, :]) / 70.0, 0, 1) * water_m
    col = col * (1 - 0.35 * north[..., None]) + rgb("#1f4a3a") * 0.35 * north[..., None]
    img = Image.fromarray((np.dstack([np.clip(col, 0, 1), water_m]) * 255).astype(np.uint8), "RGBA")

    # Sky reflections (soft, blurred streaks) and a few ripples.
    refl = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(refl)
    for _ in range(int(width_pt * height_pt / 2600)):
        x, y = rng.random() * W, rng.random() * H
        if water_m[int(y), int(x)] < 1 or depth[int(y), int(x)] < 0.25:
            continue
        ln = rng.uniform(30, 90) * ppt
        th = rng.uniform(2, 5) * ppt
        d.ellipse([x - ln / 2, y - th / 2, x + ln / 2, y + th / 2], fill=int(rng.uniform(60, 140)))
    refl = np.asarray(refl.filter(ImageFilter.GaussianBlur(3 * ppt)), np.float32) / 255 * water_m
    sheen = np.dstack([np.broadcast_to(rgb("#bfe0ea"), (H, W, 3)), refl * 0.55])
    img = Image.alpha_composite(img, Image.fromarray((np.clip(sheen, 0, 1) * 255).astype(np.uint8), "RGBA"))
    over = Image.new("RGBA", (W * SS, H * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(over)
    for _ in range(int(width_pt * height_pt / 5200)):
        x, y = rng.random() * W, rng.random() * H
        if water_m[int(y), int(x)] < 1 or depth[int(y), int(x)] < 0.1:
            continue
        r = rng.uniform(5, 10) * ppt * SS
        d.arc([x * SS - r, y * SS - r * 0.4, x * SS + r, y * SS + r * 0.4], 205, 335, fill=(215, 238, 244, 95),
              width=int(1.1 * ppt * SS))
    img = Image.alpha_composite(img, over.resize((W, H), Image.LANCZOS))

    # Stone curb: a soft shadow on the water, then stones laid along the shore.
    def band(inner, outer):
        m = mask_of(_offset(shore, outer))
        hole = mask_of(_offset(shore, inner))
        a = (np.asarray(m, np.float32) - np.asarray(hole, np.float32)) / 255
        return Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8), "L").filter(ImageFilter.GaussianBlur(1.5 * ppt * SS))

    curb_layer = Image.new("RGBA", (W * SS, H * SS), (0, 0, 0, 0))
    shadow = band(-7, 1)                                      # curb shadow on the water
    rim = band(curb - 1, curb + 4)                            # trampled grass around the curb
    curb_layer.paste((10, 32, 42, 255), mask=shadow.point(lambda v: v * 0.42))
    curb_layer.paste((62, 84, 44, 255), mask=rim.point(lambda v: v * 0.45))
    d = ImageDraw.Draw(curb_layer)
    center_line = _offset(shore, curb * 0.5 + 0.5)
    _stones(d, center_line, curb, ppt * SS, rng)
    img = Image.alpha_composite(img, curb_layer.resize((W, H), Image.LANCZOS))

    shore_up = [(x - width_pt / 2, height_pt / 2 - y) for x, y in shore]
    return img, shore_up


def _offset(poly, dist):
    """Offset a closed polygon (y down, clockwise on screen) outward by `dist`."""
    prev = np.roll(poly, 1, axis=0)
    nxt = np.roll(poly, -1, axis=0)
    tang = nxt - prev
    tang /= np.linalg.norm(tang, axis=1, keepdims=True)
    normal = np.stack([tang[:, 1], -tang[:, 0]], axis=1)
    centroid = poly.mean(axis=0)
    if np.mean(np.sum((poly - centroid) * normal, axis=1)) < 0:
        normal = -normal
    return poly + normal * dist


def _stones(d, line, curb, scale, rng):
    seg = np.linalg.norm(np.diff(np.vstack([line, line[:1]]), axis=0), axis=1)
    cum = np.concatenate([[0], np.cumsum(seg)])
    total = cum[-1]
    s = 0.0
    while s < total - 6:
        ln = rng.uniform(15, 23)
        a, b = s, min(s + ln, total)
        s += ln + rng.uniform(1.0, 1.8)
        ia, ib = np.searchsorted(cum, [a, b])
        p0, p1 = line[min(ia, len(line) - 1)], line[min(ib, len(line) - 1)]
        tang = (p1 - p0) / (np.linalg.norm(p1 - p0) + 1e-6)
        nrm = np.array([-tang[1], tang[0]])
        wid = curb * rng.uniform(0.85, 1.0) / 2
        quad = [p0 + nrm * wid, p1 + nrm * wid, p1 - nrm * wid, p0 - nrm * wid]

        def poly(q, inset):
            c = np.mean(q, axis=0)
            q = [c + (pt - c) * (1 - inset) for pt in q]
            out = []
            for i in range(4):  # chamfer the corners
                a, b, cnext = q[i - 1], q[i], q[(i + 1) % 4]
                out += [b + (a - b) * 0.18, b + (cnext - b) * 0.18]
            return [tuple(pt * scale) for pt in out]

        base = STONE * rng.uniform(0.86, 1.06)
        lit = np.clip(base * 1.12 + 0.03, 0, 1)
        d.polygon(poly(quad, -0.06), fill=tuple(int(v * 255) for v in STONE_DARK) + (255,))
        d.polygon(poly(quad, 0.02), fill=tuple(int(v * 255) for v in np.clip(base * 0.9, 0, 1)) + (255,))
        top = [quad[0] * 0.55 + quad[3] * 0.45, quad[1] * 0.55 + quad[2] * 0.45, quad[1], quad[0]]
        d.polygon(poly(top, 0.12), fill=tuple(int(v * 255) for v in lit) + (255,))
