"""Builds the lake map: renders its textures, writes the reusable node scenes
(trees, bushes, ...) and lays everything out in LakeLevel.sks after the sketch.

    python3 Tools/map_art/build_map.py [--force-art] [--force-scenes] [--preview DIR]

Layout coordinates come from the hand-drawn plan (1944 x 1294 px), mapped onto
a 3000 x 2000 pt level centred on the origin. Everything is a separate node, so
the level stays editable in Xcode's Scene Editor. Scenes edited there since the
last run are left alone unless --force-scenes is given.
"""
import argparse
import hashlib
import json
import math
import os

import numpy as np
from PIL import Image

import ground
import lake as lakeart
import objects
import props
import sks
from paint import rgb

HERE = os.path.dirname(os.path.abspath(__file__))
GAME = os.path.normpath(os.path.join(HERE, "..", "..", "DeerAdventure", "GameV2"))
TEX_DIR = os.path.join(GAME, "Assets", "Textures", "Map")
NODES_DIR = os.path.join(GAME, "Scenes", "Nodes", "Map")
LEVEL_PATH = os.path.join(GAME, "Scenes", "Levels", "LakeLevel.sks")
MANIFEST = os.path.join(HERE, "generated_scenes.json")

MAP_W, MAP_H = 3000.0, 2000.0
SKETCH_W, SKETCH_H = 1944.0, 1294.0


def from_sketch(pts):
    return [((x - SKETCH_W / 2) * MAP_W / SKETCH_W, (SKETCH_H / 2 - y) * MAP_H / SKETCH_H) for x, y in pts]


# MARK: - Plan (sketch pixels)

ROAD_OUTER = [(198, 235), (192, 330), (178, 440), (165, 540), (158, 680), (152, 820), (150, 960), (155, 1100),
              (172, 1175), (240, 1203), (400, 1212), (700, 1214), (1000, 1211), (1300, 1206), (1600, 1203),
              (1760, 1196), (1820, 1160), (1838, 1060), (1825, 920), (1800, 780), (1778, 650), (1755, 540),
              (1750, 430), (1758, 300), (1760, 250)]
ROAD_INNER = [(165, 540), (230, 495), (320, 468), (395, 472), (432, 515), (400, 570), (330, 660), (275, 770),
              (258, 880), (268, 975), (320, 1025), (410, 1018), (500, 950), (620, 918), (780, 922), (940, 940),
              (1060, 970), (1170, 1010), (1240, 1012), (1320, 950), (1372, 870), (1390, 780), (1375, 700),
              (1355, 645), (1395, 600), (1465, 590), (1530, 630), (1575, 685), (1630, 692), (1680, 600),
              (1720, 560), (1755, 540)]

LAKE_CENTER = (-300.0, -112.0)
LAKE_SIZE = (900.0, 500.0)

TREE_TYPES = {   # name: (node file, texture, size pt)
    "oak": ("Oak", "map_oak", 100), "oak_dark": ("Oak Dark", "map_oak_dark", 100),
    "apple": ("Apple Tree", "map_apple", 100), "blossom": ("Blossom Tree", "map_blossom", 100),
    "birch": ("Birch", "map_birch", 100), "willow": ("Willow", "map_willow", 120),
    "spruce": ("Spruce", "map_spruce", 100), "poplar": ("Poplar", "map_poplar", 100),
    "tree_classic": ("Tree", None, 100), "tree_leafy": ("Tree 2", None, 100),
}
BUSH_TYPES = {
    "bush_green": ("Bush Green", "map_bush_green", 40), "bush_pink": ("Bush Pink", "map_bush_pink", 40),
    "bush_berry": ("Bush Berry", "map_bush_berry", 40), "blueberry": ("Bush 1", None, 25),
}
FLOWER_TYPES = {"daisies": ("Daisies", "map_daisies", 20), "poppies": ("Poppies", "map_poppies", 20)}

