import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from assemble import InlineImages, lint_body


class DocumentChecks(unittest.TestCase):
    def test_navigation_and_mobile_table(self):
        body = """<h2 id="客户">线索</h2><a href="#%E5%AE%A2%E6%88%B7">回看</a>
        <div class="table-wrap responsive-cards"><table><tr>
        <td class="col-key">A</td><td data-label="数量">2</td></tr></table></div>"""
        self.assertEqual(lint_body(body), [])
        invalid = body.replace('data-label="数量"', '') + '<h3 id="客户">重复</h3><a href="#none">空</a>'
        messages = ' '.join(lint_body(invalid))
        for word in ('重复 id', 'data-label', '#none'):
            self.assertIn(word, messages)

    def test_embedded_cover_and_default_style(self):
        with TemporaryDirectory() as tmp:
            out = Path(tmp) / "demo.html"
            cover = Path(tmp) / "demo.png"
            cover.write_bytes(b"\x89PNG\r\n\x1a\n")
            subprocess.run([
                sys.executable, str(Path(__file__).with_name("assemble.py")),
                "--title", "示例", "--body", "-", "--out", str(out),
                "--cover", str(cover), "--cover-alt", '人物 "A"',
            ], input="", text=True, check=True)
            page = out.read_text(encoding="utf-8")
            self.assertIn('data-style="clear"', page)
            self.assertIn('alt="人物 &quot;A&quot;"', page)
            self.assertIn('src="data:image/png;base64,iVBORw0KGgo="', page)

    def test_body_images_and_preserved_examples(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / '图 A&B.png').write_bytes(b'123')
            fragment = root / 'body.html'
            fragment.write_text("""<p>代码 {{FOOTER_HTML}}</p>
<!-- <img src="skip.png"> --><IMG alt="src='skip.png'"
  SRC='图%20A&amp;B.png'>
<svg viewBox="0 0 10 10"><image href="图%20A&amp;B.png"/></svg>
<a href="https://example.org/">来源</a>""", encoding="utf-8")
            out = root / 'report.html'
            cmd = [sys.executable, str(Path(__file__).with_name('assemble.py')),
                   '--title', '示例', '--body', str(fragment), '--out', str(out)]
            subprocess.run(cmd, check=True)
            text = out.read_text(encoding='utf-8')
            self.assertEqual(text.count('data:image/png;base64,MTIz'), 2)
            self.assertIn('代码 {{FOOTER_HTML}}', text)
            self.assertIn('alt="src=\'skip.png\'"', text)
            self.assertIn('<a href="https://example.org/">', text)
            fragment.write_text('<img src="missing.png">', encoding='utf-8')
            self.assertNotEqual(subprocess.run(cmd, capture_output=True).returncode, 0)
            self.assertEqual(out.read_text(encoding='utf-8'), text)

    def test_translation(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            spec = '{"lang": "%s", "label": "EN", "title": "Plan & scope", "lead": "Short", "body": "en.html"}'
            (root / "en.json").write_text(spec % "en", encoding="utf-8")
            (root / "en.html").write_text('<section class="section"><h2 id="other">Start</h2></section>', encoding="utf-8")
            cmd = [sys.executable, "-B", str(Path(__file__).with_name("assemble.py")), "--title", "方案", "--body", "-",
                   "--translation", str(root / "en.json"), "--out", str(root / "a.html")]
            body = '<section class="section"><h2 id="start">开始</h2></section>'
            done = subprocess.run(cmd, input=body, text=True, capture_output=True, check=True)
            self.assertIn("标题 id 不一致", done.stderr)
            page = (root / "a.html").read_text(encoding="utf-8")
            self.assertIn('data-title="Plan &amp; scope"', page)
            self.assertEqual(page.count('<main id="main"'), 2)
            (root / "en.json").write_text(spec % "xx", encoding="utf-8")
            done = subprocess.run(cmd, input=body, text=True, capture_output=True)
            self.assertNotEqual(done.returncode, 0)
            self.assertIn("ui.xx.json", done.stderr)

    def test_long_text_needs_a_picture_first(self):
        section = '<section class="section"><h2 id="a{}">标题</h2>{}</section>'
        prose, table = "<p>" + "字" * 1500 + "</p>", "<table><tr><td>结论</td></tr></table>"
        lint = lambda *parts: " ".join(lint_body("".join(section.format(i, p) for i, p in enumerate(parts))))
        self.assertIn("第一节没有图", lint(prose, prose))
        self.assertIn("超过 200 字", lint(table + prose, prose))
        self.assertNotIn("第一节", lint(table, prose, prose))
        self.assertNotIn("第一节", lint("<p>短文</p>"))

    def test_image_boundaries(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            folder = root / 'images'
            folder.mkdir()
            (root / 'outside.png').write_bytes(b'123')
            (folder / 'link.png').symlink_to(root / 'outside.png')
            for src in ['https://example.org/a.png', '//example.org/a.png',
                        'missing.png', '../outside.png', 'link.png', 'file:///icon.png']:
                with self.subTest(src=src), self.assertRaises(ValueError):
                    InlineImages(folder, folder).embed(f'<img src="{src}">')
            with self.assertRaises(ValueError):
                InlineImages(folder, folder).embed('<source srcset="a.png 2x">')
            markup = '<img src="data:image/png;base64,MTIz">'
            self.assertEqual(InlineImages(folder, folder).embed(markup), markup)
            self.assertEqual(InlineImages(folder, root).embed('<img src=../outside.png>'), markup)


if __name__ == "__main__":
    unittest.main()
