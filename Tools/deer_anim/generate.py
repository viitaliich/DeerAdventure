"""Renders the player deer animations into DeerAdventure/GameV2/Atlases/player.atlas.

The deer is rigged from three stills of the same character in refs/ (side,
front, back): the body, head and tail are cut out as rigid pieces, the legs
are straightened into texture strips and re-bent every frame with inverse
kinematics following a four-beat walk, so the character stays identical from
frame to frame.

    python3 Tools/deer_anim/generate.py [--preview DIR]

Writes deer_{walk,idle}_{side,front,back}_NN.png (side frames face left).
"""
import argparse
import glob
import os

import numpy as np
from PIL import Image

import frontback
import rig
import side

HERE = os.path.dirname(os.path.abspath(__file__))
ATLAS = os.path.normpath(os.path.join(HERE, "..", "..", "DeerAdventure", "GameV2", "Atlases",
                                      "player.atlas"))

OUT_SIZE = 320       # frames are drawn at 48pt, this leaves headroom for the camera zoom
WALK_FRAMES = 16
IDLE_FRAMES = 16

# Every view is placed in the same 400px frame: hooves on side.GROUND_Y and the
# body centred on x = 200, so switching direction doesn't make the deer jump.
FRAME_GROUND = side.GROUND_Y
SIDE_CENTER_X = 205.0
FB_SCALE = 0.88      # the front/back references are drawn larger than the side one


def finalize(img, scale, center_x, ground_y):
    """Scale/translate into the shared frame, then downsample with 2x supersampling."""
    k = 2 * OUT_SIZE / 400.0
    s = scale * k
    m = np.array([[s, 0, (200 - center_x * scale) * k],
                  [0, s, (FRAME_GROUND - ground_y * scale) * k]])
    big = rig.warp(img, m, 2 * OUT_SIZE, 2 * OUT_SIZE)
    return big.reshape(OUT_SIZE, 2, OUT_SIZE, 2, 4).mean(axis=(1, 3))


def render_all():
    anims = {}
    srig = side.self_rig()
    place = dict(scale=1.0, center_x=SIDE_CENTER_X, ground_y=side.GROUND_Y)
    anims["walk_side"] = [finalize(srig.render(side.walk_pose(i / WALK_FRAMES)), **place)
                          for i in range(WALK_FRAMES)]
    anims["idle_side"] = [finalize(srig.render(side.idle_pose(i / IDLE_FRAMES)), **place)
                          for i in range(IDLE_FRAMES)]
    for view in ("front", "back"):
        vrig = frontback.ViewRig(view)
        place = dict(scale=FB_SCALE, center_x=200.0, ground_y=frontback.VIEWS[view]["ground"])
        anims["walk_" + view] = [finalize(vrig.render(vrig.walk_pose(i / WALK_FRAMES)), **place)
                                 for i in range(WALK_FRAMES)]
        anims["idle_" + view] = [finalize(vrig.render(vrig.idle_pose(i / IDLE_FRAMES)), **place)
                                 for i in range(IDLE_FRAMES)]
    return anims


def write_atlas(anims):
    for old in glob.glob(os.path.join(ATLAS, "deer_*.png")):
        os.remove(old)
    for name, frames in anims.items():
        for i, frame in enumerate(frames):
            rig.to_pil(frame).save(os.path.join(ATLAS, "deer_%s_%02d.png" % (name, i)), optimize=True)


def write_preview(anims, out_dir):
    os.makedirs(out_dir, exist_ok=True)
    bg = (198, 222, 176, 255)
    for name, frames in anims.items():
        imgs = []
        for f in frames:
            im = Image.new("RGBA", (OUT_SIZE, OUT_SIZE), bg)
            im.alpha_composite(rig.to_pil(f))
            imgs.append(im.convert("RGB").quantize(colors=255, method=Image.Quantize.MEDIANCUT))
        ms = 50 if name.startswith("walk") else 120
        imgs[0].save(os.path.join(out_dir, name + ".gif"), save_all=True,
                     append_images=imgs[1:], duration=ms, loop=0)
    # One sheet: a row per animation.
    cols = max(len(f) for f in anims.values())
    cell = OUT_SIZE // 2
    sheet = Image.new("RGBA", (cols * cell, len(anims) * cell), bg)
    for r, frames in enumerate(anims.values()):
        for c, f in enumerate(frames):
            sheet.alpha_composite(rig.to_pil(f).resize((cell, cell), Image.LANCZOS), (c * cell, r * cell))
    sheet.save(os.path.join(out_dir, "sheet.png"))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--preview", help="also write GIFs and a contact sheet to this directory")
    ap.add_argument("--no-atlas", action="store_true", help="don't touch player.atlas")
    args = ap.parse_args()
    anims = render_all()
    if not args.no_atlas:
        write_atlas(anims)
        print("wrote %d frames to %s" % (sum(map(len, anims.values())), ATLAS))
    if args.preview:
        write_preview(anims, args.preview)
        print("preview in", args.preview)


if __name__ == "__main__":
    main()
