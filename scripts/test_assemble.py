import unittest

from assemble import lint_body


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
        import subprocess
        import sys
        from pathlib import Path
        from tempfile import TemporaryDirectory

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


if __name__ == "__main__":
    unittest.main()
