"""Write SpriteKit .sks scenes the way Xcode's Scene Editor does.

Nodes are cloned from objects in scenes saved by Xcode itself (the project's
Tree 2.sks and ForestLevel.sks) and only the fields we need are patched, so the
result opens and edits in the Scene Editor like any hand-made scene.
"""
import os
import plistlib
from dataclasses import dataclass, field

UID = plistlib.UID


@dataclass
class Sprite:
    name: str
    texture: str
    pos: tuple
    size: tuple
    tex_px: tuple
    z: float = 0.0
    rot: float = 0.0          # radians, counter-clockwise
    scale: tuple = (1.0, 1.0)
    custom_class: str = None
    hidden: bool = False
    color: tuple = None       # rgba for texture-less sprites


@dataclass
class Ref:
    name: str
    file: str
    pos: tuple
    z: float = 0.0
    rot: float = 0.0
    scale: tuple = (1.0, 1.0)


@dataclass
class Group:
    name: str
    children: list = field(default_factory=list)
    pos: tuple = (0.0, 0.0)
    z: float = 0.0


def _num(v):
    return ("%.4f" % v).rstrip("0").rstrip(".") if v != int(v) else str(int(v))


def _pt(x, y):
    return "{%s, %s}" % (_num(x), _num(y))


class _Templates:
    def __init__(self, nodes_dir, levels_dir):
        tree = plistlib.load(open(os.path.join(nodes_dir, "Tree 2.sks"), "rb"))
        level = plistlib.load(open(os.path.join(levels_dir, "ForestLevel.sks"), "rb"))
        self.tree, self.level = tree, level
        to = tree["$objects"]
        lo = level["$objects"]
        R = lambda objs, v: objs[v.data] if isinstance(v, UID) else v
        root = R(to, tree["$top"]["root"])
        kids = [R(to, k) for k in R(to, root["_children"])["NS.objects"]]
        self.sprite = (to, tree["$top"]["root"], [k.data for k in R(to, root["_children"])["NS.objects"]][0])
        lroot = R(lo, level["$top"]["root"])
        lk = R(lo, lroot["_children"])["NS.objects"]
        self.ref = self.node = self.colored = None
        for uid in lk:
            o = R(lo, uid)
            cls = R(lo, o["$class"])["$classname"]
            nm = R(lo, o.get("_name"))
            if cls == "SKReferenceNode" and R(lo, o.get("_referenceFileName")) not in (None, "$null"):
                self.ref = (lo, uid.data)
            elif cls == "SKNode" and nm == "playerSpawn":
                self.node = (lo, uid.data)
            elif cls == "SKSpriteNode" and nm == "SKSpriteNode_Background":
                self.colored = (lo, uid.data)
        assert self.ref and self.node and self.colored, "template nodes missing"


