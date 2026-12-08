"""Recording helpers must reject altered/missing assets and external URLs."""
from pathlib import Path
import tempfile
import unittest

from application.backend.recording_check import checked_file, local_url


class RecordingCheckTests(unittest.TestCase):
    def test_only_localhost_without_credentials_is_accepted(self):
        self.assertEqual(local_url("http://127.0.0.1:8000/"), "http://127.0.0.1:8000")
        for url in ["https://example.org", "http://127.0.0.1.example.org", "http://user:secret@localhost:8000", "http://localhost:8000/remote"]:
            with self.assertRaises(ValueError):
                local_url(url)

    def test_missing_and_changed_assets_are_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with self.assertRaises(ValueError):
                checked_file(root, "absent")
            path = root / "asset"; path.write_text("original")
            sha = checked_file(root, "asset")
            path.write_text("changed")
            with self.assertRaisesRegex(ValueError, "hash mismatch"):
                checked_file(root, "asset", sha)
            with self.assertRaises(ValueError):
                checked_file(root, "../outside")


if __name__ == "__main__":
    unittest.main()
