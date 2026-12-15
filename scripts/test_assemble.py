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


if __name__ == "__main__":
    unittest.main()
