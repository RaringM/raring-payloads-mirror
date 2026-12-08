import json
import os
from pathlib import Path
import tempfile
import unittest
from contextlib import redirect_stdout, redirect_stderr
from io import StringIO

import catalog
import remove_payload

README = """# PS5 Payloads Mirror

<!-- PAYLOADS_START -->
old table
<!-- PAYLOADS_END -->
"""


class RemovePayloadTests(unittest.TestCase):
    def setUp(self):
        self.previous = Path.cwd()
        self.temporary = tempfile.TemporaryDirectory()
        os.chdir(self.temporary.name)
        one = {'name': 'Keep', 'version': 'v1', 'filename': 'Keep_v1.elf'}
        two = {'name': 'Tracked', 'version': 'v2', 'filename': 'Tracked_v2.elf'}
        three = {'name': 'Static', 'version': 'v3', 'filename': 'Static_v3.elf', 'static': True}
        catalog.assign_icon(one, 'data:image/png;base64,a2VlcA==')
        catalog.assign_icon(two, 'data:image/png;base64,dHJhY2tlZA==')
        catalog.save_catalog([one, two, three])
        Path('static').mkdir()
        Path('static/Static_v3.elf').write_bytes(b'elf')
        Path('README.md').write_text(README)

    def tearDown(self):
        os.chdir(self.previous)
        self.temporary.cleanup()

    def run_main(self, *argv):
        out, err = StringIO(), StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = remove_payload.main(list(argv))
        return code, out.getvalue() + err.getvalue()

    def names(self, path='payloads.json'):
        data = json.loads(Path(path).read_text())
        return [p['name'] for p in (data['payloads'] if isinstance(data, dict) else data)]

    def test_removes_entries_icons_static_file_and_readme_rows(self):
        code, _ = self.run_main('tracked', 'STATIC')
        self.assertEqual(code, 0)
        self.assertEqual(self.names(), ['Keep'])
        self.assertEqual(self.names('payloads_v2.json'), ['Keep'])
        self.assertEqual(len(catalog.load_icons()), 1)
        self.assertFalse(Path('static/Static_v3.elf').exists())
        readme = Path('README.md').read_text()
        self.assertIn('**Keep**', readme)
        self.assertNotIn('Tracked', readme)
        self.assertNotIn('old table', readme)

    def test_unknown_name_changes_nothing(self):
        before = Path('payloads.json').read_text()
        code, output = self.run_main('Tracked', 'nope')
        self.assertEqual(code, 1)
        self.assertIn('nope', output)
        self.assertEqual(Path('payloads.json').read_text(), before)
        self.assertTrue(Path('static/Static_v3.elf').exists())

    def test_dry_run_changes_nothing(self):
        before = Path('payloads.json').read_text()
        code, output = self.run_main('Static', '--dry-run')
        self.assertEqual(code, 0)
        self.assertIn('static/Static_v3.elf', output)
        self.assertEqual(Path('payloads.json').read_text(), before)
        self.assertTrue(Path('static/Static_v3.elf').exists())

    def test_no_names_lists_payloads(self):
        code, output = self.run_main()
        self.assertEqual(code, 0)
        for name in ('Keep', 'Tracked', 'Static'):
            self.assertIn(name, output)


if __name__ == '__main__':
    unittest.main()