ZONES = [  # (polygon in sketch px, spacing pt, [(type, weight)])
    ([(380, 330), (1640, 330), (1640, 470), (1400, 505), (800, 485), (380, 470)], 62,
     [("oak", 3), ("oak_dark", 2), ("apple", 2), ("blossom", 1), ("birch", 2), ("poplar", 1), ("tree_classic", 1),
      ("tree_leafy", 1), ("bush_green", 3), ("bush_pink", 1), ("bush_berry", 1), ("blueberry", 1)]),
    ([(0, 290), (128, 290), (122, 1294), (0, 1294)], 56,
     [("spruce", 4), ("oak_dark", 2), ("poplar", 2), ("birch", 1), ("oak", 1), ("bush_green", 1)]),
    ([(196, 575), (285, 575), (238, 700), (215, 900), (238, 990), (196, 1060)], 44,
     [("apple", 1), ("birch", 1), ("bush_green", 3), ("bush_berry", 2), ("bush_pink", 1)]),
    ([(310, 1070), (500, 1005), (800, 985), (1050, 1015), (1250, 1062), (1500, 1125), (1500, 1165), (310, 1165)], 58,
     [("oak", 2), ("apple", 2), ("blossom", 1), ("birch", 2), ("tree_classic", 1), ("bush_green", 3),
      ("bush_berry", 1), ("bush_pink", 1)]),
    ([(0, 1238), (1944, 1238), (1944, 1294), (0, 1294)], 54,
     [("spruce", 3), ("oak_dark", 2), ("poplar", 2), ("oak", 1)]),
    ([(1868, 270), (1944, 270), (1944, 1294), (1868, 1294)], 56,
     [("spruce", 4), ("oak_dark", 2), ("poplar", 2), ("birch", 1)]),
    ([(1430, 1010), (1440, 900), (1430, 780), (1520, 765), (1610, 760), (1700, 780), (1700, 1100), (1360, 1110)], 54,
     [("oak", 2), ("oak_dark", 3), ("spruce", 2), ("birch", 2), ("tree_leafy", 1), ("bush_green", 2)]),
]

WILLOWS = [(-640, 230), (-380, 210), (60, 70), (230, -120), (-860, -150)]   # around the lake (map pt)


# MARK: - Geometry helpers

def smooth(pts, step):
    """Catmull-Rom through `pts` (open), resampled every `step`."""
    p = np.asarray(pts, float)
    p = np.vstack([p[0] * 2 - p[1], p, p[-1] * 2 - p[-2]])
    dense = []
    for i in range(1, len(p) - 2):
        p0, p1, p2, p3 = p[i - 1], p[i], p[i + 1], p[i + 2]
        for t in np.linspace(0, 1, 24, endpoint=False):
            t2, t3 = t * t, t * t * t
            dense.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2 + (-p0 + 3 * p1 - 3 * p2 + p3) * t3))
    dense.append(p[-2])
    dense = np.array(dense)
    seg = np.linalg.norm(np.diff(dense, axis=0), axis=1)
    cum = np.concatenate([[0], np.cumsum(seg)])
    t = np.arange(0, cum[-1], step)
    return np.stack([np.interp(t, cum, dense[:, 0]), np.interp(t, cum, dense[:, 1])], axis=1)


def inside(poly, x, y):
    poly = np.asarray(poly)
    xs, ys = poly[:, 0], poly[:, 1]
    xj, yj = np.roll(xs, 1), np.roll(ys, 1)
    hit = ((ys > y) != (yj > y)) & (x < (xj - xs) * (y - ys) / (yj - ys + 1e-12) + xs)
    return bool(np.count_nonzero(hit) % 2)


def dist_to(points, x, y):
    return float(np.min(np.hypot(points[:, 0] - x, points[:, 1] - y)))


# MARK: - Art

