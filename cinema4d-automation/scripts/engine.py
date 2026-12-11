"""Trusted Cinema 4D 2025 runtime for data-only scene specifications."""
from pathlib import Path
import hashlib
import json
import math
import runpy
import sys
import traceback
import c4d

ROOT = Path(__file__).resolve().parent
V = c4d.Vector
ZERO = (0, 0, 0)
ONE = (1, 1, 1)
TYPES = dict(group=c4d.Onull, box=c4d.Ocube, cylinder=c4d.Ocylinder, cone=c4d.Ocone,
             tube=c4d.Otube, sphere=c4d.Osphere, torus=c4d.Otorus, lathe=c4d.Olathe,
             extrude=c4d.Oextrude, sweep=c4d.Osweep, boolean=c4d.Oboole)


def color(value):
    return V(*(int(value[i:i+2], 16)/255 for i in (1, 3, 5)))


def material(doc, name, data):
    if isinstance(data, str):
        data = {"color": data}
    col = color(data["color"])
    m = c4d.BaseMaterial(c4d.Mmaterial)
    m.SetName(name)
    m[c4d.MATERIAL_COLOR_COLOR] = col
    m[c4d.MATERIAL_COLOR_BRIGHTNESS] = 1.0
    finish = data.get("finish", "satin")
    spec, reflection, roughness = {
        "matte": (0., 0., .5), "satin": (.23, .0, .32), "gloss": (.53, .045, .15),
        "metal": (.72, .22, .19), "glass": (.68, .13, .08)}[finish]
    m[c4d.MATERIAL_USE_REFLECTION] = spec > 0
    layer = m.GetReflectionLayerIndex(0) if m.GetReflectionLayerCount() else None
    if layer and spec > 0:
        index = layer.GetDataID()
        m[index + c4d.REFLECTION_LAYER_MAIN_VALUE_SPECULAR] = spec
        m[index + c4d.REFLECTION_LAYER_MAIN_VALUE_REFLECTION] = reflection
        m[index + c4d.REFLECTION_LAYER_MAIN_VALUE_ROUGHNESS] = roughness
    if finish == "glass":
        m[c4d.MATERIAL_USE_TRANSPARENCY] = True
        m[c4d.MATERIAL_TRANSPARENCY_COLOR] = col
        m[c4d.MATERIAL_TRANSPARENCY_BRIGHTNESS] = .86
        m[c4d.MATERIAL_TRANSPARENCY_REFRACTION] = 1.48
    if data.get("glow", 0):
        m[c4d.MATERIAL_USE_LUMINANCE] = True
        m[c4d.MATERIAL_LUMINANCE_COLOR] = col
        m[c4d.MATERIAL_LUMINANCE_BRIGHTNESS] = float(data["glow"])
    doc.InsertMaterial(m)
    m.Update(True, True)
    return m


def paint(obj, mat):
    tag = obj.MakeTag(c4d.Ttexture)
    tag[c4d.TEXTURETAG_MATERIAL] = mat
    obj[c4d.ID_BASEOBJECT_COLOR] = mat[c4d.MATERIAL_COLOR_COLOR]
    obj[c4d.ID_BASEOBJECT_USECOLOR] = c4d.ID_BASEOBJECT_USECOLOR_ALWAYS


def phong(obj):
    tag = obj.GetTag(c4d.Tphong) or obj.MakeTag(c4d.Tphong)
    tag[c4d.PHONGTAG_PHONG_ANGLELIMIT] = True
    tag[c4d.PHONGTAG_PHONG_ANGLE] = math.radians(48)


def curve(generator, pts, smooth, closed):
    ob = c4d.SplineObject(len(pts), c4d.SPLINETYPE_AKIMA if smooth else c4d.SPLINETYPE_LINEAR)
    ob.SetName(generator.GetName() + " · Profile")
    ob.SetAllPoints(pts)
    ob[c4d.SPLINEOBJECT_CLOSED] = closed
    ob.InsertUnderLast(generator)
    ob.Message(c4d.MSG_UPDATE)


