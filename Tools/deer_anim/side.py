"""Side-view (facing left) rig of the player deer, cut from refs/side.png."""
import math
import os

import numpy as np

import gait
import rig

HERE = os.path.dirname(os.path.abspath(__file__))
W = H = 400

# Joints of the two fully visible near legs in the reference. The far legs
# reuse these strips, darkened.
# Foreleg: root (inside the shoulder), knee, fetlock, sole.
FRONT_JOINTS = [(172, 218), (189, 290), (197, 326), (196, 344)]
# Hind leg: hip (upper rear of the haunch), stifle, hock, fetlock, sole. The
# thigh swings with the femur, so the haunch moves with the leg.
HIND_JOINTS = [(266, 206), (264, 250), (292, 290), (299, 326), (295, 345)]

# Region each near leg owns in the reference (excludes the chest band, the
# belly and the far legs that touch it).
FRONT_KEEP = [(146, 205), (192, 205), (190, 258), (206, 300), (209, 330), (210, 349),
              (180, 349), (182, 330), (176, 300), (168, 257), (162, 245), (154, 228)]
HIND_KEEP = [(244, 205), (282, 205), (282, 248), (298, 268), (302, 300), (308, 325),
             (309, 349), (280, 349), (283, 320), (284, 300), (262, 266), (245, 249),
             (243, 238)]

# Everything below this line is leg and gets redrawn every frame.
BODY_BOTTOM = [(0, 215), (126, 212), (143, 240), (152, 245), (164, 251), (171, 256),
               (186, 256), (193, 250), (232, 248), (242, 249), (252, 254), (262, 258),
               (272, 253), (278, 243), (281, 232), (283, 220), (400, 220)]

# Shoulder and haunch under the near legs' roots: repainted as plain fur so the
# legs can swing over them without dragging the reference outlines along.
FRONT_FILL = [(163, 236), (189, 234), (190, 250), (186, 259), (170, 259), (162, 250)]
HIND_FILL = [(233, 236), (280, 236), (279, 243), (272, 253), (262, 258), (252, 254),
             (242, 249), (236, 247)]

NECK_CUT = ((184, 176), (124, 230))
NECK_PIVOT = (155, 202)

TAIL_POLY = [(266, 181), (285, 185), (297, 197), (303, 212), (307, 236), (301, 242),
             (290, 239), (284, 228), (281, 212), (279, 199), (271, 192)]
TAIL_BASE_KEEP = [(250, 170), (272, 178), (280, 196), (281, 215), (283, 252), (250, 252)]
TAIL_PIVOT = (279, 192)

GROUND_Y = 344.5
FAR_SHIFT = np.array([2.0, -3.0])
FAR_TINT = (0.80, 0.76, 0.74)


def _side(line, x, y):
    (ax, ay), (bx, by) = line
    return (bx - ax) * (y - ay) - (by - ay) * (x - ax)


def _seg_lengths(joints):
    j = np.asarray(joints, np.float64)
    return np.linalg.norm(np.diff(j, axis=0), axis=1)


