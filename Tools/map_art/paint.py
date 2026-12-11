"""Tiny painting toolkit for cartoon map art.

A Canvas holds float32 premultiplied RGBA (H, W, 4) at SS x the final size and
is box-filtered down when saved. Shapes are rasterised into small Patches
(mask + offset) so drawing cost scales with the shape, not the canvas.
Coordinates are final-image pixels, y pointing down.
"""
import math

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

SS = 2  # supersampling factor


def rgb(hex_or_tuple):
    if isinstance(hex_or_tuple, str):
        h = hex_or_tuple.lstrip("#")
        return np.array([int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)], np.float32)
    return np.asarray(hex_or_tuple, np.float32)


def mix(a, b, t):
    return rgb(a) * (1 - t) + rgb(b) * t


class Patch:
    """A soft mask covering canvas pixels [y0:y0+h, x0:x0+w] (working resolution)."""

    def __init__(self, m, x0, y0):
        self.m, self.x0, self.y0 = m, x0, y0

    @property
    def empty(self):
        return self.m.size == 0

    def grown(self, r):
        """Dilated copy (r in working px), with a little softening."""
        r = max(1, int(round(r)))
        pad = r + 2
        m = np.pad(self.m, pad)
        im = Image.fromarray((np.clip(m, 0, 1) * 255).astype(np.uint8), "L")
        im = im.filter(ImageFilter.MaxFilter(2 * r + 1)).filter(ImageFilter.GaussianBlur(0.6))
        return Patch(np.asarray(im, np.float32) / 255.0, self.x0 - pad, self.y0 - pad)

    def blurred(self, r):
        pad = int(r * 3) + 1
        m = np.pad(self.m, pad)
        im = Image.fromarray((np.clip(m, 0, 1) * 255).astype(np.uint8), "L").filter(ImageFilter.GaussianBlur(r))
        return Patch(np.asarray(im, np.float32) / 255.0, self.x0 - pad, self.y0 - pad)

    def times(self, other):
        """Intersection (multiply) with another patch, keeping this patch's frame."""
        out = np.zeros_like(self.m)
        ys0, xs0 = max(self.y0, other.y0), max(self.x0, other.x0)
        ys1 = min(self.y0 + self.m.shape[0], other.y0 + other.m.shape[0])
        xs1 = min(self.x0 + self.m.shape[1], other.x0 + other.m.shape[1])
        if ys1 > ys0 and xs1 > xs0:
            out[ys0 - self.y0:ys1 - self.y0, xs0 - self.x0:xs1 - self.x0] = (
                self.m[ys0 - self.y0:ys1 - self.y0, xs0 - self.x0:xs1 - self.x0]
                * other.m[ys0 - other.y0:ys1 - other.y0, xs0 - other.x0:xs1 - other.x0])
        return Patch(out, self.x0, self.y0)

    def union(self, other):
        x0, y0 = min(self.x0, other.x0), min(self.y0, other.y0)
        x1 = max(self.x0 + self.m.shape[1], other.x0 + other.m.shape[1])
        y1 = max(self.y0 + self.m.shape[0], other.y0 + other.m.shape[0])
        out = np.zeros((y1 - y0, x1 - x0), np.float32)
        for p in (self, other):
            sl = out[p.y0 - y0:p.y0 - y0 + p.m.shape[0], p.x0 - x0:p.x0 - x0 + p.m.shape[1]]
            np.maximum(sl, p.m, out=sl)
        return Patch(out, x0, y0)


def _raster(bbox, draw_fn):
    """Rasterise with `draw_fn(draw, ox, oy)` inside bbox (final px) -> Patch."""
    x0 = int(math.floor(bbox[0] * SS)) - 2
    y0 = int(math.floor(bbox[1] * SS)) - 2
    x1 = int(math.ceil(bbox[2] * SS)) + 2
    y1 = int(math.ceil(bbox[3] * SS)) + 2
    im = Image.new("L", (max(1, x1 - x0), max(1, y1 - y0)), 0)
    draw_fn(ImageDraw.Draw(im), x0, y0)
    return Patch(np.asarray(im, np.float32) / 255.0, x0, y0)


def polygon(pts):
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    return _raster((min(xs), min(ys), max(xs), max(ys)),
                   lambda d, ox, oy: d.polygon([(x * SS - ox, y * SS - oy) for x, y in pts], fill=255))


def circles(cs):
    bbox = (min(c[0] - c[2] for c in cs), min(c[1] - c[2] for c in cs),
            max(c[0] + c[2] for c in cs), max(c[1] + c[2] for c in cs))

    def draw(d, ox, oy):
        for cx, cy, r in cs:
            d.ellipse([(cx - r) * SS - ox, (cy - r) * SS - oy, (cx + r) * SS - ox, (cy + r) * SS - oy], fill=255)
    return _raster(bbox, draw)


def ellipse(cx, cy, rx, ry, angle=0.0):
    t = np.linspace(0, 2 * math.pi, 40, endpoint=False)
    c, s = math.cos(angle), math.sin(angle)
    return polygon([(cx + rx * math.cos(a) * c - ry * math.sin(a) * s,
                     cy + rx * math.cos(a) * s + ry * math.sin(a) * c) for a in t])


