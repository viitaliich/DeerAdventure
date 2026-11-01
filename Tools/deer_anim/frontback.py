"""Front (walking toward the camera) and back (walking away) rigs.

Each view shows one pair of legs in full: the forelegs from the front, the hind
legs from behind. The other pair stands further back, mostly hidden by the
body, and reuses the strip cut from the opposite view, darkened.

Leg motion is the side-view walk projected into the view: bones keep their
height, while depth (forward/back) slides points down/up the screen by KAPPA,
which also foreshortens a leg as it folds.
"""
import math
import os

import numpy as np

import gait
import rig
import side

HERE = os.path.dirname(os.path.abspath(__file__))
W = H = 400
KAPPA = 0.2  # screen-space drop per unit of depth toward the camera
HIDDEN_TINT = (0.66, 0.6, 0.58)

# Left foreleg in refs/front.png: root (inside the shoulder), knee, fetlock, sole.
FORE_JOINTS = [(172, 222), (182, 300), (183, 341), (186, 366)]
FORE_KEEP = [(150, 215), (176, 215), (180, 240), (190, 256), (196, 266), (194, 300),
             (194, 338), (197, 348), (198, 370), (175, 370), (177, 352), (175, 338),
             (171, 300), (166, 266), (158, 240), (150, 225)]
FORE_MIRROR_X = 201.0

# Right hind leg in refs/back.png: root (inside the rump), hock, fetlock, sole.
HIND_JOINTS = [(222, 225), (217, 292), (217, 340), (217, 364)]
HIND_KEEP = [(219, 228), (234, 228), (234, 250), (234, 266), (230, 285), (226, 300),
             (226, 350), (228, 368), (207, 368), (208, 350), (208, 300), (207, 280),
             (206, 266), (214, 259), (219, 252)]
HIND_MIRROR_X = 199.0

VIEWS = {
    "front": {
        "src": "front.png",
        "ground": 366.0,
        "body_bottom": [(0, 263), (194, 263), (200, 268), (206, 263), (400, 263)],
        "head_cut": 182.0,
        "neck_overlap": [(158, 166), (242, 166), (242, 200), (158, 200)],
        "visible": "front",
        "depth_sign": 1.0,    # forward = toward the camera = lower on screen
        # leg name -> (strip, mirrored)
        "legs": {"front_far": ("fore", False), "front_near": ("fore", True),
                 "hind_far": ("hind", True), "hind_near": ("hind", False)},
        # deer's left side is screen right
        "left_sign": 1.0,
    },
    "back": {
        "src": "back.png",
        "ground": 364.0,
        "body_bottom": [(0, 262), (196, 262), (205, 268), (214, 262), (400, 262)],
        "head_cut": 160.0,
        "neck_overlap": [(165, 146), (235, 146), (235, 190), (165, 190)],
        "visible": "hind",
        "depth_sign": -1.0,   # forward = away from the camera = higher on screen
        "legs": {"front_near": ("fore", False), "front_far": ("fore", True),
                 "hind_near": ("hind", True), "hind_far": ("hind", False)},
        "left_sign": -1.0,
    },
}


def _strip(path, joints, keep_poly, fade):
    src = rig.load(os.path.join(HERE, "refs", path))
    keep = rig.polygon_mask(W, H, keep_poly, feather=0.5)
    strip = rig.Strip(src, joints, half=22, keep=keep, top_fade=fade, end_pad=4)
    lengths = np.linalg.norm(np.diff(np.asarray(joints, np.float64), axis=0), axis=1)
    strip.s_joints = np.concatenate([[0], np.cumsum(lengths)]) * strip.length / lengths.sum()
    strip.rest = [tuple(map(float, p)) for p in joints]
    return strip


def _mirrored(strip, axis_x):
    m = rig.Strip.__new__(rig.Strip)
    m.__dict__.update(strip.__dict__)
    m.tex = strip.tex[:, ::-1].copy()
    m.rest = [(2 * axis_x - x, y) for x, y in strip.rest]
    return m