def render_art(force):
    os.makedirs(TEX_DIR, exist_ok=True)
    rng = np.random.default_rng(20261101)
    sizes = {}

    def save(name, img):
        path = os.path.join(TEX_DIR, name + ".png")
        img.save(path, optimize=True)
        sizes[name] = img.size

    def cached(name):
        path = os.path.join(TEX_DIR, name + ".png")
        if not force and os.path.exists(path):
            sizes[name] = Image.open(path).size
            return True
        return False

    if not all(cached("map_grass_%d%d" % (r, c)) for r in range(2) for c in range(2)):
        tiles = ground.grass_tiles(768, 2, rng)
        for r in range(2):
            for c in range(2):
                save("map_grass_%d%d" % (r, c), tiles[r][c].convert("RGBA"))
    if not all(cached("map_ocean_%d" % i) for i in range(3)):
        strip, _ = ground.ocean_strip(1536, 400, 1.5, rng)
        for i in range(3):
            save("map_ocean_%d" % i, strip.crop((i * 768, 0, (i + 1) * 768, strip.height)))
    if not all(cached("map_sand_%d" % i) for i in range(3)):
        strip, _ = ground.sand_strip(1536, 300, 2.0, rng, None)
        for i in range(3):
            save("map_sand_%d" % i, strip.crop((i * 1024, 0, (i + 1) * 1024, strip.height)))
    for i in range(3):
        if not cached("map_road_%d" % i):
            save("map_road_%d" % i, ground.road_piece(72, 110, 3, rng))
    if not cached("map_lake"):
        img, _ = lakeart.lake(LAKE_SIZE[0], LAKE_SIZE[1], 2.0, np.random.default_rng(3), curb=13)
        save("map_lake", img)

    trees = {"map_oak": lambda r: objects.oak(r), "map_oak_dark": lambda r: objects.oak(r, base="#3f8a2c"),
             "map_apple": objects.apple, "map_blossom": objects.blossom_tree, "map_birch": objects.birch,
             "map_willow": objects.willow, "map_spruce": objects.spruce, "map_poplar": objects.poplar}
    for name, fn in trees.items():
        if not (cached(name) and cached(name + "_crown")):
            full, top = fn(rng)
            save(name, full)
            save(name + "_crown", top)
    singles = {
        "map_bush_green": lambda r: objects.bush(r), "map_bush_pink": lambda r: objects.bush(r, blossom="#f39ab8"),
        "map_bush_berry": lambda r: objects.bush(r, "#3f8a2c", berries=rgb("#c0283a")),
        "map_daisies": lambda r: objects.flowers(r), "map_poppies": lambda r: objects.flowers(r, petal="#e2402e", centre="#2c2621"),
        "map_reeds_0": lambda r: objects.reeds(r), "map_reeds_1": lambda r: objects.reeds(r),
        "map_deck": props.deck, "map_lamp": props.lamp, "map_swan": props.swan, "map_crane": props.crane_sculpture,
        "map_lily_0": lambda r: props.lily_pad(r), "map_lily_1": lambda r: props.lily_pad(r, True),
        "map_bench": props.bench, "map_rock_0": props.rock, "map_rock_1": props.rock,
        "map_tuft_0": props.grass_tuft, "map_tuft_1": props.grass_tuft, "map_tuft_2": props.grass_tuft,
        "map_ball": props.beach_ball, "map_towel": props.towel, "map_shell": props.shell, "map_starfish": props.starfish,
    }
    for name, fn in singles.items():
        if not cached(name):
            save(name, fn(rng))
    if not (cached("map_umbrella") and cached("map_umbrella_top")):
        full, top = props.umbrella(rng)
        save("map_umbrella", full)
        save("map_umbrella_top", top)
    return sizes


# MARK: - Scene writing that respects hand edits

class GuardedWriter:
    """Writes scenes, but skips ones changed by hand since this tool last wrote them."""

    def __init__(self, writer, force):
        self.writer, self.force = writer, force
        self.manifest = json.load(open(MANIFEST)) if os.path.exists(MANIFEST) else {}
        self.skipped = []

    @staticmethod
    def _sha(path):
        return hashlib.sha1(open(path, "rb").read()).hexdigest()

    def write_scene(self, path, children, size):
        key = os.path.relpath(path, GAME)
        if os.path.exists(path) and not self.force and self.manifest.get(key) != self._sha(path):
            self.skipped.append(key)
            return
        self.writer.write_scene(path, children, size)
        self.manifest[key] = self._sha(path)

    def save(self):
        with open(MANIFEST, "w") as f:
            json.dump(self.manifest, f, indent=1, sort_keys=True)


# MARK: - Node scenes

