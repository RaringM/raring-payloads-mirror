from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import update_payloads as mirror


class ReleaseHosts(unittest.TestCase):
    def test_uploads_and_deletes_use_host_protocol(self):
        for github in (True, False):
            with self.subTest(github=github), tempfile.TemporaryDirectory() as tmp, \
                    patch.object(mirror, 'IS_GITHUB', github), \
                    patch.object(mirror, '_release_send') as send:
                file = Path(tmp, 'test.elf')
                file.write_bytes(b'example')
                send.return_value = (201, b'{}')
                mirror.upload_asset(12, file)
                args, kwargs = send.call_args
                self.assertEqual(args[0], 'POST')
                self.assertTrue(args[1].endswith('/releases/12/assets?name=test.elf'))
                if github:
                    self.assertTrue(args[1].startswith('https://uploads.github.com/'))
                    self.assertEqual(kwargs['data'], b'example')
                else:
                    self.assertIn(b'name="attachment"', kwargs['data'])
                send.return_value = (204, b'')
                mirror.delete_asset(12, 34)
                suffix = '/releases/assets/34' if github else '/releases/12/assets/34'
                self.assertTrue(send.call_args.args[1].endswith(suffix))
