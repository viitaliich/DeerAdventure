"""Small 2D cut-out rigging toolkit: rigid pieces, bendable ribbon limbs, IK.

All images are float32 premultiplied RGBA arrays shaped (H, W, 4) in [0, 1].
Points are (x, y) in pixel coordinates with y pointing down.
"""
import math

import numpy as np
from PIL import Image, ImageDraw, ImageFilter


# MARK: - Image I/O

def load(path):
    a = np.asarray(Image.open(path).convert("RGBA"), dtype=np.float32) / 255.0
    a = defringe(a)
    a[..., :3] *= a[..., 3:4]
    return a


def defringe(img, radius=2):
    """Recolour soft edge pixels (straight alpha) from their opaque neighbours.

    The references were cut from a light background, so their anti-aliased
    edges carry a pale halo that shows wherever a leg crosses something darker.
    """
    alpha = img[..., 3]
    solid = (alpha > 0.95).astype(np.float32)
    acc = np.zeros(img.shape[:2] + (3,), np.float32)
    cnt = np.zeros(img.shape[:2], np.float32)
    for dy in range(-radius, radius + 1):
        for dx in range(-radius, radius + 1):
            acc += np.roll(img[..., :3] * solid[..., None], (dy, dx), axis=(0, 1))
            cnt += np.roll(solid, (dy, dx), axis=(0, 1))
    soft = (alpha > 0) & (alpha <= 0.95) & (cnt > 0)
    out = img.copy()
    out[soft, :3] = acc[soft] / cnt[soft, None]
    return out


def to_pil(img):
    a = img.copy()
    alpha = a[..., 3:4]
    a[..., :3] = np.where(alpha > 1e-6, a[..., :3] / np.maximum(alpha, 1e-6), 0)
    return Image.fromarray((np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8), "RGBA")


def blank(w, h):
    return np.zeros((h, w, 4), np.float32)


# MARK: - Masks

def polygon_mask(w, h, pts, feather=0.0):
    """Soft mask (H, W) of a polygon, rasterised at 4x and blurred by `feather` px."""
    ss = 4
    im = Image.new("L", (w * ss, h * ss), 0)
    ImageDraw.Draw(im).polygon([(x * ss + ss / 2, y * ss + ss / 2) for x, y in pts], fill=255)
    if feather > 0:
        im = im.filter(ImageFilter.GaussianBlur(feather * ss))
    im = im.resize((w, h), Image.BOX)
    return np.asarray(im, np.float32) / 255.0


def apply_mask(img, mask):
    return img * mask[..., None]


def blur(mask, radius):
    im = Image.fromarray((np.clip(mask, 0, 1) * 255).astype(np.uint8), "L")
    return np.asarray(im.filter(ImageFilter.GaussianBlur(radius)), np.float32) / 255.0


def inpaint(img, region, iters=400, source=None):
    """Fill `region` (bool mask) by diffusing colour in from opaque pixels around it.

    Transparent neighbours are ignored, so the fill never darkens toward a
    silhouette edge; the result inside the region is fully opaque. `source`
    optionally limits which pixels may donate colour.
    """
    ys, xs = np.nonzero(region)
    y0, y1 = max(0, ys.min() - 2), min(img.shape[0], ys.max() + 3)
    x0, x1 = max(0, xs.min() - 2), min(img.shape[1], xs.max() + 3)
    crop = img[y0:y1, x0:x1].copy()
    reg = region[y0:y1, x0:x1]
    known = (~reg) & (crop[..., 3] > 0.98)
    if source is not None:
        known &= source[y0:y1, x0:x1]
    rgb = np.where(known[..., None], crop[..., :3], 0.0)
    valid = (known | reg).astype(np.float32)
    rgb[reg] = (rgb[known].mean(axis=0) if known.any() else 0.5)
    for _ in range(iters):
        acc = np.zeros_like(rgb)
        cnt = np.zeros(reg.shape, np.float32)
        for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            acc += np.roll(rgb * valid[..., None], (dy, dx), axis=(0, 1))
            cnt += np.roll(valid, (dy, dx), axis=(0, 1))
        upd = acc / np.maximum(cnt, 1)[..., None]
        rgb = np.where(reg[..., None], upd, rgb)
    out = img.copy()
    patch = out[y0:y1, x0:x1]
    patch[reg, :3] = rgb[reg]
    patch[reg, 3] = 1.0
    return out