class Writer:
    def __init__(self, nodes_dir, levels_dir):
        self.t = _Templates(nodes_dir, levels_dir)

    # MARK: archive plumbing

    def _begin(self):
        self.objs = ["$null"]
        self.classes = {}

    def _add(self, o):
        self.objs.append(o)
        return UID(len(self.objs) - 1)

    def _copy(self, src, uid, memo, skip=()):
        if not isinstance(uid, UID):
            return uid
        if uid.data == 0:
            return UID(0)
        o = src[uid.data]
        if isinstance(o, dict) and "$classname" in o:          # class descriptor: share
            name = o["$classname"]
            if name not in self.classes:
                self.classes[name] = self._add(dict(o))
            return self.classes[name]
        key = (id(src), uid.data)
        if key in memo:
            return memo[key]
        if isinstance(o, dict):
            new = {}
            ref = self._add(new)
            memo[key] = ref
            for k, v in o.items():
                if k in skip:
                    new[k] = v
                elif isinstance(v, list):
                    new[k] = [self._copy(src, x, memo) for x in v]
                else:
                    new[k] = self._copy(src, v, memo)
            return ref
        ref = self._add(o if not isinstance(o, list) else list(o))
        memo[key] = ref
        return ref

    def _str(self, s):
        return self._add(s)

    def _value(self, like_uid, key, text):
        """New NSValue like the one at `like_uid`, holding `text` (e.g. "{1, 2}")."""
        v = dict(self.objs[like_uid.data])
        v[key] = self._add(text)
        return self._add(v)

    def _array(self, uids, like):
        arr = {"$class": self._class_like(like), "NS.objects": list(uids)}
        return self._add(arr)

    def _class_like(self, name):
        if name not in self.classes:
            defaults = {"NSMutableArray": ["NSMutableArray", "NSArray", "NSObject"],
                        "NSArray": ["NSArray", "NSObject"],
                        "NSMutableDictionary": ["NSMutableDictionary", "NSDictionary", "NSObject"]}
            self.classes[name] = self._add({"$classname": name, "$classes": defaults[name]})
        return self.classes[name]

    def _dict(self, items):
        return self._add({"$class": self._class_like("NSMutableDictionary"),
                          "NS.keys": [self._str(k) for k, _ in items], "NS.objects": [v for _, v in items]})

    # MARK: nodes

    def _common(self, o, name, pos, z, rot=0.0, scale=(1.0, 1.0), children=()):
        o["_name"] = self._str(name)
        o["_position"] = self._value(o["_position"], "NS.pointval", _pt(*pos))
        # SpriteKit archives every scalar as its own object, referenced by UID.
        o["_zPosition"] = self._add(float(z))
        o["_zRotation"] = self._add(float(rot))
        o["_xScale"], o["_yScale"] = self._add(float(scale[0])), self._add(float(scale[1]))
        o["_children"] = self._array(children, "NSMutableArray")

    def _emit(self, n):
        if isinstance(n, Group):
            src, uid = self.t.node
            ref = self._copy(src, UID(uid), {}, skip=("_children",))
            kids = [self._emit(c) for c in n.children]
            self._common(self.objs[ref.data], n.name, n.pos, n.z, children=kids)
            return ref
        if isinstance(n, Ref):
            src, uid = self.t.ref
            ref = self._copy(src, UID(uid), {}, skip=("_children",))
            o = self.objs[ref.data]
            self._common(o, n.name, n.pos, n.z, n.rot, n.scale)
            o["_referenceFileName"] = self._str(n.file)
            return ref
        if isinstance(n, Sprite):
            if n.texture is None:
                src, uid = self.t.colored
                ref = self._copy(src, UID(uid), {}, skip=("_children",))
            else:
                src, root_uid, uid = self.t.sprite
                ref = self._copy(src, UID(uid), {}, skip=("_children",))
            o = self.objs[ref.data]
            self._common(o, n.name, n.pos, n.z, n.rot, n.scale)
            w, h = n.size
            o["_bounds"] = self._value(o["_bounds"], "NS.rectval", "{%s, {%s, %s}}" % (_pt(-w / 2, -h / 2), _num(w), _num(h)))
            o["_hidden"] = self._add(bool(n.hidden))
            if n.texture is not None:
                tex = self.objs[o["_texture"].data]
                tex["_imgName"] = self._str(n.texture)
                tex["_size"] = self._value(tex["_size"], "NS.sizeval", _pt(*n.tex_px))
                tex["_pixelSize"] = self._value(tex["_pixelSize"], "NS.sizeval", _pt(*n.tex_px))
                items = []
                if n.custom_class:
                    items.append(("_PB_previewSKNodeCustomClassName", self._str(n.custom_class)))
                items.append(("_PB_previewSpriteShaderUniforms", self._array([], "NSArray")))
                o["_info"] = self._dict(items)
            if n.color is not None:
                for key, v in zip(("_baseColorR", "_baseColorG", "_baseColorB", "_baseColorA"), n.color):
                    o[key] = self._add(float(v))
            return ref
        raise TypeError(n)

    def write_scene(self, path, children, size, background=(0.42, 0.66, 0.24)):
        """Write a scene of `size` points (anchor 0.5, 0.5) holding `children`."""
        self._begin()
        src = self.t.tree["$objects"]
        memo = {}
        # The root object must be $objects[1], as NSKeyedArchiver writes it: Xcode
        # reads that slot from every .sks in the project and crashes otherwise.
        top = {"root": self._copy(src, self.t.tree["$top"]["root"], memo, skip=("_children",))}
        assert top["root"].data == 1
        for k, v in self.t.tree["$top"].items():
            if k != "root":
                top[k] = self._copy(src, v, memo)
        root = self.objs[top["root"].data]
        w, h = size
        kids = [self._emit(c) for c in children]
        root["_children"] = self._array(kids, "NSMutableArray")
        root["Scene_bounds"] = self._value(root["Scene_bounds"], "NS.rectval", "{{0, 0}, %s}" % _pt(w, h))
        root["_visibleRect"] = self._value(root["_visibleRect"], "NS.rectval", "{%s, %s}" % (_pt(-w / 2, -h / 2), _pt(w, h)))
        for key, v in zip(("_backgroundColorR", "_backgroundColorG", "_backgroundColorB"), background):
            root[key] = self._add(float(v))
        info = self.objs[root["_info"].data]
        keys = [self.objs[k.data] for k in info["NS.keys"]]
        vals = list(info["NS.objects"])
        for i, k in enumerate(keys):
            if k == "_PB_previewSKEditorSceneSizeWidth":
                vals[i] = self._add(float(w))
            elif k == "_PB_previewSKEditorSceneSizeHeight":
                vals[i] = self._add(float(h))
        info["NS.objects"] = vals
        archive = {"$version": 100000, "$archiver": "NSKeyedArchiver", "$top": top, "$objects": self.objs}
        with open(path, "wb") as f:
            plistlib.dump(archive, f, fmt=plistlib.FMT_BINARY)


