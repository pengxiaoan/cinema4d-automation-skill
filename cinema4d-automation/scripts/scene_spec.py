"""The same plain-data checks run before launching C4D and inside its process."""
import math
import re
from collections import Counter

KINDS = {
    "group": "children", "box": "size fillet", "cylinder": "radius height fillet segments",
    "sphere": "radius segments", "cone": "bottom top height segments",
    "tube": "outer inner height fillet segments", "torus": "radius minor segments",
    "lathe": "points closed smooth segments", "extrude": "points depth smooth",
    "sweep": "points radius closed smooth", "mesh": "points faces smooth",
    "boolean": "operation children"
}
COMMON = {"name", "type", "pos", "rot", "scale", "mat"}
ZERO = (0, 0, 0)
ONE = (1, 1, 1)


def ensure(test, message):
    if not test:
        raise ValueError(message)


def numeric(value):
    return type(value) in (float, int) and math.isfinite(value)


def vector(value, n=3):
    return isinstance(value, (list, tuple)) and len(value) == n and all(numeric(v) for v in value)


def hex_color(value):
    return isinstance(value, str) and re.fullmatch(r"#[a-fA-F0-9]{6}", value)


def keys(obj, allowed, at):
    ensure(isinstance(obj, dict), f"{at} must be an object")
    extra = set(obj) - set(allowed)
    ensure(not extra, f"{at}: unknown keys {sorted(extra)}")