def build(node, parent, palette):
    t = node["type"]
    if t == "mesh":
        obj = c4d.PolygonObject(len(node["points"]), len(node["faces"]))
    else:
        obj = c4d.BaseObject(TYPES[t])
    obj.SetName(node["name"])
    obj.InsertUnderLast(parent)
    obj.SetRelPos(V(*node.get("pos", ZERO)))
    obj.SetRelRot(V(*(math.radians(v) for v in node.get("rot", ZERO))))
    obj.SetRelScale(V(*node.get("scale", ONE)))
    if "mat" in node:
        paint(obj, palette[node["mat"]])
    seg = node.get("segments", 96)
    f = float(node.get("fillet", 0))
    if t == "box":
        obj[c4d.PRIM_CUBE_LEN] = V(*node["size"])
        obj[c4d.PRIM_CUBE_DOFILLET] = bool(f)
        if f:
            obj[c4d.PRIM_CUBE_FRAD] = f
            obj[c4d.PRIM_CUBE_SUBF] = 8
    elif t == "sphere":
        obj[c4d.PRIM_SPHERE_RAD] = float(node["radius"])
        obj[c4d.PRIM_SPHERE_SUB] = node.get("segments", 48)
        obj[c4d.PRIM_SPHERE_PERFECT] = node.get("scale", list(ONE)) == list(ONE)
    elif t == "cylinder":
        obj[c4d.PRIM_CYLINDER_RADIUS] = float(node["radius"])
        obj[c4d.PRIM_CYLINDER_HEIGHT] = float(node["height"])
        obj[c4d.PRIM_CYLINDER_SEG] = seg
        obj[c4d.PRIM_CYLINDER_FILLET] = bool(f)
        if f:
            obj[c4d.PRIM_CYLINDER_FILLETRADIUS] = f
            obj[c4d.PRIM_CYLINDER_FSUB] = 6
    elif t == "tube":
        outer, inner = float(node["outer"]), float(node["inner"])
        obj[c4d.PRIM_TUBE_IRAD] = min(inner, 0.01)
        obj[c4d.PRIM_TUBE_ORAD] = outer
        obj[c4d.PRIM_TUBE_IRAD] = inner
        obj[c4d.PRIM_TUBE_HEIGHT] = float(node["height"])
        obj[c4d.PRIM_TUBE_SEG] = seg
        obj[c4d.PRIM_TUBE_FILLET] = bool(f)
        if f:
            obj[c4d.PRIM_TUBE_FILLET_RADIUS] = f
            obj[c4d.PRIM_TUBE_FSUB] = 6
    elif t == "cone":
        obj[c4d.PRIM_CONE_BRAD] = float(node["bottom"])
        obj[c4d.PRIM_CONE_TRAD] = float(node["top"])
        obj[c4d.PRIM_CONE_HEIGHT] = float(node["height"])
        obj[c4d.PRIM_CONE_SEG] = seg
    elif t == "torus":
        obj[c4d.PRIM_TORUS_INNERRAD] = float(node["minor"])
        obj[c4d.PRIM_TORUS_OUTERRAD] = float(node["radius"])
        obj[c4d.PRIM_TORUS_SEG] = seg
        obj[c4d.PRIM_TORUS_CSUB] = 24
    elif t == "mesh":
        obj.SetAllPoints([V(*p) for p in node["points"]])
        for i, face in enumerate(node["faces"]):
            obj.SetPolygon(i, c4d.CPolygon(*face))
    elif t == "boolean":
        obj[c4d.BOOLEOBJECT_TYPE] = {"subtract": c4d.BOOLEOBJECT_TYPE_SUBTRACT,
            "union": c4d.BOOLEOBJECT_TYPE_UNION, "intersect": c4d.BOOLEOBJECT_TYPE_INTERSECT}[node["operation"]]
        obj[c4d.BOOLEOBJECT_HIGHQUALITY] = True
        obj[c4d.BOOLEOBJECT_HIDE_NEW_EDGES] = True
    elif t == "lathe":
        obj[c4d.LATHEOBJECT_SUB] = seg
        curve(obj, [V(r, y, 0) for r, y in node["points"]], node.get("smooth", False), node.get("closed", False))
    elif t == "extrude":
        obj[c4d.EXTRUDEOBJECT_DIRECTION] = c4d.EXTRUDEOBJECT_DIRECTION_Z
        obj[c4d.EXTRUDEOBJECT_EXTRUSIONOFFSET] = float(node["depth"])
        curve(obj, [V(x, y, -node["depth"]/2) for x, y in node["points"]], node.get("smooth", False), True)
    elif t == "sweep":
        section = c4d.BaseObject(c4d.Osplinecircle)
        section.SetName(obj.GetName() + " · Radius")
        section[c4d.PRIM_CIRCLE_RADIUS] = float(node["radius"])
        section.InsertUnderLast(obj)
        curve(obj, [V(*p) for p in node["points"]], node.get("smooth", True), node.get("closed", False))
    if t not in ("group", "boolean") and (t != "mesh" or node.get("smooth", False)):
        phong(obj)
    for child in node.get("children", []):
        build(child, obj, palette)
    obj.Message(c4d.MSG_UPDATE)
    return obj


