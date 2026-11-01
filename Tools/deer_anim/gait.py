"""Walk-cycle kinematics shared by every view.

A leg's cycle phase p in [0, 1) starts at touch-down. During stance the hoof is
planted and slides backwards relative to the body; during swing it lifts and
travels forward again.
"""
import math

import rig

DUTY = 0.62  # share of the cycle a hoof spends on the ground (walk > 0.5)

# Lateral-sequence walk: near hind, near fore, far hind, far fore.
PHASE = {"hind_near": 0.0, "front_near": 0.25, "hind_far": 0.5, "front_far": 0.75}


def leg_phase(cycle, leg):
    return (cycle - PHASE[leg]) % 1.0


def hoof_track(p, stride, lift):
    """(forward offset, lift) of the hoof relative to its neutral spot."""
    if p < DUTY:
        return stride * (0.5 - p / DUTY), 0.0
    t = (p - DUTY) / (1.0 - DUTY)
    fwd = -0.5 * stride + stride * rig.smoothstep(t)
    up = lift * math.sin(math.pi * min(1.0, t ** 0.85)) ** 1.1
    return fwd, up


def hoof_tilt(p, fold):
    """Hoof rotation in degrees, positive = toe tipping backwards (folding)."""
    if p < DUTY:
        late = (p / DUTY - 0.78) / 0.22
        return 18.0 * rig.smoothstep(late)
    t = (p - DUTY) / (1.0 - DUTY)
    return rig.curve([(0.0, 18.0), (0.3, fold), (0.62, fold * 0.55), (0.88, -6.0),
                      (1.0, 0.0)], t)


def is_stance(p):
    return p < DUTY
