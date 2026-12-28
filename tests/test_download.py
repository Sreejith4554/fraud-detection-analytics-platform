"""Offline regression tests for exact publisher and checksum acceptance."""
import hashlib
import io
import json
import os
import tempfile
import unittest
import urllib.parse
import zipfile
from pathlib import Path
from unittest.mock import patch

from model import download

SOURCE = {
    'ref': download.DATASET_REF,
    'licenseName': download.EXPECTED_LICENSE,
    'url': 'https://www.kaggle.com/datasets/mlg-ulb/creditcardfraud',
    'ownerName': 'Machine Learning Group - ULB',
}


def response(value):
    return io.BytesIO(json.dumps(value).encode())


class MetadataTests(unittest.TestCase):
    def test_exact_publisher_match_and_narrowed_query(self):
        with patch.object(download.urllib.request, 'urlopen', return_value=response([SOURCE])) as request:
            self.assertEqual(download.find_source(), SOURCE)
        params = urllib.parse.parse_qs(urllib.parse.urlparse(request.call_args.args[0]).query)
        self.assertEqual(params, {'user': ['mlg-ulb'], 'search': ['creditcardfraud'], 'page': ['1']})

    def test_pages_without_accepting_lookalike(self):
        other = dict(SOURCE, ref='another-user/creditcardfraud')
        with patch.object(download.urllib.request, 'urlopen',
                          side_effect=[response([other]), response([SOURCE])]) as request:
            self.assertEqual(download.find_source(), SOURCE)
            self.assertEqual(request.call_count, 2)

    def test_empty_page_fails_closed(self):
        with patch.object(download.urllib.request, 'urlopen', return_value=response([])):
            with self.assertRaisesRegex(SystemExit, 'not found'):
                download.find_source()

    def test_bounded_pages_fail_closed(self):
        other = dict(SOURCE, ref='another-user/creditcardfraud')
        with patch.object(download.urllib.request, 'urlopen',
                          side_effect=lambda *a, **k: response([other])) as request:
            with self.assertRaisesRegex(SystemExit, 'not found'):
                download.find_source()
            self.assertEqual(request.call_count, download.METADATA_PAGE_LIMIT)

    def test_changed_licence_fails(self):
        with patch.object(download.urllib.request, 'urlopen',
                          return_value=response([dict(SOURCE, licenseName='Other')])):
            with self.assertRaisesRegex(SystemExit, 'licence changed'):
                download.find_source()

    def test_malformed_metadata_fails(self):
        with patch.object(download.urllib.request, 'urlopen', return_value=response({'error': 'bad'})):
            with self.assertRaisesRegex(SystemExit, 'format'):
                download.find_source()

    def test_missing_provenance_fails(self):
        with patch.object(download.urllib.request, 'urlopen',
                          return_value=response([dict(SOURCE, ownerName='')])):
            with self.assertRaisesRegex(SystemExit, 'incomplete'):
                download.find_source()

    def test_network_failure_is_explicit(self):
        with patch.object(download.urllib.request, 'urlopen', side_effect=OSError('offline')):
            with self.assertRaisesRegex(SystemExit, 'unavailable'):
                download.find_source()


class ChecksumTests(unittest.TestCase):
    def exercise(self, accepted):
        raw = b'Time,Class\n0,0\n'
        archive = io.BytesIO()
        with zipfile.ZipFile(archive, 'w') as bundle:
            bundle.writestr('creditcard.csv', raw)
        archive.seek(0)
        checksum = hashlib.sha256(raw).hexdigest() if accepted else '0' * 64
        old = Path.cwd()
        with tempfile.TemporaryDirectory() as tmp:
            try:
                os.chdir(tmp)
                with patch.object(download, 'find_source', return_value=SOURCE), \
                     patch.object(download, 'EXPECTED_SHA256', checksum), \
                     patch.object(download.urllib.request, 'urlopen', return_value=archive):
                    if accepted:
                        download.main()
                        self.assertEqual(Path('data/raw/creditcard.csv').read_bytes(), raw)
                        self.assertEqual(json.loads(Path('data/provenance/source.json').read_text())['sha256'], checksum)
                    else:
                        with self.assertRaisesRegex(ValueError, 'differ from accepted dataset'):
                            download.main()
                        self.assertFalse(Path('data/raw/creditcard.csv').exists())
                    self.assertFalse(Path('data/raw/download.zip.part').exists())
                    self.assertFalse(Path('data/raw/creditcard.part').exists())
            finally:
                os.chdir(old)

    def test_pinned_bytes_accepted(self):
        self.exercise(True)

    def test_unexpected_bytes_rejected_and_cleaned(self):
        self.exercise(False)


if __name__ == '__main__':
    unittest.main()