def evaluate(doc, root):
    doc.ExecutePasses(None, True, True, True, c4d.BUILDFLAGS_NONE)
    points = []
    faces = 0

    def collect(item, matrix):
        nonlocal faces
        matrix = matrix * item.GetMl()
        cached = item.GetDeformCache() or item.GetCache()
        if cached:
            previous = faces
            collect(cached, matrix)
            if faces == previous and item.GetType() in TYPES.values() and item.GetType() != c4d.Onull:
                raise ValueError(f"{item.GetName()}: empty generator. Check the shape and intersections.")
            return
        if item.GetType() in (c4d.Oboole, c4d.Oextrude, c4d.Osweep, c4d.Olathe):
            raise ValueError(f"{item.GetName()}: missing geometry cache.")
        if item.CheckType(c4d.Opolygon) and item.GetPolygonCount():
            faces += item.GetPolygonCount()
            if len(points) < 250000 and item.GetPointCount() < 50000:
                points.extend(matrix * p for p in item.GetAllPoints())
            else:
                center, radius = item.GetMp(), item.GetRad()
                points.extend(matrix * (center + V(x, y, z)) for x in (-radius.x, radius.x)
                             for y in (-radius.y, radius.y) for z in (-radius.z, radius.z))
        for child in item.GetChildren():
            collect(child, matrix)

    collect(root, c4d.Matrix())
    if not points or not faces:
        raise ValueError("C4D evaluated no model polygons. Check profiles, dimensions and Boolean intersections.")
    low = V(*(min(p[i] for p in points) for i in range(3)))
    high = V(*(max(p[i] for p in points) for i in range(3)))
    if not (high - low).GetLength() > 0:
        raise ValueError("Zero model extent")
    return low, high, points, faces


def triplet(v):
    return [round(v[i], 6) for i in range(3)]