def write_node_scenes(writer, px):
    os.makedirs(NODES_DIR, exist_ok=True)
    for kind, (file, tex, size) in TREE_TYPES.items():
        if tex is None:
            continue
        writer.write_scene(os.path.join(NODES_DIR, file + ".sks"), [
            sks.Sprite("Tree", tex, (0, 0), (size, size), px[tex], custom_class="TreeNode"),
            sks.Sprite("Tree_canopy", tex + "_crown", (0, 0), (size, size), px[tex + "_crown"], custom_class="TreeCanopyNode"),
        ], (size, size))
    for kind, (file, tex, size) in BUSH_TYPES.items():
        if tex is not None:
            writer.write_scene(os.path.join(NODES_DIR, file + ".sks"),
                               [sks.Sprite("Bush", tex, (0, 0), (size, size), px[tex], custom_class="BushNode")], (size, size))
    for kind, (file, tex, size) in FLOWER_TYPES.items():
        writer.write_scene(os.path.join(NODES_DIR, file + ".sks"),
                           [sks.Sprite("Flower", tex, (0, 0), (size, size), px[tex], custom_class="FlowerNode")], (size, size))
    writer.write_scene(os.path.join(NODES_DIR, "Beach Umbrella.sks"), [
        sks.Sprite("Umbrella", "map_umbrella", (0, 0), (72, 84), px["map_umbrella"]),
        sks.Sprite("Umbrella_canopy", "map_umbrella_top", (0, 0), (72, 84), px["map_umbrella_top"], custom_class="TreeCanopyNode"),
    ], (72, 84))


# MARK: - Layout