class SideRig:
    def __init__(self):
        src = rig.load(os.path.join(HERE, "refs", "side.png"))
        ys, xs = np.mgrid[0:H, 0:W].astype(np.float32)

        below = rig.polygon_mask(W, H, BODY_BOTTOM + [(400, 400), (0, 400)], feather=0.6)
        fill = (rig.polygon_mask(W, H, FRONT_FILL) + rig.polygon_mask(W, H, HIND_FILL)) > 0.5
        fur = src[..., 2] < 0.42 * np.maximum(src[..., 3], 1e-3)  # not the cream belly/chest
        src_body = rig.inpaint(src, fill, source=fur)
        edge = rig.outline_band(1 - below, 1.2, 0.45)
        near_fill = rig.blur(fill.astype(np.float32), 2.0) > 0.05
        src_body[..., :3] *= np.where(near_fill, edge, 1.0)[..., None]
        head_mask = np.clip((_side(NECK_CUT, xs, ys) + 140) / 280.0, 0, 1)  # ~3px soft seam
        tail = rig.polygon_mask(W, H, TAIL_POLY, feather=0.5)
        tail_base = rig.polygon_mask(W, H, TAIL_BASE_KEEP, feather=0.5)

        # Body keeps a strip past the neck seam so the head can rotate over it.
        body_neck = (_side(NECK_CUT, xs, ys) < 900).astype(np.float32)
        self.body = rig.apply_mask(src_body, (1 - below) * body_neck * (1 - tail * (1 - tail_base)))
        self.head = rig.apply_mask(src, (1 - below) * head_mask)
        self.tail = rig.apply_mask(src, tail)

        self.front = self._leg(src, FRONT_JOINTS, FRONT_KEEP, fade=(2, 20))
        self.hind = self._leg(src, HIND_JOINTS, HIND_KEEP, fade=(4, 26))

    @staticmethod
    def _leg(src, joints, keep_poly, fade):
        keep = rig.polygon_mask(W, H, keep_poly, feather=0.5)
        strip = rig.Strip(src, joints, half=26, keep=keep, top_fade=fade, end_pad=4)
        lengths = _seg_lengths(joints)
        strip.s_joints = np.concatenate([[0], np.cumsum(lengths)])
        strip.s_joints *= strip.length / strip.s_joints[-1]
        return strip

    # MARK: - Rendering

    def render(self, pose):
        """pose: dict with body matrix, head/tail angles and leg joint lists."""
        out = rig.blank(W, H)
        body_m = pose["body"]
        far_tint = FAR_TINT

        def leg(strip, joints, tinted):
            layer = rig.render_ribbon(strip, joints, strip.s_joints, W, H)
            if tinted:
                layer = rig.tint(layer, far_tint)
            rig.over(out, layer)

        leg(self.hind, pose["hind_far"], True)
        leg(self.front, pose["front_far"], True)
        rig.over(out, rig.warp(self.body, body_m, W, H))
        tail_m = rig.compose(body_m, rig.affine(pose["tail"], TAIL_PIVOT))
        rig.over(out, rig.warp(self.tail, tail_m, W, H))
        head_m = rig.compose(body_m, rig.affine(pose["head"], NECK_PIVOT))
        rig.over(out, rig.warp(self.head, head_m, W, H))
        leg(self.hind, pose["hind_near"], False)
        leg(self.front, pose["front_near"], False)
        return out


# MARK: - Poses

SHOULDER_HIP_GAP = 80.0
LEGS = {
    # name: (kind, neutral sole x, stride, lift, hoof fold, far side)
    "front_near": ("front", 170.0, 54.0, 20.0, 75.0, False),
    "front_far": ("front", 170.0, 54.0, 20.0, 75.0, True),
    # Deer walk nearly "in register": a hind hoof lands just behind the print
    # of the fore hoof on its side, well forward under the belly, and leaves
    # the ground behind the buttock.
    "hind_near": ("hind", 268.0, 64.0, 17.0, 60.0, False),
    "hind_far": ("hind", 268.0, 64.0, 17.0, 60.0, True),
}
SOURCE_JOINTS = {"front": FRONT_JOINTS, "hind": HIND_JOINTS}
# Standing pose: hooves slightly apart so near and far legs don't merge.
IDLE_STANCE = {"front_near": 5.0, "front_far": -4.0, "hind_near": -4.0, "hind_far": 6.0}

# Key poses of the hind leg over its cycle (phase 0 = touch-down, DUTY = lift-off):
# femur, gaskin and cannon directions in degrees from vertical, + = backwards.
HIND_KEYS = [
    (0.00, (-22, 10, -22)),   # contact: leg reaching forward under the belly
    (0.31, (-14, 34, -2)),    # mid-stance: cannon upright, hock behind the hip
    (0.62, (-2, 34, 16)),     # push-off: leg extended back, heel lifting
    (0.70, (-6, 52, -10)),    # lift: hock folds, hoof tucks up
    (0.80, (-18, 40, -36)),   # swing: stifle drives forward
    (0.92, (-24, 26, -34)),   # reach before contact
]


def _foot_and_fetlock(src, sole, tilt):
    foot = np.subtract(src[-1], src[-2])
    ang = math.atan2(foot[0], foot[1]) + math.radians(tilt)
    c = float(np.hypot(*foot))
    return np.asarray(sole, np.float64) - c * np.array([math.sin(ang), math.cos(ang)])


def _direction(deg):
    r = math.radians(deg)
    return np.array([math.sin(r), math.cos(r)])