def outline_band(silhouette, width, strength):
    """Multiplier darkening a thin band just inside the edge of a soft silhouette mask."""
    inner = blur(silhouette, width)
    band = np.clip((silhouette - inner) * 2.5, 0, 1) * silhouette
    return 1.0 - band * strength


# MARK: - Sampling and compositing

def sample(img, x, y):
    """Bilinear sample with transparent borders. x, y are arrays of equal shape."""
    h, w = img.shape[:2]
    x0 = np.floor(x).astype(np.int64)
    y0 = np.floor(y).astype(np.int64)
    fx = (x - x0)[..., None]
    fy = (y - y0)[..., None]
    out = np.zeros(x.shape + (4,), np.float32)
    for dy, wy in ((0, 1 - fy), (1, fy)):
        for dx, wx in ((0, 1 - fx), (1, fx)):
            xi, yi = x0 + dx, y0 + dy
            ok = ((xi >= 0) & (xi < w) & (yi >= 0) & (yi < h))[..., None]
            px = img[np.clip(yi, 0, h - 1), np.clip(xi, 0, w - 1)]
            out += np.where(ok, px, 0) * wx * wy
    return out


def over(dst, src):
    """Composite premultiplied `src` over `dst` in place."""
    dst *= 1.0 - src[..., 3:4]
    dst += src


def tint(img, rgb_mul, alpha_mul=1.0):
    out = img.copy()
    out[..., :3] *= np.asarray(rgb_mul, np.float32)
    return out * alpha_mul


# MARK: - Affine transforms (2x3 matrices mapping source -> destination)

def affine(rot=0.0, pivot=(0, 0), scale=(1.0, 1.0), translate=(0, 0)):
    """Scale + rotate about `pivot` (degrees, clockwise on screen), then translate."""
    c, s = math.cos(math.radians(rot)), math.sin(math.radians(rot))
    sx, sy = scale
    a = np.array([[c * sx, -s * sy], [s * sx, c * sy]], np.float64)
    p = np.asarray(pivot, np.float64)
    t = p - a @ p + np.asarray(translate, np.float64)
    return np.hstack([a, t[:, None]])


def compose(m2, m1):
    """Matrix applying m1 first, then m2."""
    a = m2[:, :2] @ m1[:, :2]
    t = m2[:, :2] @ m1[:, 2] + m2[:, 2]
    return np.hstack([a, t[:, None]])


def apply(m, p):
    p = np.asarray(p, np.float64)
    return m[:, :2] @ p + m[:, 2]


def warp(img, m, out_w, out_h):
    """Render `img` transformed by source->destination matrix `m`."""
    inv_a = np.linalg.inv(m[:, :2])
    inv_t = -inv_a @ m[:, 2]
    ys, xs = np.mgrid[0:out_h, 0:out_w].astype(np.float64)
    sx = inv_a[0, 0] * xs + inv_a[0, 1] * ys + inv_t[0]
    sy = inv_a[1, 0] * xs + inv_a[1, 1] * ys + inv_t[1]
    return sample(img, sx, sy)


# MARK: - Ribbon limbs

