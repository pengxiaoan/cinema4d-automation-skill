# 场景格式

使用 UTF-8 JSON。根对象含 `name` 和非空 `objects` 数组。可选 `unit`（mm、cm、m，默认 cm）、`materials`、`studio` 和供人阅读的 `notes`。每个几何体、组、布尔节点都要有 `type` 与 `name`。

## 位置与方向

Y 向上，X 向右，正视相机在 Z 负方向向正 Z 看。几何体中心、旋转和缩放均相对父组。`pos` 为 [x,y,z]，`rot` 为 C4D 的 [H,P,B] 角度，依次绕 Y、X、Z，单位为度。`scale` 为三个正数，默认 [1,1,1]。圆柱沿 Y 轴，转成面向前方的圆盘用 `rot: [0,90,0]`。各部分用同一单位。建模尺寸与给定实物一致时用 `check.json` 内的 dimensions 复核。

制作表针、扇叶等径向零件时要留意 C4D 的旋转正方向。对未旋转的父组，H = +90° 会把局部 +Z 转到 −X，P = +90° 把局部 +Z 转到 +Y，B = +90° 把局部 +X 转到 −Y。在水平面把指针中心放到 `[r*sin(a), y, r*cos(a)]` 时，沿局部 +Z 建造指针，H 取 `-a`（度），它才会指向外侧。

## 对象表

下表中括号标出可选字段。通用可选字段是 `pos`、`rot`、`scale`、`mat`。材料按名称引用，组可向下传递材质，子对象可单独指定。圆角半径不能超过最小厚度的一半。圆形细节适当调低 segments 以控制面数。

| type | 专属字段 | 约定 |
|---|---|---|
| group | children | 子节点数组，围绕本组原点放置 |
| box | size, (fillet) | [宽,高,深]，可圆角 |
| cylinder | radius, height, (fillet, segments) | 轴沿 Y |
| sphere | radius, (segments) | 配合 scale 做椭球 |
| cone | bottom, top, height, (segments) | 底半径和顶半径，允许其中一个为零 |
| tube | outer, inner, height, (fillet, segments) | 外、内半径，轴沿 Y |
| torus | radius, minor, (segments) | 中心线半径和截面半径，平放在 XZ 平面 |
| lathe | points, (smooth, closed, segments) | 剖面按 [半径,Y] 顺序绕 Y 旋转，闭口实体可从半径 0 走到外壁再回到轴，空心器皿在口沿后继续描述内壁 |
| extrude | points, depth, (smooth) | XY 平面上的 [x,y] 闭合外轮廓，沿 Z 居中挤压，不重复首点 |
| sweep | points, radius, (smooth, closed) | 3D 路径 [[x,y,z],…] 扫圆形截面，默认平滑。路径弯曲半径应大于截面半径 |
| mesh | points, faces, (smooth) | 顶点 [x,y,z]，面为从零开始的三角或四边顶点序号，统一绕序和法线，smooth 开启平滑着色 |
| boolean | operation, children | 两个有体积的子节点，操作 subtract、union 或 intersect。相减时第二个为切除物，让它超过待切壁厚，避免共面 |

样条的 smooth 采用 Akima 插值，lathe 和 extrude 默认为折线。用密集采样的线性剖面可以控制局部圆角。复杂曲面可用截面环采样和相邻环四边面构造 mesh，避免只堆积基本体。阵列请在项目生成器里循环产生具名对象，绝对角度只在计算三角函数时转为弧度。

## 材质和摄影棚

`materials` 是名称到色值或设置的字典。色值写 `"#RRGGBB"`，设置可写 `{"color":"#D3A052","finish":"metal","glow":0.05}`。finish 支持 matte、satin（默认）、gloss、metal 和 glass。glow 是标准材质自发光强度。材质为可编辑的 C4D Standard 近似效果。玻璃和金属需看预览核对，镜面、折射和有色透明会改变色值观感。

`studio` 自动根据模型几何体取景，包含以下可选设置。

- `size` 为 [宽像素,高像素]，默认 [1200,1000]。图像参考时先保持原图宽高比。
- `azimuth` 是水平视角，0 正面，正值看见右侧。默认 30 度。`elevation` 是俯视角，默认 24 度，90 为俯视。看图时可按水平圆面的短轴/长轴比估计俯视角的正弦值。
- `lens` 是焦距毫米数，默认 62。长焦减弱透视。正交风格可用 180 到 300。默认单边安全留白比例 `margin` 为 0.09，物体过小时调低。可用 `target` 指定三维取景中心，`distance` 设定相机到中心的距离后会取代自动适配。
- `background` 是背景与地面基色。默认 `floor` 为 true，地面贴合模型最低点，可用 `ground_y` 指定高度。悬空、仰视或单色背景可设 `floor` 为 false。`brightness` 是灯光亮度倍率。阴影 `shadow` 选 area、hard 或 off。
- 对照参考照片的投影时，可用 `key_light` 调主光。例如 `{"offset":[-1.2,1.1,0.8],"size":0.35,"brightness":1.0}`。主光位置等于模型中心加上世界坐标方向的 offset 乘模型包围盒对角线，size 是光源宽度与该对角线的比值，brightness 是主光强度。降低光源高度通常会拉长地面投影，增大光源会柔化面积阴影边缘。省略整个字段可使用默认三点灯光。

## 可直接运行的例子

下列场景是一个带弯柄的陶杯，单位毫米。输出场景只有原生几何体、样条和材质，不依赖本技能来打开。

```json
{
  "name": "釉陶杯",
  "unit": "mm",
  "materials": {
    "釉面": {"color": "#348B86", "finish": "gloss"}
  },
  "objects": [
    {"type": "lathe", "name": "杯身及内壁", "mat": "釉面",
     "points": [[0,0],[31,0],[34,1],[36,4],[40,86],[39.6,87.5],[38,88],[36.5,87],[36,86],[32,8],[30,6],[0,6]]},
    {"type": "sweep", "name": "杯柄", "mat": "釉面", "radius": 5,
     "points": [[37,70,0],[55,70,0],[65,58,0],[61,40,0],[49,26,0],[36,23,0]]}
  ],
  "studio": {"azimuth": 24, "elevation": 26, "size": [900,800], "background": "#DFE3E6"}
}
```

照片重建时可在 notes 中保存关键比例和尺寸假设。输出目录中的 `scene.json` 就是本次构建输入，重跑时以它为源，换一个空目录或沿用自动版本号。
