"""Pictures of a level as it stands in its .sks, hand edits from Xcode included.

    python3 Tools/map_art/level_preview.py OUT.png [--scale 1] [--crop X0 Y0 X1 Y1]

Reads the scene the way SpriteKit draws it: reference nodes are opened, z adds
up along the tree and ties go by tree order. The game's own z rules are applied
too: crowns (TreeCanopyNode) go to 500 and depth-sorted nodes take their z from
where they meet the ground. Mockups can add sprites of their own with `extra`.
"""
import argparse
import glob
import math
import os
import plistlib

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
GAME = os.path.normpath(os.path.join(HERE, "..", "..", "DeerAdventure", "GameV2"))
LEVEL = os.path.join(GAME, "Scenes", "Levels", "LakeLevel.sks")
UID = plistlib.UID

DEPTH_SORTED = {"DepthSortedNode": 0.03, "WillowNode": 0.05}


def ground_z(y):
    """GroundDepth.zPosition in DepthSortedNode.swift."""
    return min(max(120 - y * 0.1, 20), 220)


def _find(pattern):
    hits = glob.glob(os.path.join(GAME, "**", pattern), recursive=True)
    return hits[0] if hits else None


_textures = {}


def texture(name):
    if name not in _textures:
        path = _find(name + ".png") or _find(name + "@2x.png")
        _textures[name] = Image.open(path).convert("RGBA") if path else None
    return _textures[name]


class Sprite:
    """A sprite placed on the map: centre, size, rotation and flips in map points."""

    def __init__(self, tex, x, y, w, h, z, rot=0.0, flip_x=False, flip_y=False, alpha=1.0, image=None):
        self.tex, self.x, self.y, self.w, self.h, self.z = tex, x, y, w, h, z
        self.rot, self.flip_x, self.flip_y, self.alpha, self.image = rot, flip_x, flip_y, alpha, image


def _load(path):
    p = plistlib.load(open(path, "rb"))
    objs = p["$objects"]
    return objs, (lambda v: objs[v.data] if isinstance(v, UID) else v), p["$top"]["root"]


def _point(R, n, key, default):
    v = R(n.get(key))
    if not isinstance(v, dict):
        return default
    s = R(v.get("NS.pointval") or v.get("NS.sizeval") or v.get("NS.rectval"))
    return tuple(float(t) for t in s.replace("{", "").replace("}", "").split(","))


