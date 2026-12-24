"""Export a model_overview.cjs Scene as a single, editable PowerPoint slide."""
import argparse
import json
import math
from pathlib import Path
import re


def _positive(value):
    return type(value) in (int, float) and math.isfinite(value) and value > 0


def _validate(scene):
    if not isinstance(scene, dict) or scene.get("profile") != "model-insight":
        raise ValueError("需要 model_overview.cjs 生成的 model-insight Scene")
    if not all(_positive(scene.get(k)) for k in ("width", "height")):
        raise ValueError("Scene 画布尺寸无效")
    if scene.get("frames"):
        raise ValueError("不支持 frames，请使用模型总览 Scene")
    for key in ("nodes", "labels", "edges"):
        if not isinstance(scene.get(key), list) or not all(isinstance(v, dict) for v in scene[key]):
            raise ValueError(f"Scene.{key} 必须是对象数组")

    def inside(x, y):
        return (type(x) in (int, float) and type(y) in (int, float)
                and 0 <= x <= scene["width"] and 0 <= y <= scene["height"])

    nodes = set()
    for n in scene["nodes"]:
        key = n.get("id")
        if not isinstance(key, str) or not key or key in nodes:
            raise ValueError(f"节点 ID 缺失或重复 {key}")
        nodes.add(key)
        if n.get("shape") not in ("box", "operator", "label") or n.get("sub"):
            raise ValueError(f"不支持的节点 {key}，shape={n.get('shape')}，不支持 sub")
        if (not inside(n.get("x"), n.get("y")) or not all(_positive(n.get(k)) for k in ("w", "h"))
                or not inside(n["x"] + n["w"], n["y"] + n["h"])):
            raise ValueError(f"节点尺寸无效或越界 {key}")
    if not nodes:
        raise ValueError("缺少模型节点")
    for label in scene["labels"]:
        if (not inside(label.get("x"), label.get("y")) or not _positive(label.get("width"))
                or not _positive(label.get("fs")) or not isinstance(label.get("text"), str)
                or label.get("anchor") not in ("start", "middle", "end")):
            raise ValueError(f"无效的标注位置、宽度或锚点 {label.get('text')}")
    for edge in scene["edges"]:
        points = edge.get("points")
        if edge.get("source") not in nodes or edge.get("target") not in nodes:
            raise ValueError(f"连线缺少对应节点 {edge.get('id')}")
        if (not isinstance(points, list) or len(points) < 2 or
                not all(isinstance(p, list) and len(p) == 2 and inside(*p) for p in points)):
            raise ValueError(f"连线 {edge.get('id')} 缺少有效 points，请重新导出 Scene")
        for (x, y), (u, v) in zip(points, points[1:]):
            if (x == u) == (y == v):
                raise ValueError(f"连线包含斜线或零长度段 {edge.get('id')}")


