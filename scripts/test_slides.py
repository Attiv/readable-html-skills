"""Run with: uv run --with python-pptx==1.0.2 python -B scripts/test_slides.py"""
import base64
import json
import re
import subprocess
import sys
import unittest
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory

from pptx import Presentation

import slides

HERE = Path(__file__).resolve().parent
GUIDE = (HERE.parent / "references" / "slides.md").read_text(encoding="utf-8")
EXAMPLE = re.search(r"```json\n(.*?)```", GUIDE, re.S)[1]
PNG = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAIAAAABCAIAAAB7QOjdAAAADElEQVR4nGP4z8AAAAMBAQDJ/pLvAAAAAElFTkSuQmCC")


class Deck(unittest.TestCase):
    def assemble(self, root, deck):
        (root / "deck.json").write_text(deck, encoding="utf-8")
        return subprocess.run(
            [sys.executable, "-B", str(HERE / "assemble.py"), "--title", "示例 & 方案", "--body", "-",
             "--slides", str(root / "deck.json"), "--out", str(root / "demo.html")],
            input='<section class="section"><h2 id="a">正文</h2></section>', text=True, capture_output=True)

    def test_guide_example_in_both_outputs(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            done = self.assemble(root, EXAMPLE)
            self.assertEqual(done.returncode, 0, done.stderr)
            page = (root / "demo.html").read_text(encoding="utf-8")
            files = dict(re.findall(r'data-look="(\w+)" download="demo\.pptx" href="data:[^,]+,([^"]+)"', page))
            self.assertEqual(list(files), list(slides.LOOKS))
            self.assertFalse((root / "demo.pptx").exists())
            source = json.loads(EXAMPLE)
            for look, embedded in files.items():
                deck = Presentation(BytesIO(base64.b64decode(embedded)))
                self.assertEqual([s.shapes.title.text for s in deck.slides], [s["title"] for s in source])
                self.assertEqual(str(deck.slides[0].background.fill.fore_color.rgb), slides.LOOKS[look]["bg"][1:].upper())
            self.assertEqual(page.count('<section class="slide"'), len(source) * len(files))
            self.assertEqual(deck.slides[0].notes_slide.notes_text_frame.text, source[0]["speaker"])
            grid = next(s.table for s in deck.slides[5].shapes if s.has_table)
            self.assertEqual([c.text for c in grid.rows[1].cells], source[5]["rows"][0])
            self.assertEqual({s["layout"] for s in source} | {"image", "handoff"}, set(slides.LAYOUTS))

    def test_every_look_says_the_same(self):
        def words(look):
            slides.use(look)
            pages = slides.build(json.loads(EXAMPLE), Path("."))
            return [[p[0] for e in page["elements"] if e["kind"] == "text" and not e.get("quiet") for p in e["paras"]] for page in pages]
        self.addCleanup(slides.use, "terminal")
        for look in slides.LOOKS:
            self.assertEqual(words(look), words("terminal"), look)

    def test_document_without_slides_has_no_presenter(self):
        with TemporaryDirectory() as tmp:
            out = Path(tmp) / "plain.html"
            subprocess.run([sys.executable, "-B", str(HERE / "assemble.py"), "--title", "示例", "--body", "-", "--out", str(out)],
                           input="", text=True, check=True)
            self.assertNotIn('id="deck"', out.read_text(encoding="utf-8"))

    def test_image_slide(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "a.png").write_bytes(PNG)
            deck = [{"layout": "image", "title": "图", "image": "a.png", "alt": "红点"},
                    {"layout": "points", "title": "图文", "items": ["一"], "image": "a.png", "alt": "红点"}]
            pages = slides.build(deck, root)
            slides.to_pptx(pages, "图", root / "a.pptx")
            shape = next(s for s in Presentation(root / "a.pptx").slides[0].shapes if s.shape_type == 13)
            self.assertAlmostEqual(shape.width / shape.height, 2, places=2)
            self.assertIn('alt="红点"', slides.to_html(pages, lambda p: "data:image/png;base64,"))

    def test_handoff_uses_the_picture_of_each_look(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            for look in slides.LOOKS:
                (root / f"a-{look}.png").write_bytes(PNG)
            role = {"title": "社媒", "text": "发布视频", "by": "定上限", "image": "a-{look}.png", "alt": "视频"}
            deck = [{"layout": "handoff", "title": "接力", "items": [{**role, "then": "视频"}, {**role, "wide": True, "duty": "带来线索"}],
                     "loop": {"from": "客户", "text": "提问变成话题", "to": "资料库"}}]
            self.addCleanup(slides.use, "terminal")
            for look in slides.LOOKS:
                slides.use(look)
                pages = slides.build(deck, root)
                self.assertEqual({e["path"].name for e in pages[0]["elements"] if e["kind"] == "image"}, {f"a-{look}.png"})
                slides.to_pptx(pages, "接力", root / "a.pptx")
                words = " ".join(s.text_frame.text for s in Presentation(root / "a.pptx").slides[0].shapes if s.has_text_frame)
                for word in ("社媒", "发布视频", "定上限", "带来线索", "提问变成话题", "资料库", "客户"):
                    self.assertIn(word, words)
            (root / "a-menu.png").unlink()
            slides.use("menu")
            with self.assertRaises(slides.DeckError):
                slides.build(deck, root)

    def test_mistakes_name_the_page_and_write_nothing(self):
        long = "这段文字太长了" * 60
        cases = {
            "文字太多": {"layout": "points", "title": "标题", "items": [long]},
            "放不下": {"layout": "table", "title": "标题", "columns": ["a", "b"], "rows": [["x", long]] * 7},
            "大于等于 0": {"layout": "bars", "title": "标题", "items": [{"label": "a", "value": -1}, {"label": "b", "value": 1}]},
            "阶段序号": {"layout": "timeline", "title": "标题", "columns": ["a", "b"], "items": [{"title": "x", "text": "y", "from": 1, "to": 3}] * 2},
            "缺少文字 duty": {"layout": "team", "title": "标题", "top": {"title": "x", "text": ["y"]}, "bottom": [{"title": "x", "text": ["y"]}],
                          "items": [{"title": "x", "text": "y"}] * 2},
            "每层最多": {"layout": "layers", "title": "标题", "items": [{"title": "x", "text": list("abcdef")}] * 2},
            "layout 可选": {"layout": "chart", "title": "标题"},
            "不支持 text": {"layout": "cover", "title": "标题", "text": "丢失的内容"},
            "图片要放在": {"layout": "image", "title": "标题", "image": "../x.png", "alt": "x"},
        }
        good = {"layout": "cover", "title": "封面"}
        with TemporaryDirectory() as tmp:
            for message, bad in cases.items():
                with self.subTest(message), self.assertRaisesRegex(slides.DeckError, f"第 2 页.*{message}"):
                    slides.build([good, bad], Path(tmp))
            done = self.assemble(Path(tmp), json.dumps([good, cases["文字太多"]]))
            self.assertNotEqual(done.returncode, 0)
            self.assertIn("第 2 页", done.stderr)
            self.assertFalse((Path(tmp) / "demo.html").exists())

    def test_crowded_page_is_reported(self):
        item = "这一条写得像文档里的段落，听众要停下来读完才能继续听讲"
        pages = slides.build([{"layout": "points", "title": "标题", "items": ["短"]},
                              {"layout": "points", "title": "标题", "items": [item] * 6}], Path("."))
        self.assertEqual(len(slides.crowded(pages)), 1)
        self.assertIn("第 2 页", slides.crowded(pages)[0])

    def test_text_is_escaped(self):
        pages = slides.build([{"layout": "cover", "title": "<b>A & B</b>"}], Path("."))
        self.assertIn("&lt;b&gt;A &amp; B&lt;/b&gt;", slides.to_html(pages, None))


if __name__ == "__main__":
    unittest.main()