class Strip:
    """A limb straightened into a texture strip along its source centre line.

    Row `s` of the strip is the cross-section at arc length `s` from the root;
    column `u + half` is the offset `u` along the normal (+u = right of travel).
    """

    def __init__(self, src, centerline, half, keep=None, top_fade=(0, 0), end_pad=0):
        pts = resample(np.asarray(centerline, np.float64), 1.0)
        if end_pad:  # carry on past the sole so the hoof's soft bottom edge is kept
            d = pts[-1] - pts[-2]
            d /= np.linalg.norm(d)
            pts = np.vstack([pts, pts[-1] + d * np.arange(1, end_pad + 1)[:, None]])
        tang = np.gradient(pts, axis=0)
        tang /= np.linalg.norm(tang, axis=1, keepdims=True)
        normal = np.stack([-tang[:, 1], tang[:, 0]], axis=1)
        u = np.arange(-half, half + 1, dtype=np.float64)
        sx = pts[:, None, 0] + normal[:, None, 0] * u[None, :]
        sy = pts[:, None, 1] + normal[:, None, 1] * u[None, :]
        self.tex = sample(src, sx, sy)
        if keep is not None:
            self.tex *= sample(keep[..., None].repeat(4, 2), sx, sy)[..., :1]
        f0, f1 = top_fade
        if f1 > f0:
            s = np.arange(len(pts), dtype=np.float32)
            self.tex *= np.clip((s - f0) / (f1 - f0), 0, 1)[:, None, None] ** 1.5
        # Per-row reach of the limb on each side, used to round off bends.
        u = np.arange(-half, half + 1)
        solid = self.tex[..., 3] > 0.5
        self.reach_pos = np.where(solid & (u > 0), u, 0).max(axis=1).astype(np.float64)
        self.reach_neg = np.where(solid & (u < 0), -u, 0).max(axis=1).astype(np.float64)
        self.half = half
        self.pad = end_pad
        self.length = len(pts) - 1 - end_pad  # arc length from root to sole
        self.points = pts

    def s_at_y(self, y):
        """Arc length of the first centre-line point at or below source row y."""
        return int(np.argmax(self.points[:, 1] >= y))

    def point(self, s):
        return self.points[int(round(s))]


def resample(pts, step):
    seg = np.linalg.norm(np.diff(pts, axis=0), axis=1)
    cum = np.concatenate([[0], np.cumsum(seg)])
    n = int(cum[-1] / step)
    t = np.linspace(0, n * step, n + 1)
    return np.stack([np.interp(t, cum, pts[:, 0]), np.interp(t, cum, pts[:, 1])], axis=1)


MITER_LIMIT = 10.0  # px a bone's texture may run past a joint on the outside of a bend


def _reach(strip, s, u):
    """Limb half-width at strip row `s` on the side of `u`: the radius of a rounded joint."""
    row = int(np.clip(round(s), 0, len(strip.reach_pos) - 1))
    return np.where(u >= 0, strip.reach_pos[row], strip.reach_neg[row]) + 0.75


def render_ribbon(strip, joints, s_joints, out_w, out_h):
    """Bend `strip` along the destination polyline `joints`.

    `s_joints[i]` is the strip arc length that lands on `joints[i]`, so each
    segment may stretch or squash its slice of the strip independently.
    Ends are cut flat. At inner joints each bone carries its own texture up to
    the bisector of the joint, rounded off on the outside of the bend, so a
    bend never fans out a single row.
    """
    j = np.asarray(joints, np.float64)
    sj = np.asarray(s_joints, np.float64)
    if strip.pad:  # lengthen the last bone (a new joint would round off the sole)
        j = j.copy()
        sj = sj.copy()
        j[-1] = j[-1] + (j[-1] - j[-2]) * strip.pad / max(sj[-1] - sj[-2], 1e-6)
        sj[-1] += strip.pad
    pad = strip.half + MITER_LIMIT
    x0 = int(max(0, math.floor(j[:, 0].min() - pad)))
    x1 = int(min(out_w, math.ceil(j[:, 0].max() + pad)))
    y0 = int(max(0, math.floor(j[:, 1].min() - pad)))
    y1 = int(min(out_h, math.ceil(j[:, 1].max() + pad)))
    out = blank(out_w, out_h)
    if x1 <= x0 or y1 <= y0:
        return out

    seg = np.diff(j, axis=0)
    lens = np.maximum(np.linalg.norm(seg, axis=1), 1e-6)
    dirs = seg / lens[:, None]
    nseg = len(seg)
    bisectors = [None] * (nseg + 1)
    for k in range(1, nseg):
        b = dirs[k - 1] + dirs[k]
        n = np.linalg.norm(b)
        bisectors[k] = b / n if n > 1e-3 else dirs[k]

    ys, xs = np.mgrid[y0:y1, x0:x1].astype(np.float64)
    best_u = np.full(xs.shape, np.inf)
    best_s = np.zeros(xs.shape)
    for i in range(nseg):
        rx, ry = xs - j[i, 0], ys - j[i, 1]
        along = rx * dirs[i, 0] + ry * dirs[i, 1]
        u = dirs[i, 0] * ry - dirs[i, 1] * rx
        lo = 0.0 if i == 0 else -MITER_LIMIT
        hi = lens[i] if i == nseg - 1 else lens[i] + MITER_LIMIT
        own = (along >= lo) & (along <= hi) & (np.abs(u) <= strip.half)
        if i > 0:
            own &= rx * bisectors[i][0] + ry * bisectors[i][1] >= 0
            own &= (along >= 0) | (np.hypot(rx, ry) <= _reach(strip, sj[i], u))
        if i < nseg - 1:
            b = bisectors[i + 1]
            ex, ey = xs - j[i + 1, 0], ys - j[i + 1, 1]
            own &= ex * b[0] + ey * b[1] < 0
            own &= (along <= lens[i]) | (np.hypot(ex, ey) <= _reach(strip, sj[i + 1], u))
        take = own & (np.abs(u) < np.abs(best_u))
        best_u = np.where(take, u, best_u)
        best_s = np.where(take, sj[i] + (sj[i + 1] - sj[i]) * along / lens[i], best_s)
    hit = np.isfinite(best_u)
    px = sample(strip.tex, np.where(hit, best_u, 0) + strip.half, best_s)
    out[y0:y1, x0:x1] = np.where(hit[..., None], px, 0)
    return out


