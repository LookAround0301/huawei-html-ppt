"""Synthetic Scene fixtures, no Office installation or network required."""
from importlib.util import find_spec
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

SCRIPTS = Path(__file__).resolve().parents[1] / "skills/huawei-html-ppt/scripts"
sys.path.insert(0, str(SCRIPTS))
from scene_to_pptx import export_scene  # noqa: E402


def sample():
    return {
        "profile": "model-insight", "title": "示例", "width": 1920, "height": 1080,
        "nodes": [
            dict(id="a", shape="box", x=100, y=200, w=160, h=80, radius=4, fs=24,
                 label="输入 Q", color="#123", fill="#EEEEFF", stroke="#ABCDEF", bold=True),
            dict(id="b", shape="operator", x=400, y=360, w=80, h=80, fs=26, label="+"),
            dict(id="c", shape="label", x=400, y=200, w=160, h=80, fs=24, label="KV"),
        ],
        "edges": [
            dict(id="direct", source="a", target="c", points=[[260, 240], [460, 240]]),
            dict(id="turn", source="a", target="b", targetPort="n",
                 points=[[260, 240], [440, 240], [440, 360]]),
            dict(id="offset", source="a", target="b", targetPort=[0, .25], color="#225FA7",
                 role="control", points=[[260, 240], [330, 240], [330, 380], [400, 380]]),
            dict(id="custom", source="a", target="b", sourcePort="s",
                 points=[[180, 280], [180, 400], [400, 400]]),
        ],
        "labels": [dict(x=600, y=106.8, width=200, fs=20, anchor="end", text="标注 & KV")],
    }


class SceneValidationTests(unittest.TestCase):
    def test_invalid_scenes_do_not_overwrite_output(self):
        with TemporaryDirectory() as folder:
            target = Path(folder) / "existing.pptx"
            target.write_bytes(b"existing")
            for change in [
                lambda s: s.update(profile="technical-project"),
                lambda s: s.update(frames=[{"label": "not supported"}]),
                lambda s: s["nodes"][1].update(shape="experts"),
                lambda s: s["nodes"][0].update(id="b"),
                lambda s: s["nodes"][0].update(sub="second line"),
                lambda s: s["nodes"][0].update(x=-1),
                lambda s: s["edges"][0].pop("points"),
                lambda s: s["edges"][0].update(target="missing"),
                lambda s: s["edges"][0].update(points=[[0, 0], [10, 15]]),
                lambda s: s["labels"][0].update(anchor="unknown"),
            ]:
                s = sample()
                change(s)
                with self.assertRaises(ValueError):
                    export_scene(s, target)
                self.assertEqual(target.read_bytes(), b"existing")


@unittest.skipUnless(find_spec("pptx"), "optional python-pptx not installed")
class EditablePptxTests(unittest.TestCase):
    def test_cli_preserves_shapes_text_positions_and_routed_arrows(self):
        from pptx import Presentation
        from pptx.enum.shapes import MSO_SHAPE, MSO_SHAPE_TYPE
        from pptx.enum.text import PP_ALIGN

        with TemporaryDirectory() as folder:
            source, target = [Path(folder) / name for name in ("overview.scene.json", "overview.pptx")]
            source.write_text(json.dumps(sample(), ensure_ascii=False), encoding="utf-8-sig")
            subprocess.run([sys.executable, "-B", str(SCRIPTS / "scene_to_pptx.py"), str(source),
                            str(target)], check=True)
            deck = Presentation(target)
            with ZipFile(target) as package:
                self.assertFalse(any(p.startswith("ppt/media/") for p in package.namelist()))
        self.assertEqual(len(deck.slides), 1)
        self.assertEqual((deck.slide_width, deck.slide_height), (12192000, 6858000))
        shapes = {s.name: s for s in deck.slides[0].shapes}
        self.assertEqual(len(shapes), 8)
        box = shapes["a"]
        self.assertEqual(box.text, "输入 Q")
        self.assertAlmostEqual(box.adjustments[0], .05)
        self.assertEqual(str(box.line.color.rgb), "ABCDEF")
        self.assertEqual(str(box.fill.fore_color.rgb), "EEEEFF")
        font = box.text_frame.paragraphs[0].runs[0].font
        self.assertEqual((font.size.pt, font.bold, str(font.color.rgb)), (12, True, "112233"))
        self.assertIn('a:ea typeface="Microsoft YaHei"', box._element.xml)
        self.assertEqual(shapes["b"].auto_shape_type, MSO_SHAPE.OVAL)
        self.assertEqual(shapes["c"].shape_type, MSO_SHAPE_TYPE.TEXT_BOX)
        label = shapes["label-0"]
        self.assertEqual(label.text, "标注 & KV")
        self.assertEqual(label.text_frame.paragraphs[0].alignment, PP_ALIGN.RIGHT)
        self.assertEqual(label.left + label.width, 600 * 6350)
        self.assertEqual(label.top + label.height / 2, 100 * 6350)
        for name in ("direct", "turn", "offset", "custom"):
            self.assertIn('a:tailEnd type="triangle"', shapes[name]._element.xml)
        self.assertEqual(shapes["direct"].shape_type, MSO_SHAPE_TYPE.LINE)
        self.assertIn(f'<a:stCxn id="{box.shape_id}" idx="3"', shapes["direct"]._element.xml)
        self.assertNotIn("a:endCxn", shapes["offset"]._element.xml)
        self.assertIn('prst="bentConnector2"', shapes["turn"]._element.xml)
        self.assertIn('prst="bentConnector3"', shapes["offset"]._element.xml)
        self.assertEqual(shapes["offset"].end_y, 380 * 6350)
        self.assertEqual(str(shapes["offset"].line.color.rgb), "225FA7")
        custom = shapes["custom"]
        self.assertEqual(custom.shape_type, MSO_SHAPE_TYPE.FREEFORM)
        vertices = [(int(p.get("x")), int(p.get("y"))) for p in custom._element.xpath(".//a:pt")]
        self.assertEqual(vertices, [(0, 0), (0, 120 * 6350), (220 * 6350, 120 * 6350)])
        self.assertNotIn("a:close", custom._element.xml)


if __name__ == "__main__":
    unittest.main()
