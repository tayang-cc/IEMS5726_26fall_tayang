"""Download integrity regression tests using synthetic byte streams, no network."""
from concurrent.futures import ThreadPoolExecutor
import hashlib
import io
from pathlib import Path
import re
import tempfile
import time
import unittest
from unittest.mock import patch

from source_code.scripts.prepare_dependency_upload import fetch_part


class ByteResponse:
    def __init__(self, payload, start, end, whole=False):
        self.status = 200 if whole else 206
        self.headers = {} if whole else {"Content-Range": f"bytes {start}-{end}/{len(payload)}"}
        self.stream = io.BytesIO(payload[start:end + 1])

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.stream.close()

    def read(self, length):
        # Force writers for different offsets to overlap in time.
        time.sleep(0.001)
        return self.stream.read(min(length, 4096))


class DownloadIntegrityTests(unittest.TestCase):
    def test_concurrent_ranges_reassemble_identical_bytes(self):
        payload = bytes(range(256)) * 2048
        spec = {"name": "synthetic-byte-fixture", "url": "https://example.invalid/fixture", "bytes": len(payload)}
        def open_range(request, timeout):
            start, end = map(int, re.fullmatch(r"bytes=(\d+)-(\d+)", request.get_header("Range")).groups())
            return ByteResponse(payload, start, end)
        with tempfile.TemporaryDirectory() as temp, patch("source_code.scripts.prepare_dependency_upload.urlopen", side_effect=open_range):
            paths, futures = [], []
            with ThreadPoolExecutor(max_workers=8) as pool:
                for start in range(0, len(payload), 65536):
                    target = Path(temp) / f"synthetic.whl.{start:012d}"
                    paths.append(target)
                    futures.append(pool.submit(fetch_part, spec, start, start + 65535, target))
                self.assertEqual(sum(f.result() for f in futures), len(payload))
            joined = b"".join(p.read_bytes() for p in paths)
            self.assertEqual(hashlib.sha256(joined).hexdigest(), hashlib.sha256(payload).hexdigest())
            self.assertFalse(list(Path(temp).glob("*.partial")))

    def test_http_200_is_valid_for_a_whole_small_file(self):
        payload = b"synthetic complete download\n"
        spec = {"name": "synthetic", "url": "https://example.invalid/fixture", "bytes": len(payload)}
        with tempfile.TemporaryDirectory() as temp, patch("source_code.scripts.prepare_dependency_upload.urlopen", return_value=ByteResponse(payload, 0, len(payload) - 1, whole=True)):
            target = Path(temp) / "small.whl.000000000000"
            self.assertEqual(fetch_part(spec, 0, len(payload) - 1, target), len(payload))
            self.assertEqual(target.read_bytes(), payload)

    def test_wrong_content_range_never_publishes_a_part(self):
        payload = bytes(range(128))
        spec = {"name": "synthetic", "url": "https://example.invalid/fixture", "bytes": len(payload)}
        with tempfile.TemporaryDirectory() as temp, patch("source_code.scripts.prepare_dependency_upload.urlopen", side_effect=lambda *args, **kwargs: ByteResponse(payload, 0, 63)), patch("sys.stdout", new=io.StringIO()):
            target = Path(temp) / "synthetic.whl.000000000064"
            with self.assertRaisesRegex(ValueError, "requested byte range"):
                fetch_part(spec, 64, 127, target)
            self.assertFalse(target.exists())
            self.assertFalse(list(Path(temp).iterdir()))

    def test_configured_retries_survive_four_transient_failures(self):
        payload = b"synthetic retry fixture"
        spec = {"name": "synthetic", "url": "https://example.invalid/fixture", "bytes": len(payload), "network_attempts": 5}
        responses = [TimeoutError("synthetic transient error") for _ in range(4)] + [ByteResponse(payload, 0, len(payload) - 1)]
        with tempfile.TemporaryDirectory() as temp, patch("source_code.scripts.prepare_dependency_upload.urlopen", side_effect=responses) as download, patch("sys.stdout", new=io.StringIO()):
            target = Path(temp) / "synthetic.whl.000000000000"
            self.assertEqual(fetch_part(spec, 0, len(payload) - 1, target), len(payload))
            self.assertEqual(download.call_count, 5)
            self.assertEqual(target.read_bytes(), payload)


if __name__ == "__main__":
    unittest.main()
