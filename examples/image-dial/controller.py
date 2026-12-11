"""Parametric desktop rotary controller, reconstructed from reference.png.
All design proportions below use the radius of a major dial mark as one unit.
The shell and the dial are editable native solids in the saved Cinema 4D scene.
"""
import json
from math import cos, radians, sin
from pathlib import Path

R = 40.0  # mm; the reference has no scale
FACE_LEVEL = .478
ROOT = Path(__file__).resolve().parent

def mm(x):
    return round(x * R, 5)

def vector(items):
    return [mm(v) for v in items]

def group(name, objects):
    return {"type": "group", "name": name, "children": objects}

def box(name, mat, size, x, y, z, fillet, heading=0):
    result = {
        "type":"box", "name":name, "mat":mat, "size":vector(size),
        "pos":vector((x, y+FACE_LEVEL, z)), "fillet":mm(fillet),
    }
    if heading:
        result["rot"] = [heading, 0, 0]
    return result

def cylinder(name, mat, r, low, high, fillet=0, x=0, z=0, segments=128):
    return {
        "type":"cylinder", "name":name, "mat":mat, "radius":mm(r),
        "height":mm(high-low), "fillet":mm(fillet), "segments":segments,
        "pos":vector((x, (low+high)/2+FACE_LEVEL, z)),
    }

def tube(name, mat, outer, inner, low, high, fillet=0):
    return {
        "type":"tube", "name":name, "mat":mat, "outer":mm(outer),
        "inner":mm(inner), "height":mm(high-low), "fillet":mm(fillet),
        "segments":144, "pos":vector((0, (low+high)/2+FACE_LEVEL, 0)),
    }

def shell_layer(name, mat, side, low, high, fillet):
    """Rounded enclosure with the stepped bevel highlights visible in the reference."""
    inset = side/2 - fillet
    height = high - low
    y_low, y_high = -height/2 + fillet, height/2 - fillet
    profile = []
    facets = 4
    for band in range(facets + 1):
        ang = radians(-90 + band*90/facets)
        profile.append((fillet*cos(ang), y_low + fillet*sin(ang)))
    for band in range(facets + 1):
        ang = radians(band*90/facets)
        profile.append((fillet*cos(ang), y_high + fillet*sin(ang)))

    vertices, faces, existing, rings = [], [], {}, []
    corners = [(1,1),(-1,1),(-1,-1),(1,-1)]
    for radius, y in profile:
        ring = []
        for quadrant, (sx,sz) in enumerate(corners):
            for step in range(7):
                ang = radians(quadrant*90 + step*15)
                xyz = (mm(sx*inset + radius*cos(ang)), mm(y),
                       mm(sz*inset + radius*sin(ang)))
                if xyz not in existing:
                    existing[xyz] = len(vertices)
                    vertices.append(xyz)
                ring.append(existing[xyz])
        rings.append(ring)

    for lower, upper in zip(rings, rings[1:]):
        for i in range(len(lower)):
            j = (i+1) % len(lower)
            face = list(dict.fromkeys((lower[i], upper[i], upper[j], lower[j])))
            if len(face) >= 3:
                faces.append(face)
    faces.append(list(dict.fromkeys(rings[0])))
    faces.append(list(reversed(list(dict.fromkeys(rings[-1])))))
    return {"type":"mesh", "name":name, "mat":mat, "points":vertices, "faces":faces,
            "smooth":False, "pos":vector((0, (low+high)/2+FACE_LEVEL, 0))}

shell = group("01 · 机壳", [
    shell_layer("圆角底壳", "深灰外壳", 2.533, -FACE_LEVEL, -.314, .071),
    shell_layer("壳体接缝", "黑色密封圈", 2.546, -.35, -.218, .053),
    shell_layer("浅沙色面板", "浅沙色涂层", 2.535, -.254, -.006, .086),
])
collar = group("02 · 安装环", [
    cylinder("外饰圈", "深灰外壳", .846, -.014, .018, .005),
    tube("缎面金属圈", "灰银色金属", .815, .748, .013, .033, .006),
    cylinder("旋钮下缘", "黑色密封圈", .756, .014, .080, .019),
])
ribs = []
for i in range(72):
    az = radians(i*360/72)
    ribs.append(cylinder(f"防滑纹 {i+1:02d}", "石墨色握持面", .0194,
                         .079, .44, .0175,
                         x=.699*sin(az), z=.699*cos(az), segments=18))
heading = 38.0
grip = group("03 · 旋钮", [
    cylinder("握持部内芯", "纹槽", .701, .05, .468, .016),
    group("防滑直纹 · 72 条", ribs),
    cylinder("圆角顶盖", "石墨色顶盖", .710, .409, .514, .046),
    box("朱红指针", "朱红", (.043,.009,.325),
        .51*sin(radians(heading)), .516, .51*cos(radians(heading)), .003, -heading),
])
marks = []
for index in range(31):
    # The fifty-degree interval carries a larger index. The open sector faces the three keys.
    heading = -30 - index * 10
    major = index%5==0
    ring = 1.0 if major else .965
    x = ring*sin(radians(heading))
    z = -ring*cos(radians(heading))
    mat = "朱红" if index>=27 else "刻度黑"
    marks.append(cylinder(f"刻度 {index+1:02d}", mat, .034 if major else .015,
                          -.006, .004, .0018, x=x, z=z, segments=36 if major else 24))
indicators = []
for i,x in enumerate((-.104,0,.104)):
    indicators.append(box("指示条 " + str(i+1),
                          "朱红" if i==0 else "石墨色顶盖",
                          (.074,.011,.039), x, -.0005, -.981, .004))
scene = {
    "name":"桌面旋钮控制器", "unit":"mm",
    "notes":"依据单张参考图制作。主刻度所在圆的半径假设为 40 毫米，底面和被遮挡的刻度按可见结构推估。",
    "materials":{
      "深灰外壳":{"color":"#131D24", "finish":"matte"},
      "黑色密封圈":{"color":"#06090D", "finish":"matte"},
      "浅沙色涂层":{"color":"#C7BA9B", "finish":"matte"},
      "石墨色握持面":{"color":"#18212A", "finish":"matte"},
      "纹槽":{"color":"#080C11", "finish":"matte"},
      "石墨色顶盖":{"color":"#141C23", "finish":"matte"},
      "灰银色金属":{"color":"#606D70", "finish":"matte"},
      "朱红":{"color":"#F51A05", "finish":"matte"},
      "刻度黑":{"color":"#05090E", "finish":"matte"}
    },
    "objects":[shell,collar,grip,group("04 · 刻度",marks),
               group("05 · 面板指示条",indicators)],
    "studio":{"size":[960,780],"azimuth":29.7,"elevation":38.36,"lens":66.94,
              "target":vector((0,FACE_LEVEL-.045,0)), "distance":mm(8.0863),
              "floor":True,"ground_y":0,"background":"#232D37","brightness":1.0,"shadow":"area",
              "key_light":{"offset":[-.91,1.28,-.63],"size":.49,"brightness":.96}},
}
(ROOT/"scene.json").write_text(json.dumps(scene, ensure_ascii=False, indent=2), encoding="utf-8")