class LevelPatch:
    """Adds nodes to a scene saved by Xcode and keeps everything already in it.

    New nodes are cloned from a plain node and a textured sprite of the same
    scene, like Writer does, and appended to the archive: no existing object
    moves, so hand edits made in the Scene Editor stay as they are.
    """

    def __init__(self, path):
        self.path = path
        self.archive = plistlib.load(open(path, "rb"))
        self.objs = self.archive["$objects"]
        self.root = self.archive["$top"]["root"]
        self.node_tpl = self.sprite_tpl = None
        for uid in self._walk(self.root):
            o = self.objs[uid.data]
            cls = self._class(o)
            if cls == "SKNode" and self.node_tpl is None:
                self.node_tpl = uid
            elif cls == "SKSpriteNode" and self.sprite_tpl is None and isinstance(self._r(o.get("_texture")), dict) \
                    and isinstance(self._r(o.get("_info")), dict):
                self.sprite_tpl = uid
        assert self.node_tpl and self.sprite_tpl, "template nodes missing"

    # MARK: reading

    def _r(self, v):
        return self.objs[v.data] if isinstance(v, UID) else v

    def _class(self, o):
        return self._r(o["$class"])["$classname"]

    def _kids(self, uid):
        arr = self._r(self.objs[uid.data].get("_children"))
        return list(arr["NS.objects"]) if isinstance(arr, dict) else []

    def _walk(self, uid):
        for k in self._kids(uid):
            yield k
            yield from self._walk(k)

    def name(self, uid):
        return self._r(self.objs[uid.data].get("_name"))

    def child(self, parent, name):
        """The first direct child of `parent` (root if None) called `name`."""
        for k in self._kids(parent or self.root):
            if self.name(k) == name:
                return k
        return None

    # MARK: writing

    def _add(self, o):
        self.objs.append(o)
        return UID(len(self.objs) - 1)

    def _clone(self, uid, memo):
        if not isinstance(uid, UID) or uid.data == 0:
            return uid
        o = self.objs[uid.data]
        if not isinstance(o, dict) or "$classname" in o:     # strings, numbers and classes can be shared
            return uid
        if uid.data in memo:
            return memo[uid.data]
        new = {}
        ref = self._add(new)
        memo[uid.data] = ref
        for k, v in o.items():
            if k == "_children":
                new[k] = v                                   # replaced right after
            elif isinstance(v, list):
                new[k] = [self._clone(x, memo) for x in v]
            else:
                new[k] = self._clone(v, memo)
        return ref

    def _set(self, value_uid, key, text):
        self.objs[value_uid.data][key] = self._add(text)

    def _common(self, ref, n, kids):
        o = self.objs[ref.data]
        o["_name"] = self._add(n.name)
        self._set(o["_position"], "NS.pointval", _pt(*n.pos))
        o["_zPosition"] = self._add(float(n.z))
        o["_zRotation"] = self._add(float(getattr(n, "rot", 0.0)))
        sx, sy = getattr(n, "scale", (1.0, 1.0))
        o["_xScale"], o["_yScale"] = self._add(float(sx)), self._add(float(sy))
        tpl_kids = self._r(self.objs[self.node_tpl.data]["_children"])
        o["_children"] = self._add({"$class": tpl_kids["$class"], "NS.objects": kids})

    def _emit(self, n):
        if isinstance(n, Group):
            ref = self._clone(self.node_tpl, {})
            self._common(ref, n, [self._emit(c) for c in n.children])
            return ref
        if isinstance(n, Sprite):
            ref = self._clone(self.sprite_tpl, {})
            self._common(ref, n, [])
            o = self.objs[ref.data]
            w, h = n.size
            self._set(o["_bounds"], "NS.rectval", "{%s, {%s, %s}}" % (_pt(-w / 2, -h / 2), _num(w), _num(h)))
            o["_hidden"] = self._add(bool(n.hidden))
            tex = self.objs[o["_texture"].data]
            tex["_imgName"] = self._add(n.texture)
            self._set(tex["_size"], "NS.sizeval", _pt(*n.tex_px))
            self._set(tex["_pixelSize"], "NS.sizeval", _pt(*n.tex_px))
            info = self.objs[o["_info"].data]
            entries = [(self._r(k), v) for k, v in zip(info["NS.keys"], info["NS.objects"])
                       if self._r(k) != "_PB_previewSKNodeCustomClassName"]
            if n.custom_class:
                entries.insert(0, ("_PB_previewSKNodeCustomClassName", self._add(n.custom_class)))
            info["NS.keys"] = [self._add(k) for k, _ in entries]
            info["NS.objects"] = [v for _, v in entries]
            return ref
        raise TypeError(n)

    def add(self, parent, node):
        """Append `node` (a Group or Sprite) to the children of `parent` (root if None)."""
        ref = self._emit(node)
        arr = self._r(self.objs[(parent or self.root).data]["_children"])
        arr["NS.objects"].append(ref)
        return ref

    def save(self):
        with open(self.path, "wb") as f:
            plistlib.dump(self.archive, f, fmt=plistlib.FMT_BINARY)