class Layout:
    def __init__(self, px):
        self.px = px
        self.rng = np.random.default_rng(7)
        self.roads = {name: smooth(from_sketch(pts), 4.0) for name, pts in (("outer", ROAD_OUTER), ("inner", ROAD_INNER))}
        self.road_pts = np.vstack(list(self.roads.values()))
        _, shore = lakeart.lake(LAKE_SIZE[0], LAKE_SIZE[1], 0.25, np.random.default_rng(3), curb=13)
        self.shore = np.array([(LAKE_CENTER[0] + x, LAKE_CENTER[1] + y) for x, y in shore])
        self.placed = []          # (x, y, radius) of trunks / props already on the map

    def sprite(self, name, tex, pos, size, **kw):
        return sks.Sprite(name, tex, (round(pos[0], 1), round(pos[1], 1)), size, self.px[tex], **kw)

    def free(self, x, y, r, road_clear, lake_clear=30.0):
        if not (-MAP_W / 2 + 18 < x < MAP_W / 2 - 18 and -MAP_H / 2 + 14 < y < 560):
            return False
        if dist_to(self.road_pts, x, y) < road_clear:
            return False
        if inside(self.shore, x, y) or dist_to(self.shore, x, y) < lake_clear:
            return False
        return all(math.hypot(x - px, y - py) >= max(r, pr) for px, py, pr in self.placed)

    # ground and coast

    def ground(self):
        tiles = []
        for i in range(12):
            for j in range(8):
                x, y = -1536 + 128 + 256 * i, -1024 + 128 + 256 * j
                # a hair larger than the grid so no seams open up between tiles
                tiles.append(self.sprite("Grass", "map_grass_%d%d" % ((7 - j) % 2, i % 2), (x, y), (257, 257), z=-100))
        return sks.Group("Ground", tiles)

    def coast(self):
        nodes = []
        for i in range(6):
            x = -1536 + 256 + 512 * i
            nodes.append(self.sprite("Sand", "map_sand_%d" % (i % 3), (x, 850 - 150), (513, 300), z=-95))
        for i in range(6):
            x = -1536 + 256 + 512 * i
            nodes.append(self.sprite("Ocean", "map_ocean_%d" % (i % 3), (x, 1090 - 200), (513, 400), z=-94,
                                     custom_class="WaterNode"))
        return sks.Group("Coast", nodes)

    def roads_group(self):
        groups = []
        for name, pts in self.roads.items():
            path = pts[::11]                     # ~44 pt apart
            pieces = []
            for k, (x, y) in enumerate(path):
                a, b = path[max(k - 1, 0)], path[min(k + 1, len(path) - 1)]
                ang = math.atan2(b[1] - a[1], b[0] - a[0]) - math.pi / 2
                pieces.append(self.sprite("Road", "map_road_%d" % (k % 3), (x, y), (72, 110), z=-90, rot=round(ang, 4)))
            groups.append(sks.Group("Road %s" % name.capitalize(), pieces))
        return groups

    # lake

    def lake_group(self):
        rng = self.rng
        cx, cy = LAKE_CENTER
        nodes = [self.sprite("Lake", "map_lake", LAKE_CENTER, LAKE_SIZE, z=-80, custom_class="WaterNode")]
        shore = self.shore
        centroid = shore.mean(axis=0)
        # deck on the lower-left bank, as in the references
        i = int(np.argmin(shore[:, 0] * 0.55 + shore[:, 1]))
        p = shore[i]
        t = shore[(i + 6) % len(shore)] - shore[i - 6]
        t /= np.linalg.norm(t)
        n = np.array([t[1], -t[0]])
        if np.dot(n, p - centroid) < 0:
            n = -n
        ang = math.atan2(t[1], t[0])
        if abs(ang) > math.pi / 2:
            ang += math.pi
            t = -t
        deck_c = p + n * 30
        nodes.append(self.sprite("Deck", "map_deck", deck_c, (180, 96), z=-79, rot=round(ang, 4)))
        self.placed.append((deck_c[0], deck_c[1], 95))
        for s in (-1, 1):   # lamps on the water-side corners
            lp = deck_c - n * 36 + t * s * 82
            nodes.append(self.sprite("Lamp", "map_lamp", lp + np.array([0, 22]), (20, 56), z=-70))
        crane = p - n * 70 + t * 40
        nodes.append(self.sprite("Crane Sculpture", "map_crane", crane, (44, 56), z=-78))
        # benches on land next to the deck
        for s in (-1, 1):
            bp = deck_c + n * 78 + t * s * 70
            nodes.append(self.sprite("Bench", "map_bench", bp, (44, 28), z=-70))
            self.placed.append((bp[0], bp[1], 40))
        # lamps along the bank
        for k in (0.2, 0.45, 0.7):
            j = int(k * len(shore))
            q, qn = shore[j], shore[j] - centroid
            qn /= np.linalg.norm(qn)
            pos = q + qn * 38
            if dist_to(self.road_pts, *pos) > 50:
                nodes.append(self.sprite("Lamp", "map_lamp", pos + np.array([0, 22]), (20, 56), z=-70))
                self.placed.append((pos[0], pos[1], 30))
        # water life
        def water_spot(min_shore, max_shore):
            for _ in range(500):
                x = rng.uniform(cx - LAKE_SIZE[0] / 2, cx + LAKE_SIZE[0] / 2)
                y = rng.uniform(cy - LAKE_SIZE[1] / 2, cy + LAKE_SIZE[1] / 2)
                d = dist_to(shore, x, y)
                if inside(shore, x, y) and min_shore <= d <= max_shore and math.hypot(x - crane[0], y - crane[1]) > 60 \
                        and math.hypot(x - deck_c[0], y - deck_c[1]) > 110:
                    return x, y
            return None
        for k in range(16):
            spot = water_spot(14, 70)
            if spot:
                nodes.append(self.sprite("Lily Pad", "map_lily_%d" % (k % 4 == 0), spot, (22, 22), z=-79,
                                         rot=round(rng.uniform(0, 6.28), 3)))
        for _ in range(2):
            spot = water_spot(80, 400)
            if spot:
                nodes.append(self.sprite("Swan", "map_swan", spot, (36, 30), z=-78, scale=(rng.choice([-1.0, 1.0]), 1.0)))
        # reeds where the references have them: the west end and along the north bank
        for k in (0.03, 0.08, 0.13, 0.9, 0.95, 0.55):
            j = int(k * len(shore))
            q = shore[j]
            qn = q - centroid
            qn /= np.linalg.norm(qn)
            pos = q - qn * 4
            if math.hypot(pos[0] - deck_c[0], pos[1] - deck_c[1]) > 120:
                nodes.append(self.sprite("Reeds", "map_reeds_%d" % (j % 2), pos + np.array([0, 24]), (50, 60), z=-70,
                                         scale=(rng.choice([-1.0, 1.0]), 1.0)))
        return sks.Group("Lake", nodes)

    # beach

    def beach_group(self, umbrella_file):
        nodes = [sks.Ref("Beach Umbrella", umbrella_file, (285, 655), z=0)]
        nodes.append(self.sprite("Towel", "map_towel", (230, 640), (46, 26), z=-85, rot=0.12))
        nodes.append(self.sprite("Towel", "map_towel", (-470, 660), (46, 26), z=-85, rot=-0.2))
        nodes.append(self.sprite("Beach Ball", "map_ball", (-30, 672), (16, 16), z=-84))
        rng = self.rng
        for k in range(10):
            x, y = rng.uniform(-1400, 1400), rng.uniform(625, 700)
            tex = "map_starfish" if k % 3 == 0 else "map_shell"
            nodes.append(self.sprite("Shell", tex, (x, y), (10, 10), z=-85, rot=round(rng.uniform(-0.6, 0.6), 3)))
        return sks.Group("Beach", nodes)

    # vegetation

    def vegetation(self):
        rng = self.rng
        refs = []

        def add(kind, x, y):
            table = TREE_TYPES if kind in TREE_TYPES else BUSH_TYPES if kind in BUSH_TYPES else FLOWER_TYPES
            file, _, size = table[kind]
            s = rng.uniform(0.9, 1.12) if kind in TREE_TYPES else rng.uniform(0.85, 1.15)
            # trunks have physics off-centre, so only bushes and flowers get mirrored
            flip = 1.0 if kind in TREE_TYPES else rng.choice([-1.0, 1.0])
            # node origin is the sprite centre; trunks stand at 12 % of the height above the bottom
            oy = size * s * (0.38 if kind in TREE_TYPES else 0.3)
            refs.append(sks.Ref(kind.replace("_", " ").title(), file, (round(x, 1), round(y + oy, 1)),
                                scale=(round(flip * s, 3), round(s, 3))))

        for x, y in WILLOWS:
            if self.free(x, y, 70, 56):
                add("willow", x, y)
                self.placed.append((x, y, 70))
        for poly, spacing, mix in ZONES:
            poly_map = from_sketch(poly)
            xs = [p[0] for p in poly_map]
            ys = [p[1] for p in poly_map]
            kinds = [k for k, w in mix for _ in range(w)]
            area = (max(xs) - min(xs)) * (max(ys) - min(ys))
            for _ in range(int(area / spacing ** 2 * 6)):
                x, y = rng.uniform(min(xs), max(xs)), rng.uniform(min(ys), max(ys))
                if not inside(poly_map, x, y):
                    continue
                kind = kinds[rng.integers(len(kinds))]
                r = spacing if kind in TREE_TYPES else spacing * 0.6
                if self.free(x, y, r, 56 if kind in TREE_TYPES else 46):
                    add(kind, x, y)
                    self.placed.append((x, y, r))
        # flowers scattered in the meadows
        for _ in range(900):
            x, y = rng.uniform(-1450, 1450), rng.uniform(-960, 540)
            if self.free(x, y, 40, 46, 45) and len([r for r in refs if r.file in ("Daisies", "Poppies")]) < 70:
                add("daisies" if rng.random() < 0.6 else "poppies", x, y)
                self.placed.append((x, y, 26))
        refs.sort(key=lambda r: -r.pos[1])      # nearer (lower) things draw on top
        return sks.Group("Vegetation", refs)

    def decor(self):
        rng = self.rng
        nodes = []
        for _ in range(1400):
            if len(nodes) >= 170:
                break
            x, y = rng.uniform(-1480, 1480), rng.uniform(-980, 545)
            if dist_to(self.road_pts, x, y) < 40 or inside(self.shore, x, y) or dist_to(self.shore, x, y) < 20:
                continue
            if any(math.hypot(x - px, y - py) < 22 for px, py, _ in self.placed):
                continue
            if rng.random() < 0.08:
                nodes.append(self.sprite("Rock", "map_rock_%d" % rng.integers(2), (x, y), (24, 24), z=-60,
                                         scale=(rng.choice([-1.0, 1.0]), 1.0)))
            else:
                s = rng.uniform(0.8, 1.2)
                nodes.append(self.sprite("Grass Tuft", "map_tuft_%d" % rng.integers(3), (x, y), (18, 18), z=-60,
                                         scale=(round(rng.choice([-1.0, 1.0]) * s, 3), round(s, 3))))
        return sks.Group("Decor", nodes)

    def build(self):
        lake = self.lake_group()
        children = [self.ground(), self.coast()] + self.roads_group() + [lake, self.beach_group("Beach Umbrella"),
                                                                           self.vegetation(), self.decor()]
        children += [
            sks.Group("playerSpawn", [], pos=(-1080.0, 470.0)),
            sks.Group("femaleSpawn", [], pos=(-960.0, 420.0)),
            sks.Sprite("worldBounds", None, (0, 0), (MAP_W, MAP_H), (0, 0), z=-200, hidden=True, color=(0, 0, 0, 0)),
        ]
        return children