def setup_studio(doc, cfg, geometry):
    low, high, points, _ = geometry
    center = (low + high) * .5
    target = V(*cfg["target"]) if "target" in cfg else center
    span = (high - low).GetLength()
    width, height = cfg.get("size", [1200, 1000])
    rd = doc.GetActiveRenderData()
    rd[c4d.RDATA_RENDERENGINE] = c4d.RDATA_RENDERENGINE_STANDARD
    rd[c4d.RDATA_XRES], rd[c4d.RDATA_YRES] = float(width), float(height)
    rd[c4d.RDATA_FILMASPECT] = width / height
    rd[c4d.RDATA_PIXELASPECT] = 1.0
    rd[c4d.RDATA_SAVEIMAGE] = False
    rd[c4d.RDATA_ANTIALIASING] = c4d.RDATA_ANTIALIASING_BEST
    rd[c4d.RDATA_AAMAXLEVEL] = c4d.RDATA_AAMAXLEVEL_2
    rd[c4d.RDATA_AATHRESHOLD] = .055
    stage = c4d.BaseObject(c4d.Onull)
    stage.SetName("Studio · 灯光与相机")
    doc.InsertObject(stage, pred=doc.GetFirstObject())

    def add(kind, name):
        ob = c4d.BaseObject(kind)
        ob.SetName(name)
        ob.InsertUnderLast(stage)
        return ob
    bg = cfg.get("background", "#CAD3DE")
    if cfg.get("floor", True):
        floor = add(c4d.Ofloor, "Ground")
        floor.SetAbsPos(V(0, cfg.get("ground_y", low.y), 0))
        floor[c4d.ID_BASEOBJECT_VISIBILITY_EDITOR] = c4d.OBJECT_OFF
        paint(floor, material(doc, "Ground", {"color": bg, "finish": "matte"}))
    backdrop = add(c4d.Obackground, "Background")
    backdrop[c4d.ID_BASEOBJECT_VISIBILITY_EDITOR] = c4d.OBJECT_OFF
    backdrop_mat = material(doc, "Background", {"color": bg, "finish": "matte", "glow": 1})
    backdrop_mat[c4d.MATERIAL_USE_COLOR] = False
    paint(backdrop, backdrop_mat)
    a, e = (math.radians(cfg.get("azimuth", 30)), math.radians(cfg.get("elevation", 24)))
    direction = V(math.sin(a) * math.cos(e), math.sin(e), -math.cos(a) * math.cos(e))
    lens = float(cfg.get("lens", 62))
    camera = add(c4d.Ocamera, "Hero")
    camera[c4d.CAMERA_FOCUS] = lens
    camera.SetAbsRot(c4d.utils.VectorToHPB(-direction))
    basis = camera.GetMg()
    limit_x = 18.0 / lens * (1.0 - 2.0 * cfg.get("margin", .09))
    limit_y = limit_x * height / width
    def fit(p):
        v = p - target
        return v.Dot(direction) + max(abs(v.Dot(basis.v1)) / limit_x, abs(v.Dot(basis.v2)) / limit_y)
    distance = float(cfg["distance"]) if "distance" in cfg else max(map(fit, points)) * 1.01
    camera.SetAbsPos(target + direction * distance)
    doc.GetActiveBaseDraw().SetSceneCamera(camera)
    right = basis.v1
    key_light = cfg.get("key_light", {})
    for label, x, y, z, intensity, tint in (
            ("Key", -1.15, 1.95, 1.08, .9, (1, .967, .914)),
            ("Fill", 1.42, .74, 1.34, .52, (.84, .91, 1)),
            ("Edge", .18, 1.3, -1.8, .52, (.9, .96, 1))):
        light = add(c4d.Olight, label)
        offset = right * x + V(0, y, 0) + V(math.sin(a), 0, -math.cos(a)) * z
        if label == "Key":
            if "offset" in key_light:
                offset = V(*key_light["offset"])
            intensity = key_light.get("brightness", intensity)
        light.SetAbsPos(center + offset * span)
        light.SetAbsRot(c4d.utils.VectorToHPB(-offset))
        light[c4d.LIGHT_COLOR] = V(*tint)
        light[c4d.LIGHT_BRIGHTNESS] = intensity * cfg.get("brightness", 1.)
        if label == "Key":
            light[c4d.LIGHT_SHADOWTYPE] = {"area": c4d.LIGHT_SHADOWTYPE_AREA, "hard": c4d.LIGHT_SHADOWTYPE_HARD,
                    "off": c4d.LIGHT_SHADOWTYPE_NONE}[cfg.get("shadow", "area")]
            light_size = span * key_light.get("size", .57)
            light[c4d.LIGHT_AREADETAILS_SIZEX] = light_size
            light[c4d.LIGHT_AREADETAILS_SIZEY] = light_size
    return {"distance": round(distance, 5), "target": triplet(target), "size": [width, height]}


def signature(ob):
    tags = [tag[c4d.TEXTURETAG_MATERIAL] for tag in ob.GetTags() if tag.GetType() == c4d.Ttexture]
    m = ob.GetMl()
    return [ob.GetName(), ob.GetType(), [triplet(v) for v in (m.off, m.v1, m.v2, m.v3)],
            [mat.GetName() if mat else None for mat in tags], [signature(child) for child in ob.GetChildren()]]