def sprites(path=LEVEL):
    """Every visible textured sprite of the scene, in draw order."""
    out = []

    def visit(R, uid, m, z_parent, order):
        n = R(uid)
        cls = R(R(n["$class"])["$classname"])
        if R(n.get("_hidden")) is True:
            return
        x, y = _point(R, n, "_position", (0.0, 0.0))
        sx, sy = R(n.get("_xScale")) or 1.0, R(n.get("_yScale")) or 1.0
        rot = R(n.get("_zRotation")) or 0.0
        # this node's frame in map points: affine (a, b, c, d, tx, ty)
        a, b, c, d, tx, ty = m
        cr, sr = math.cos(rot), math.sin(rot)
        la, lb, lc, ld = cr * sx, sr * sx, -sr * sy, cr * sy
        m2 = (a * la + c * lb, b * la + d * lb, a * lc + c * ld, b * lc + d * ld, a * x + c * y + tx, b * x + d * y + ty)
        z = z_parent + (R(n.get("_zPosition")) or 0.0)
        info = R(n.get("_info"))
        custom = None
        if isinstance(info, dict):
            for k, v in zip(info["NS.keys"], info["NS.objects"]):
                if R(k) == "_PB_previewSKNodeCustomClassName":
                    custom = R(v)
        if cls == "SKSpriteNode" and isinstance(R(n.get("_texture")), dict):
            tex = R(R(n["_texture"]).get("_imgName"))
            bw, bh = _point(R, n, "_bounds", (0, 0, 0, 0))[2:]
            ax, ay = _point(R, n, "_anchorPoint", (0.5, 0.5))
            cx, cy = (0.5 - ax) * bw, (0.5 - ay) * bh
            wx, wy = m2[0] * cx + m2[2] * cy + m2[4], m2[1] * cx + m2[3] * cy + m2[5]
            scale_x, scale_y = math.hypot(m2[0], m2[1]), math.hypot(m2[2], m2[3])
            det = m2[0] * m2[3] - m2[1] * m2[2]
            angle = math.atan2(m2[1], m2[0]) if det > 0 else math.atan2(-m2[1], -m2[0])
            zz = z
            if custom == "TreeCanopyNode":
                zz = z_parent + 500
            elif custom in DEPTH_SORTED:
                h = bh * scale_y
                zz = z_parent + ground_z(wy - h / 2 + h * DEPTH_SORTED[custom])
            out.append((zz, len(out), Sprite(tex, wx, wy, bw * scale_x, bh * scale_y, zz, angle, det < 0)))
        kids = R(n.get("_children"))
        if cls == "SKReferenceNode":
            ref = R(n.get("_referenceFileName"))
            file = ref and _find(ref + ".sks")
            if file:
                _, R2, root2 = _load(file)
                for k in R2(R2(root2)["_children"])["NS.objects"]:
                    visit(R2, k, m2, z, order)
        if isinstance(kids, dict):
            for k in kids["NS.objects"]:
                visit(R, k, m2, z, order)

    _, R, root = _load(path)
    for k in R(R(root)["_children"])["NS.objects"]:
        visit(R, k, (1, 0, 0, 1, 0, 0), 0.0, 0)
    return [s for _, _, s in sorted(out, key=lambda t: (t[0], t[1]))]


def render(out, scale=1.0, crop=(-1500, -1000, 1500, 1000), extra=(), path=LEVEL):
    """Draw the level (plus `extra` sprites) into `out`; crop is x0, y0, x1, y1 in map points."""
    items = [(s.z, i, s) for i, s in enumerate(sprites(path))]
    items += [(s.z, len(items) + i, s) for i, s in enumerate(extra)]
    items.sort(key=lambda t: (t[0], t[1]))
    x0, y0, x1, y1 = crop
    W, H = int(round((x1 - x0) * scale)), int(round((y1 - y0) * scale))
    canvas = Image.new("RGBA", (W, H), (0, 0, 0, 255))
    for _, _, s in items:
        r = math.hypot(s.w, s.h) / 2
        if s.x + r < x0 or s.x - r > x1 or s.y + r < y0 or s.y - r > y1:
            continue
        img = s.image or texture(s.tex)
        if img is None:
            continue
        # edges snapped to whole pixels, so tiles laid edge to edge leave no seams
        left, top = round((s.x - s.w / 2 - x0) * scale), round((y1 - s.y - s.h / 2) * scale)
        tw = max(1, round((s.x + s.w / 2 - x0) * scale) - left)
        th = max(1, round((y1 - s.y + s.h / 2) * scale) - top)
        img = img.resize((tw, th), Image.LANCZOS)
        if s.flip_x:
            img = img.transpose(Image.FLIP_LEFT_RIGHT)
        if abs(s.rot) > 1e-4:
            img = img.rotate(math.degrees(s.rot), expand=True, resample=Image.BICUBIC)
        if s.alpha < 1:
            img.putalpha(img.getchannel("A").point(lambda v: int(v * s.alpha)))
        if abs(s.rot) > 1e-4:
            left = round((s.x - x0) * scale - img.width / 2)
            top = round((y1 - s.y) * scale - img.height / 2)
        canvas.alpha_composite(img, (left, top)) if left >= 0 and top >= 0 else canvas.paste(img, (left, top), img)
    canvas.convert("RGB").save(out)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("out")
    ap.add_argument("--scale", type=float, default=1.0)
    ap.add_argument("--crop", type=float, nargs=4, default=(-1500, -1000, 1500, 1000))
    args = ap.parse_args()
    render(args.out, args.scale, tuple(args.crop))