def export_scene(scene, output):
    """Render already routed edges. Never recompute the JS layout in Python."""
    _validate(scene)
    try:
        from pptx import Presentation
        from pptx.dml.color import RGBColor
        from pptx.enum.dml import MSO_LINE_DASH_STYLE
        from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
        from pptx.enum.text import MSO_ANCHOR, MSO_AUTO_SIZE, PP_ALIGN
        from pptx.oxml.xmlchemy import OxmlElement
    except ImportError as error:
        raise RuntimeError("导出原生 PPTX 需要可选依赖 python-pptx") from error

    deck = Presentation()
    deck.slide_width = 12192000  # 13 1/3 inches in EMU, 16:9 for the standard overview

    def emu(value):
        return round(value * deck.slide_width / scene["width"])

    def rgb(value):
        if not isinstance(value, str) or not re.fullmatch(r"#(?:[A-Fa-f0-9]{3}){1,2}", value):
            raise ValueError(f"无效颜色 {value}")
        code = value[1:]
        return RGBColor.from_string(code if len(code) == 6 else "".join(c * 2 for c in code))

    deck.slide_height = emu(scene["height"])
    deck.core_properties.title = scene.get("title", "")
    shapes = deck.slides.add_slide(deck.slide_layouts[6]).shapes
    align = {"start": PP_ALIGN.LEFT, "middle": PP_ALIGN.CENTER, "end": PP_ALIGN.RIGHT}

    def write(shape, item, value, anchor="middle"):
        if not isinstance(value, str) or "\n" in value or "\r" in value or not _positive(item.get("fs")):
            raise ValueError(f"模型总览需要单行文本和有效字号 {value}")
        frame = shape.text_frame
        frame.auto_size, frame.word_wrap = MSO_AUTO_SIZE.NONE, False
        frame.margin_left = frame.margin_right = frame.margin_top = frame.margin_bottom = 0
        frame.vertical_anchor = MSO_ANCHOR.MIDDLE
        p = frame.paragraphs[0]
        p.alignment = align[anchor]
        run = p.add_run()
        run.text = value
        font = run.font
        font.name, font.size, font.bold = "Arial", emu(item["fs"]), bool(item.get("bold"))
        font.color.rgb = rgb(item.get("color", "#20252B"))
        # python-pptx only exposes the Latin font and has no line-arrow API.
        ea = OxmlElement("a:ea")
        ea.set("typeface", "Microsoft YaHei")
        run._r.get_or_add_rPr().append(ea)

    connections = []
    for i, edge in enumerate(scene["edges"]):
        points = [(emu(x), emu(y)) for x, y in edge["points"]]
        start, end = points[0], points[-1]
        horizontal = points[1][1] == start[1]
        centered = abs(2 * points[1][0] - start[0] - end[0]) <= 1
        if len(points) == 2:
            shape = shapes.add_connector(MSO_CONNECTOR.STRAIGHT, *start, *end)
        elif horizontal and (len(points) == 3 or (len(points) == 4 and centered)):
            # Native horizontal-first elbow presets cover the overview's standard paths.
            shape = shapes.add_connector(MSO_CONNECTOR.ELBOW, *start, *end)
            shape._element.spPr.prstGeom.set("prst", f"bentConnector{len(points) - 1}")
        else:
            path = shapes.build_freeform(*start)
            path.add_line_segments(points[1:], close=False)
            shape = path.convert_to_shape()
            shape.fill.background()
        if hasattr(shape, "begin_connect"):
            connections.append((edge["source"], start, shape.begin_connect))
            connections.append((edge["target"], end, shape.end_connect))
        shape.name = edge.get("id", f"edge-{i}")
        shape.shadow.inherit = False
        shape.line.width = emu(1.9 if edge.get("role") == "focus" else 1.35)
        shape.line.color.rgb = rgb(edge.get("color", "#C00000" if edge.get("red") else "#64717D"))
        if edge.get("role") in ("control", "zoom"):
            shape.line.dash_style = MSO_LINE_DASH_STYLE.DASH
        arrow = OxmlElement("a:tailEnd")
        arrow.attrib.update({"type": "triangle", "w": "lg", "len": "lg"})
        shape.line._get_or_add_ln().append(arrow)

    boxes = {}
    for n in scene["nodes"]:
        box = [emu(n[k]) for k in ("x", "y", "w", "h")]
        if n["shape"] == "label":
            shape = shapes.add_textbox(*box)
        else:
            radius = n.get("radius", 5)
            if radius != 0 and not _positive(radius):
                raise ValueError(f"无效圆角 {n['id']}")
            kind = MSO_SHAPE.ROUNDED_RECTANGLE if radius else MSO_SHAPE.RECTANGLE
            shape = shapes.add_shape(MSO_SHAPE.OVAL if n["shape"] == "operator" else kind, *box)
            if n["shape"] == "box":
                boxes[n["id"]] = shape
                if radius:
                    shape.adjustments[0] = min(.5, radius / min(n["w"], n["h"]))
            shape.fill.solid()
            shape.fill.fore_color.rgb = rgb(n.get("fill", "#FFFFFF"))
            shape.line.color.rgb = rgb(n.get("stroke", "#C00000" if n.get("selected") else "#99A5B1"))
            shape.line.width = emu(1.8 if n.get("selected") else 1)
            shape.shadow.inherit = False
        shape.name = n["id"]
        if n.get("label"):
            write(shape, n, n["label"])

    # Attach only matching rectangle ports. Other endpoints retain exact JS coordinates.
    for key, point, attach in connections:
        if key not in boxes:
            continue
        box = boxes[key]
        cx, cy = box.left + box.width / 2, box.top + box.height / 2
        ports = [(cx, box.top), (box.left, cy), (cx, box.top + box.height), (box.left + box.width, cy)]
        for idx, port in enumerate(ports):
            if math.dist(port, point) <= emu(.001) + 1:
                attach(box, idx)
                break

    for i, label in enumerate(scene["labels"]):
        anchor, w, fs = label["anchor"], label["width"], label["fs"]
        x = label["x"] - w * {"start": 0, "middle": .5, "end": 1}[anchor]
        h = fs * 1.35
        # words() in model_overview.cjs exports the SVG baseline, not the top.
        y = label["y"] - .34 * fs - h / 2
        shape = shapes.add_textbox(emu(x), emu(y), emu(w), emu(h))
        shape.name = f"label-{i}"
        write(shape, label, label["text"], anchor)

    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    deck.save(str(output))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scene", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    try:
        if args.output.suffix.lower() != ".pptx":
            raise ValueError("输出文件需使用 .pptx 后缀")
        export_scene(json.loads(args.scene.read_text(encoding="utf-8-sig")), args.output)
    except (ValueError, RuntimeError, OSError) as exc:
        parser.error(str(exc))