def validate(spec):
    keys(spec, ["name", "unit", "materials", "objects", "studio", "notes"], "scene")
    ensure(isinstance(spec.get("name"), str) and spec["name"].strip(), "scene.name is required")
    ensure(spec.get("unit", "cm") in ("mm", "cm", "m"), "unit must be mm, cm or m")
    palette = spec.get("materials", {})
    ensure(isinstance(palette, dict), "materials must be a dictionary")
    for name, item in palette.items():
        if isinstance(item, str):
            item = {"color": item}
        keys(item, ["color", "finish", "glow"], name)
        ensure(hex_color(item.get("color")), f"{name}: use a #RRGGBB color")
        ensure(item.get("finish", "satin") in ("matte", "satin", "gloss", "metal", "glass"), name + ": finish")
        ensure(numeric(item.get("glow", 0)) and item.get("glow", 0) >= 0, name + ": glow")
    studio = spec.get("studio", {})
    keys(studio, ["size", "azimuth", "elevation", "lens", "margin", "target", "distance",
                  "floor", "ground_y", "brightness", "shadow", "background", "key_light"], "studio")
    key_light = studio.get("key_light", {})
    keys(key_light, ["offset", "size", "brightness"], "studio.key_light")
    if "offset" in key_light:
        offset = key_light["offset"]
        ensure(vector(offset) and any(offset), "key_light.offset must be a nonzero 3D vector")
    if "size" in key_light:
        ensure(numeric(key_light["size"]) and key_light["size"] > 0, "key_light.size must be positive")
    if "brightness" in key_light:
        ensure(numeric(key_light["brightness"]) and key_light["brightness"] >= 0,
               "key_light.brightness must be nonnegative")
    size = studio.get("size", [1200, 1000])
    ensure(vector(size, 2) and all(type(x) is int and 64 <= x <= 8192 for x in size), "size must be two integers in 64..8192")
    for k in ("azimuth", "elevation", "lens", "margin", "distance", "ground_y", "brightness"):
        if k in studio:
            ensure(numeric(studio[k]), "studio." + k)
    for k in ("distance", "lens", "brightness"):
        ensure(studio.get(k, 1) > 0, f"{k} must be positive")
    ensure(0 <= studio.get("margin", 0.09) < .48, "margin must be 0..0.48")
    ensure(-90 <= studio.get("elevation", 24) <= 90, "elevation must be -90..90")
    ensure(vector(studio.get("target", ZERO)), "target must have 3 components")
    ensure(studio.get("shadow", "area") in ("area", "hard", "off"), "unknown shadow setting")
    ensure(hex_color(studio.get("background", "#CAD3DE")), "background must be #RRGGBB")
    ensure(type(studio.get("floor", True)) is bool, "floor must be a boolean")
    counts = Counter()

    def walk(nodes, path, depth):
        ensure(isinstance(nodes, list) and nodes and depth < 48, f"{path}: need a non-empty list, depth < 48")
        for i, node in enumerate(nodes):
            at = f"{path}[{i}]"
            ensure(isinstance(node, dict), f"{at} must be an object")
            t = node.get("type")
            ensure(t in KINDS, f"{at}: unknown type {t!r}")
            ensure(isinstance(node.get("name"), str) and node["name"].strip(), f"{at}: provide a name")
            at += " " + node["name"]
            keys(node, COMMON | set(KINDS[t].split()), at)
            counts[t] += 1
            if "mat" in node:
                ensure(node["mat"] in palette, f"{at}: unknown material {node['mat']}")
            for field in ("pos", "rot", "scale"):
                ensure(vector(node.get(field, ZERO)), f"{at}: {field} must have 3 numbers")
            ensure(min(node.get("scale", ONE)) > 0, at + ": scale must be positive")
            for k in ("smooth", "closed"):
                ensure(type(node.get(k, False)) is bool, at + ": " + k)
            if t in ("group", "boolean"):
                if t == "boolean":
                    ensure(node.get("operation") in ("subtract", "union", "intersect") and
                           isinstance(node.get("children"), list) and len(node["children"]) == 2,
                           f"{at}: specify operation and two operands")
                walk(node.get("children"), at, depth + 1)
                continue
            for k in ("radius", "height", "outer", "inner", "depth", "minor"):
                if k in KINDS[t].split():
                    ensure(numeric(node.get(k)) and node[k] > 0, at + ": positive " + k + " required")
            seg = node.get("segments", 64)
            ensure(type(seg) is int and 3 <= seg <= 2048, at + ": segments must be 3..2048")
            if t == "box":
                ensure(vector(node.get("size")) and min(node["size"]) > 0, at + ": invalid size")
            if t == "cone":
                ensure(all(numeric(node.get(k)) and node[k] >= 0 for k in ("bottom", "top"))
                       and node["bottom"] + node["top"] > 0, at + ": invalid cone radii")
            if t == "tube":
                ensure(node["outer"] > node["inner"], at + ": outer must exceed inner")
            if t == "torus":
                ensure(node["radius"] > node["minor"], at + ": minor must be smaller than radius")
            if "fillet" in node:
                limit = min(node["size"])/2 if t == "box" else min(node["height"]/2,
                        node["radius"] if t == "cylinder" else (node["outer"]-node["inner"])/2)
                ensure(numeric(node["fillet"]) and 0 <= node["fillet"] <= limit, f"{at}: fillet max {limit}")
            if t in ("sweep", "lathe", "extrude", "mesh"):
                pts = node.get("points")
                minimum = 3 if t in ("mesh", "extrude") or node.get("closed", False) else 2
                dim = 2 if t in ("lathe", "extrude") else 3
                ensure(isinstance(pts, list) and len(pts) >= minimum and all(vector(p, dim) for p in pts),
                       f"{at}: need at least {minimum} points with {dim} coordinates")
                if t == "lathe":
                    ensure(all(p[0] >= 0 for p in pts), at + ": negative lathe radius")
                if t == "mesh":
                    faces = node.get("faces")
                    ensure(isinstance(faces, list) and faces and all(isinstance(f, list) and len(f) in (3, 4)
                        and all(type(j) is int and 0 <= j < len(pts) for j in f) and len(set(f)) == len(f)
                        for f in faces), at + ": need non-repeating triangle/quad indices within point list")

    walk(spec.get("objects"), "objects", 0)
    return dict(counts)