def solve_leg(kind, root, sole, tilt, straight, p=0.3):
    """Joints reaching `sole` from `root`, in the same layout as SOURCE_JOINTS[kind].

    Fore knees bend forward; a planted foreleg stays straight and absorbs the
    small length change by squashing. A hind leg takes its key pose for phase
    `p`, then swings and scales slightly about the hip so the hoof lands on
    `sole` exactly.
    """
    src = SOURCE_JOINTS[kind]
    root = np.asarray(root, np.float64)
    fetlock = _foot_and_fetlock(src, sole, tilt)
    if kind == "front":
        a, b, _ = _seg_lengths(src)
        d = np.linalg.norm(fetlock - root)
        if d > a + b or straight:
            knee = root + (fetlock - root) * (a / (a + b))
        else:
            knee, _ = rig.two_bone_ik(root, fetlock, a, b,
                                      lambda j1, j2: j1 if j1[0] < j2[0] else j2)
        return [tuple(root), tuple(knee), tuple(fetlock), tuple(sole)]

    lengths = _seg_lengths(src)[:3]
    angles = [rig.periodic([(k, a[i]) for k, a in HIND_KEYS], p) for i in range(3)]
    pts = [np.zeros(2)]
    for length, ang in zip(lengths, angles):
        pts.append(pts[-1] + length * _direction(ang))
    want = fetlock - root
    turn = math.degrees(math.atan2(want[1], want[0]) - math.atan2(pts[3][1], pts[3][0]))
    scale = np.linalg.norm(want) / np.linalg.norm(pts[3])
    m = rig.affine(turn, scale=(scale, scale))
    stifle, hock = (root + m[:, :2] @ q for q in pts[1:3])
    return [tuple(root), tuple(stifle), tuple(hock), tuple(fetlock), tuple(sole)]


def leg_chain(name, phi, body_m, depth_offset=True):
    """Side-view joints of leg `name` at walk phase `phi` (None = standing)."""
    kind, x0, stride, lift, fold, far = LEGS[name]
    shift = FAR_SHIFT if far and depth_offset else np.zeros(2)
    root = rig.apply(body_m, np.add(SOURCE_JOINTS[kind][0], shift))
    if phi is None:
        p, fwd, up, tilt = 0.31, IDLE_STANCE[name], 0.0, 0.0
    else:
        p = gait.leg_phase(phi, name)
        fwd, up = gait.hoof_track(p, stride, lift)
        tilt = gait.hoof_tilt(p, fold)
    sole = (x0 - fwd + shift[0], GROUND_Y + shift[1] - up)
    return solve_leg(kind, root, sole, tilt, straight=gait.is_stance(p), p=p)


def body_matrix(front_up, hind_up, extra_dy=0.0):
    """Rigid body transform from shoulder/hip heights (pixels, positive = up)."""
    dy = -(front_up + hind_up) / 2 + extra_dy
    return rig.affine(body_pitch(front_up, hind_up), (215, 222), translate=(0, dy))


def body_pitch(front_up, hind_up):
    return math.degrees(math.atan2(front_up - hind_up, SHOULDER_HIP_GAP))


def walk_body(phi):
    """Shoulder and hip heights over the cycle: each rises as its legs pass under."""
    hf = math.cos(4 * math.pi * (phi - 0.06))
    hh = math.cos(4 * math.pi * (phi - 0.31))
    return 1.2 * hf, 1.0 * hh, -0.5 * math.cos(4 * math.pi * (phi - 0.2))


def head_nod(phi):
    """Small dip just after each fore hoof lands (degrees, positive = up)."""
    return -0.9 * math.cos(4 * math.pi * (phi - 0.32))


def walk_pose(phi):
    front_up, hind_up, extra = walk_body(phi)
    body_m = body_matrix(front_up, hind_up, extra)
    pose = {
        "body": body_m,
        # The neck mostly cancels the body's rocking, like a real deer steadying its head.
        "head": head_nod(phi) - 0.75 * body_pitch(front_up, hind_up),
        "tail": 5.0 * math.sin(2 * math.pi * (phi - 0.1)) + 1.5 * math.sin(4 * math.pi * phi),
    }
    for name in LEGS:
        pose[name] = leg_chain(name, phi, body_m)
    return pose


def breath(t):
    """Idle body rise in pixels over the idle loop t in [0, 1)."""
    return 0.7 * math.sin(2 * math.pi * t)


def idle_head(t):
    return 0.9 * math.sin(2 * math.pi * (t - 0.15))


def idle_tail(t):
    """Slow sway plus a double flick (negative lifts the tail)."""
    flick = 0.0
    if 0.55 <= t < 0.8:
        flick = -16.0 * abs(math.sin(2 * math.pi * (t - 0.55) / 0.25))
    return 2.0 * math.sin(2 * math.pi * t) + flick


def idle_pose(t):
    b = breath(t)
    body_m = body_matrix(b, b * 0.8)
    pose = {"body": body_m, "head": idle_head(t), "tail": idle_tail(t)}
    for name in LEGS:
        pose[name] = leg_chain(name, None, body_m)
    return pose


_RIG = None


def self_rig():
    global _RIG
    if _RIG is None:
        _RIG = SideRig()
    return _RIG
