"""Local revision matching for the opt-in particle overlay."""
import hashlib
from pathlib import Path
import tempfile
import unittest

from enable_effects import matches


class EffectRevisionTests(unittest.TestCase):
    def test_only_matching_assets(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            match = b"original"
            index = root / "revisions"
            index.write_text(f"{len(match)} {hashlib.sha256(match).hexdigest()}\n")
            for key, data in (("10", match), ("11", b"changed!"), ("12", b"x"), ("13", match)):
                path = root / key
                path.mkdir()
                if key != "13":
                    (path / "project.json").write_text("{}")
                (path / "scene.pkg").write_bytes(data)
            (root / "14").symlink_to(root / "10", target_is_directory=True)
            self.assertEqual(matches(root, index), ["10"])
            self.assertEqual(matches(root / "absent", index), [])