# MARK: - Kinematics

def two_bone_ik(root, target, a, b, prefer):
    """Joint position for a two-bone chain. `prefer(j1, j2)` picks a bend side.

    Returns (joint, reached_target). Out-of-reach targets give a straight chain.
    """
    root = np.asarray(root, np.float64)
    target = np.asarray(target, np.float64)
    d_vec = target - root
    d = np.linalg.norm(d_vec)
    base = math.atan2(d_vec[1], d_vec[0])
    if d >= a + b - 1e-6:
        return root + a * np.array([math.cos(base), math.sin(base)]), False
    d = max(d, abs(a - b) + 1e-6)
    cos_a = (a * a + d * d - b * b) / (2 * a * d)
    alpha = math.acos(max(-1.0, min(1.0, cos_a)))
    j1 = root + a * np.array([math.cos(base + alpha), math.sin(base + alpha)])
    j2 = root + a * np.array([math.cos(base - alpha), math.sin(base - alpha)])
    return prefer(j1, j2), True


def periodic(keys, p):
    """Catmull-Rom interpolation through periodic keys [(phase, value), ...]."""
    keys = sorted(keys)
    n = len(keys)
    ph = [k[0] for k in keys]
    vals = [k[1] for k in keys]
    p %= 1.0
    i = max(idx for idx in range(n) if ph[idx] <= p) if p >= ph[0] else n - 1
    p0, p1 = ph[i], ph[(i + 1) % n] + (1.0 if i + 1 >= n else 0.0)
    pp = p if p >= p0 else p + 1.0
    t = (pp - p0) / (p1 - p0)
    v0, v1, v2, v3 = vals[(i - 1) % n], vals[i], vals[(i + 1) % n], vals[(i + 2) % n]
    t2, t3 = t * t, t * t * t
    return 0.5 * ((2 * v1) + (-v0 + v2) * t + (2 * v0 - 5 * v1 + 4 * v2 - v3) * t2
                  + (-v0 + 3 * v1 - 3 * v2 + v3) * t3)


def curve(keys, t):
    """Catmull-Rom interpolation through [(t, value), ...] with clamped ends."""
    ts = [k[0] for k in keys]
    vs = [k[1] for k in keys]
    if t <= ts[0]:
        return vs[0]
    if t >= ts[-1]:
        return vs[-1]
    i = max(idx for idx in range(len(ts) - 1) if ts[idx] <= t)
    u = (t - ts[i]) / (ts[i + 1] - ts[i])
    v0 = vs[max(i - 1, 0)]
    v1, v2 = vs[i], vs[i + 1]
    v3 = vs[min(i + 2, len(vs) - 1)]
    u2, u3 = u * u, u * u * u
    return 0.5 * ((2 * v1) + (-v0 + v2) * u + (2 * v0 - 5 * v1 + 4 * v2 - v3) * u2
                  + (-v0 + 3 * v1 - 3 * v2 + v3) * u3)


def smoothstep(t):
    t = min(1.0, max(0.0, t))
    return t * t * (3 - 2 * t)
