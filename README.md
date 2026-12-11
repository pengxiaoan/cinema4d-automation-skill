# C4D 看图与文字建模

给 Codex 一张参考图、一张草图或一句描述，让本机 Cinema 4D 生成可编辑的三维工程和 PNG 预览。旋钮、杯柄、外壳和刻度等部件可以在 C4D 对象管理器中继续调整。

## 安装

本项目已在 Windows 和 Cinema 4D 2025.0.0 桌面版上验证。运行环境需要 Codex、Python 3.11 或更高版本，以及能正常启动的 Cinema 4D。

下载 [Skill 安装包](dist/cinema4d-automation.zip)，解压到 `%USERPROFILE%\.codex\skills\`。若自定义了 `CODEX_HOME`，请解压到该目录的 `skills\` 下。解压后的入口是 `skills\cinema4d-automation\SKILL.md`。

也可以让 Codex 从 [技能目录](cinema4d-automation/SKILL.md) 安装。把下面这句话发给 Codex 即可。

```text
请安装 https://github.com/pengxiaoan/cinema4d-automation-skill/tree/main/cinema4d-automation 里的 Skill。
```

## 使用

在 Codex 聊天中选择 `$cinema4d-automation` 并附上图片，或直接描述想要的模型。

```text
用 $cinema4d-automation 照这张图做一个桌面旋钮，保留红色指针和侧面的防滑纹。
```

```text
用 $cinema4d-automation 做一台复古旁轴相机。机身奶油白拼深蓝色，镜头带黄铜圈，快门按钮用橙红色。
```

Skill 会构建场景，保存 `model.c4d`，重新打开工程检查几何、层级和单位，再渲染 `preview.png`。单张图片没有比例尺时，模型按可见比例制作，交付时会说明尺寸和遮挡部分采用的假设。

## 示例

| 图片输入 · 桌面旋钮 | 文字输入 · 复古相机 |
| --- | --- |
| ![按参考图制作的桌面旋钮](examples/image-dial/preview.png) | ![从文字描述生成的复古相机](examples/text-camera/preview.png) |
| [输入参考图](examples/image-dial/reference.png) · [C4D 工程](examples/image-dial/model.c4d) · [场景参数](examples/image-dial/scene.json) | [C4D 工程](examples/text-camera/model.c4d) · [场景参数](examples/text-camera/scene.json) · [生成脚本](examples/text-camera/camera.py) |

旋钮示例按主刻度半径 40 mm 推估尺寸。两个示例都附有建模脚本，适合调整零件数量、位置和材质。有关坐标系、造型参数与灯光设置，见[场景格式](cinema4d-automation/references/scene.md)。