def stroke(pts, widths):
    """Tapered polyline; `widths` per point (final px)."""
    pad = max(widths) / 2 + 1
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]

    def draw(d, ox, oy):
        P = lambda x, y: (x * SS - ox, y * SS - oy)
        for (xa, ya), (xb, yb), wa, wb in zip(pts[:-1], pts[1:], widths[:-1], widths[1:]):
            ln = math.hypot(xb - xa, yb - ya) or 1e-6
            nx, ny = -(yb - ya) / ln, (xb - xa) / ln
            d.polygon([P(xa + nx * wa / 2, ya + ny * wa / 2), P(xb + nx * wb / 2, yb + ny * wb / 2),
                       P(xb - nx * wb / 2, yb - ny * wb / 2), P(xa - nx * wa / 2, ya - ny * wa / 2)], fill=255)
            r = wb / 2
            d.ellipse([*P(xb - r, yb - r), *P(xb + r, yb + r)], fill=255)
        r = widths[0] / 2
        d.ellipse([*P(pts[0][0] - r, pts[0][1] - r), *P(pts[0][0] + r, pts[0][1] + r)], fill=255)
    return _raster((min(xs) - pad, min(ys) - pad, max(xs) + pad, max(ys) + pad), draw)


class Canvas:
    def __init__(self, w, h):
        self.w, self.h = w, h
        self.W, self.H = w * SS, h * SS
        self.px = np.zeros((self.H, self.W, 4), np.float32)

    def _region(self, p):
        y0, x0 = max(p.y0, 0), max(p.x0, 0)
        y1, x1 = min(p.y0 + p.m.shape[0], self.H), min(p.x0 + p.m.shape[1], self.W)
        if y1 <= y0 or x1 <= x0:
            return None
        return (slice(y0, y1), slice(x0, x1)), p.m[y0 - p.y0:y1 - p.y0, x0 - p.x0:x1 - p.x0]

    def fill(self, p, color, alpha=1.0):
        """Paint `color` (rgb, or an array matching the patch) through patch `p`."""
        reg = self._region(p)
        if reg is None:
            return
        sl, m = reg
        col = np.asarray(color, np.float32)
        if col.ndim == 3:
            col = col[sl[0].start - p.y0:sl[0].stop - p.y0, sl[1].start - p.x0:sl[1].stop - p.x0]
        a = np.clip(m, 0, 1)[..., None] * alpha
        dst = self.px[sl]
        dst *= 1 - a
        dst[..., :3] += col * a
        dst[..., 3:] += a

    def fill_shaded(self, p, base, light=(-0.55, -0.85), center=None, radius=None,
                    lit=0.28, shade=0.35, hi=None, lo=None, alpha=1.0):
        """Fill with soft round shading: lighter toward `light`, darker away from it."""
        h, w = p.m.shape
        if center is None:
            center = ((p.x0 + w / 2) / SS, (p.y0 + h / 2) / SS)
        if radius is None:
            radius = max(h, w) / 2 / SS + 1
        gy, gx = np.mgrid[0:h, 0:w].astype(np.float32)
        dx = ((gx + p.x0) / SS - center[0]) / radius
        dy = ((gy + p.y0) / SS - center[1]) / radius
        t = np.clip(dx * light[0] + dy * light[1], -1, 1)[..., None]
        base = rgb(base)
        hi_c = rgb(hi) if hi is not None else np.clip(base * (1 + lit) + 0.04, 0, 1)
        lo_c = rgb(lo) if lo is not None else base * (1 - shade)
        col = np.where(t > 0, base + (hi_c - base) * t, base + (lo_c - base) * (-t))
        self.fill(p, col, alpha)

    def outline(self, p, color, width):
        """Dark rim of `width` final px around patch `p` (paint before filling it)."""
        self.fill(p.grown(width * SS), color)

    def image(self):
        a = self.px.reshape(self.h, SS, self.w, SS, 4).mean(axis=(1, 3))
        alpha = a[..., 3:4]
        a[..., :3] = np.where(alpha > 1e-5, a[..., :3] / np.maximum(alpha, 1e-5), 0)
        return Image.fromarray((np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8), "RGBA")


# MARK: - Noise

def value_noise(h, w, cells_y, cells_x, rng, periodic=True):
    """Smooth value noise on an (h, w) grid with (cells_y, cells_x) lattice cells."""
    g = rng.random((cells_y + 1, cells_x + 1)).astype(np.float32)
    if periodic:
        g[-1, :] = g[0, :]
        g[:, -1] = g[:, 0]
    ys = np.linspace(0, cells_y, h, endpoint=False, dtype=np.float32)
    xs = np.linspace(0, cells_x, w, endpoint=False, dtype=np.float32)
    y0 = np.floor(ys).astype(int)
    x0 = np.floor(xs).astype(int)
    fy = ys - y0
    fx = xs - x0
    fy = fy * fy * (3 - 2 * fy)
    fx = fx * fx * (3 - 2 * fx)
    a = g[y0][:, x0]
    b = g[y0][:, x0 + 1]
    c = g[y0 + 1][:, x0]
    d = g[y0 + 1][:, x0 + 1]
    top = a + (b - a) * fx[None, :]
    bot = c + (d - c) * fx[None, :]
    return top + (bot - top) * fy[:, None]


def fbm(h, w, base_cells, octaves, rng, periodic=True, gain=0.5):
    total = np.zeros((h, w), np.float32)
    amp, norm = 1.0, 0.0
    for o in range(octaves):
        cy = max(1, int(base_cells[0] * 2 ** o))
        cx = max(1, int(base_cells[1] * 2 ** o))
        total += amp * value_noise(h, w, cy, cx, rng, periodic)
        norm += amp
        amp *= gain
    return total / norm