def run(spec, dest, report, show):
    counts = runpy.run_path(str(ROOT / "scene_spec.py"))["validate"](spec)
    doc = c4d.documents.BaseDocument()
    unit = spec.get("unit", "cm")
    units = doc[c4d.DOCUMENT_DOCUNIT]
    units.SetUnitScale(1.0, getattr(c4d, "DOCUMENT_UNIT_" + unit.upper()))
    doc[c4d.DOCUMENT_DOCUNIT] = units
    doc[c4d.DOCUMENT_COLOR_MANAGEMENT] = c4d.DOCUMENT_COLOR_MANAGEMENT_BASIC
    doc[c4d.DOCUMENT_LINEARWORKFLOW] = True
    doc[c4d.DOCUMENT_CLIPPING_PRESET] = c4d.DOCUMENT_CLIPPING_PRESET_TINY
    root = c4d.BaseObject(c4d.Onull)
    root.SetName(spec["name"])
    doc.InsertObject(root)
    palette = {name: material(doc, name, data) for name, data in spec.get("materials", {}).items()}
    for node in spec["objects"]:
        build(node, root, palette)
    geo = evaluate(doc, root)
    before = signature(root)
    expected_low, expected_high, expected_faces = geo[0], geo[1], geo[3]
    camera = setup_studio(doc, spec.get("studio", {}), geo)
    del geo
    report.update(name=spec["name"], unit=unit, requested=counts, camera=camera)
    scene, preview = dest / "model.c4d", dest / "preview.png"
    if not c4d.documents.SaveDocument(doc, str(scene), c4d.SAVEDOCUMENTFLAGS_DONTADDTORECENTLIST, c4d.FORMAT_C4DEXPORT):
        raise RuntimeError("SaveDocument failed")
    flags = c4d.SCENEFILTER_OBJECTS | c4d.SCENEFILTER_MATERIALS
    loaded = c4d.documents.LoadDocument(str(scene), flags)
    if loaded is None:
        raise RuntimeError("Cannot reload the saved .c4d file")
    model = loaded.GetFirstObject()
    low, high, _, faces = evaluate(loaded, model)
    tolerance = max(1, (expected_high - expected_low).GetLength()) * 1e-6
    geometry_intact = (faces == expected_faces and (low - expected_low).GetLength() <= tolerance
                       and (high - expected_high).GetLength() <= tolerance)
    report.update(geometry_intact=geometry_intact, file=str(scene), preview=str(preview), bytes=scene.stat().st_size,
                  bounds=[triplet(low), triplet(high)], dimensions=triplet(high-low), evaluated_polygons=faces,
                  model_materials=len(palette), material_count=len(loaded.GetMaterials()),
                  structure_intact=before == signature(model),
                  unit_intact=tuple(units.GetUnitScale()) == tuple(loaded[c4d.DOCUMENT_DOCUNIT].GetUnitScale()))
    if not (geometry_intact and report["structure_intact"] and report["unit_intact"]
            and len(loaded.GetMaterials()) == len(doc.GetMaterials())):
        raise ValueError("Round-trip verification failed for geometry, hierarchy, units or materials")
    bitmap = c4d.bitmaps.BaseBitmap()
    width, height = camera["size"]
    bitmap.Init(width, height, 24)
    render = c4d.documents.RenderDocument(loaded, loaded.GetActiveRenderData().GetData(), bitmap,
                                          c4d.RENDERFLAGS_EXTERNAL)
    report["render_result"] = int(render)
    if render != c4d.RENDERRESULT_OK:
        raise RuntimeError("RenderDocument error " + str(render))
    if bitmap.Save(str(preview), c4d.FILTER_PNG) != c4d.IMAGERESULT_OK:
        raise RuntimeError("PNG save failed")
    pixels = {tuple(bitmap.GetPixel(x, y)) for x in range(0, width, max(1, width//29))
              for y in range(0, height, max(1, height//29))}
    report["sample_colors"] = len(pixels)
    if len(pixels) < 2:
        raise RuntimeError("Uniform preview. Check the active camera, visibility and lighting.")
    if show:
        c4d.documents.InsertBaseDocument(loaded)
        c4d.documents.SetActiveDocument(loaded)
        c4d.EventAdd()
    report.update(verified=True, opened=bool(show))


def process(job):
    dest = Path(job["out"])
    token = job["token"]
    if not dest.is_absolute() or not dest.is_dir() or dest.is_symlink():
        raise ValueError("Expected a fresh absolute output directory")
    ticket = dest / ".ticket"
    if ticket.read_text("ascii") != token or set(p.name for p in dest.iterdir()) != {"scene.json", ".ticket"}:
        raise ValueError("Invalid or reused output directory")
    payload = (dest / "scene.json").read_bytes()
    if hashlib.sha256(payload).hexdigest() != job["sha256"]:
        raise ValueError("Input changed after submission")
    ticket.unlink()
    report = {"verified": False, "c4d": c4d.GetC4DVersion(), "host": sys.executable,
              "python": sys.version.split()[0], "scene_sha256": job["sha256"]}
    try:
        run(json.loads(payload), dest, report, job["show"])
    except Exception:
        report["error"] = traceback.format_exc()
    pending = dest / ".check.tmp"
    pending.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    pending.replace(dest / "check.json")
    return report["verified"]