# MARK: - Preview

def preview(children, px_sizes, out, scale=0.5, crop=None):
    """Composite the level the way SpriteKit would (z, then tree order)."""
    items = []

    def visit(node, ox, oy, z, order, parent_scale=(1, 1), parent_rot=0.0):
        if isinstance(node, sks.Group):
            for c in node.children:
                visit(c, ox + node.pos[0], oy + node.pos[1], z + node.z, order)
        elif isinstance(node, sks.Ref):
            file = node.file
            for kind, table in ((TREE_TYPES, None), (BUSH_TYPES, None), (FLOWER_TYPES, None)):
                for name, (f, tex, size) in kind.items():
                    if f == file:
                        if tex is None:
                            tex = {"Tree": "../tree", "Tree 2": "../tree2", "Bush 1": "../bush1"}[f]
                        items.append((z + node.z, len(items), tex, (ox + node.pos[0], oy + node.pos[1]), (size, size),
                                      node.scale, node.rot))
            if file == "Beach Umbrella":
                items.append((z + node.z, len(items), "map_umbrella", (ox + node.pos[0], oy + node.pos[1]), (72, 84),
                              node.scale, node.rot))
        elif isinstance(node, sks.Sprite) and node.texture and not node.hidden:
            items.append((z + node.z, len(items), node.texture, (ox + node.pos[0], oy + node.pos[1]), node.size,
                          node.scale, node.rot))

    for c in children:
        visit(c, 0, 0, 0, 0)
    items.sort(key=lambda it: (it[0], it[1]))
    x0, y0, x1, y1 = crop or (-MAP_W / 2, -MAP_H / 2, MAP_W / 2, MAP_H / 2)
    W, H = int((x1 - x0) * scale), int((y1 - y0) * scale)
    canvas = Image.new("RGBA", (W, H), (0, 0, 0, 255))
    cache = {}
    for z, _, tex, (x, y), (w, h), (sx, sy), rot in items:
        if x + w < x0 - 100 or x - w > x1 + 100 or y + h < y0 - 100 or y - h > y1 + 100:
            continue
        key = (tex, round(w * abs(sx) * scale), round(h * abs(sy) * scale), sx < 0)
        if key not in cache:
            path = os.path.join(TEX_DIR, tex + ".png")
            img = Image.open(path).convert("RGBA")
            tw, th = max(1, key[1]), max(1, key[2])
            img = img.resize((tw, th), Image.LANCZOS)
            if sx < 0:
                img = img.transpose(Image.FLIP_LEFT_RIGHT)
            cache[key] = img
        img = cache[key]
        if abs(rot) > 1e-3:
            img = img.rotate(math.degrees(rot), expand=True, resample=Image.BICUBIC)
        cx, cy = (x - x0) * scale, (y1 - y) * scale
        canvas.alpha_composite(img, (int(cx - img.width / 2), int(cy - img.height / 2)))
    canvas.convert("RGB").save(out)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--force-art", action="store_true", help="re-render textures that already exist")
    ap.add_argument("--force-scenes", action="store_true", help="overwrite scenes even if edited in Xcode")
    ap.add_argument("--preview", help="write preview images to this directory")
    args = ap.parse_args()
    px = render_art(args.force_art)
    writer = GuardedWriter(sks.Writer(os.path.join(GAME, "Scenes", "Nodes"), os.path.join(GAME, "Scenes", "Levels")),
                           args.force_scenes)
    write_node_scenes(writer, px)
    layout = Layout(px)
    children = layout.build()
    writer.write_scene(LEVEL_PATH, children, (MAP_W, MAP_H))
    writer.save()
    count = sum(len(c.children) if isinstance(c, sks.Group) else 1 for c in children)
    print("LakeLevel.sks: %d nodes" % count)
    for key in writer.skipped:
        print("kept hand-edited %s (use --force-scenes to overwrite)" % key)
    if args.preview:
        os.makedirs(args.preview, exist_ok=True)
        preview(children, px, os.path.join(args.preview, "map_overview.png"), 0.4)
        preview(children, px, os.path.join(args.preview, "map_lake.png"), 1.0, (-860, -480, 260, 260))
        preview(children, px, os.path.join(args.preview, "map_beach.png"), 1.0, (-1500, 300, -400, 1000))
        print("preview in", args.preview)


if __name__ == "__main__":
    main()