class ViewRig:
    def __init__(self, view):
        cfg = VIEWS[view]
        self.view = view
        self.cfg = cfg
        src = rig.load(os.path.join(HERE, "refs", cfg["src"]))
        ys, _ = np.mgrid[0:H, 0:W].astype(np.float32)

        below = rig.polygon_mask(W, H, cfg["body_bottom"] + [(400, 400), (0, 400)], feather=0.6)
        cut = cfg["head_cut"]
        head_mask = np.clip((cut - ys) / 4.0 + 0.5, 0, 1)
        neck = rig.polygon_mask(W, H, cfg["neck_overlap"], feather=1.0)
        self.body = rig.apply_mask(src, (1 - below) * np.maximum(1 - head_mask, neck))
        self.head = rig.apply_mask(src, head_mask)

        fore = _strip("front.png", FORE_JOINTS, FORE_KEEP, fade=(2, 26))
        hind = _strip("back.png", HIND_JOINTS, HIND_KEEP, fade=(8, 34))
        self.strips = {
            ("fore", False): fore, ("fore", True): _mirrored(fore, FORE_MIRROR_X),
            ("hind", False): hind, ("hind", True): _mirrored(hind, HIND_MIRROR_X),
        }

        # Map the side rig into this view so the visible pair lands on its reference pose.
        vis_kind = cfg["visible"]
        side_root = side.SOURCE_JOINTS[vis_kind][0]
        ref_root = (FORE_JOINTS if vis_kind == "front" else HIND_JOINTS)[0]
        neutral_x = side.LEGS["front_near" if vis_kind == "front" else "hind_near"][1]
        self.sigma = (cfg["ground"] - ref_root[1]) / (side.GROUND_Y - side_root[1])
        self.ref_side = np.asarray(side_root, np.float64)
        self.y0 = ref_root[1] - self._depth(neutral_x)

    def _depth(self, xs):
        """Screen offset of a side-view x position (forward is -x in the side view)."""
        return self.cfg["depth_sign"] * KAPPA * self.sigma * (self.ref_side[0] - xs)

    def _map_y(self, xs, ys):
        """Screen y of a side-view point: height scaled by sigma, depth slides it by KAPPA."""
        return self.y0 + self.sigma * (ys - self.ref_side[1]) + self._depth(xs)

    def project(self, chain_side, strip, visible):
        """Map side-view joints onto this view, keeping the strip's lateral layout.

        Root and sole go through the shared mapping, so planted hooves sit on the
        ground. The hoof always hangs below the fetlock at full size; only the
        upper bones foreshorten as the leg folds toward or away from the camera.
        """
        kind = "front" if len(chain_side) == 4 else "hind"
        c = np.asarray(chain_side, np.float64)
        src = np.asarray(side.SOURCE_JOINTS[kind], np.float64)
        if kind == "hind":  # the views have no separate stifle
            c, src = c[[0, 2, 3, 4]], src[[0, 2, 3, 4]]
        side_dy = np.diff(src[:, 1])
        rest = np.diff(np.asarray(strip.rest)[:, 1]) if visible else self.sigma * side_dy

        root_y = self._map_y(*c[0])
        sole_y = self._map_y(*c[3])
        fetlock_y = sole_y - rest[2]
        dx, dy = c[1] - c[0]
        knee_y = root_y + rest[0] / side_dy[0] * (dy - self.cfg["depth_sign"] * KAPPA * dx)
        lo, hi = root_y + 0.55 * rest[0], fetlock_y - 0.35 * rest[1]
        knee_y = min(max(knee_y, lo), hi) if lo <= hi else (root_y + fetlock_y) / 2
        ys = [root_y, knee_y, fetlock_y, sole_y]
        return [(strip.rest[i][0], ys[i]) for i in range(4)]

    def _kind(self, name):
        return self.cfg["legs"][name][0]

    def render(self, pose):
        cfg = self.cfg
        out = rig.blank(W, H)
        shown = "fore" if cfg["visible"] == "front" else "hind"
        hidden = [n for n in cfg["legs"] if self._kind(n) != shown]
        visible = [n for n in cfg["legs"] if self._kind(n) == shown]
        for name in hidden:
            strip = self.strips[cfg["legs"][name]]
            layer = rig.render_ribbon(strip, pose[name], strip.s_joints, W, H)
            rig.over(out, rig.tint(layer, HIDDEN_TINT))
        rig.over(out, rig.warp(self.body, pose["body"], W, H))
        rig.over(out, rig.warp(self.head, pose["head"], W, H))
        # A swinging leg passes in front of the planted one when it comes toward
        # the camera, and behind it when it moves away.
        visible.sort(key=lambda n: -pose[n][3][1] * cfg["depth_sign"])
        for name in visible:
            strip = self.strips[cfg["legs"][name]]
            rig.over(out, rig.render_ribbon(strip, pose[name], strip.s_joints, W, H))
        return out

    # MARK: - Poses

    def pose(self, phi, front_up, hind_up, nod, sway_amp=1.4, roll_amp=0.9):
        """Pose at walk phase `phi`; `phi=None` stands still with the given body offsets."""
        cfg = self.cfg
        s = self.sigma
        if cfg["visible"] == "front":
            up = front_up
            stance_mid = 0.25 + gait.DUTY / 2   # deer's left fore loaded
        else:
            up = hind_up
            stance_mid = gait.DUTY / 2          # deer's left hind loaded
        if phi is None:
            weight = 0.0
        else:
            weight = math.cos(2 * math.pi * (phi - stance_mid))
        sway = cfg["left_sign"] * sway_amp * weight
        roll = -cfg["left_sign"] * roll_amp * weight
        center = (200.0, 250.0)
        body_m = rig.affine(roll, center, translate=(sway, -s * up))
        head_dy = -0.6 * s * 85.0 * math.sin(math.radians(nod))
        head_m = rig.compose(rig.affine(-0.6 * roll, center, translate=(0, head_dy)), body_m)

        side_body = side.body_matrix(front_up, hind_up)
        rest_body = rig.affine()
        pose = {"body": body_m, "head": head_m}
        for name, key in cfg["legs"].items():
            strip = self.strips[key]
            visible = (key[0] == "fore") == (cfg["visible"] == "front")
            chain = self.project(side.leg_chain(name, phi, side_body, depth_offset=False),
                                 strip, visible)
            rest_root = self.project(side.leg_chain(name, None, rest_body, depth_offset=False),
                                     strip, visible)[0]
            root = rig.apply(body_m, rest_root)
            dx = root[0] - rest_root[0]
            # The root rides on the body; lower joints follow its sway less and
            # less, and the planted hoof hardly at all.
            pose[name] = [tuple(root)] + [(x + dx * 0.6, y) for x, y in chain[1:3]] + \
                         [(chain[3][0] + dx * 0.25, chain[3][1])]
        return pose

    def walk_pose(self, phi):
        f, h, extra = side.walk_body(phi)
        return self.pose(phi, f - extra, h - extra, side.head_nod(phi))

    def idle_pose(self, t):
        b = side.breath(t)
        return self.pose(None, b, b * 0.8, side.idle_head(t))
