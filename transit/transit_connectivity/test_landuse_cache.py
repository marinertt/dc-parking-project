"""Reject stale classifications instead of silently joining different geometry."""

import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from build_heatmap import attach_landuse


class CacheTests(unittest.TestCase):
    def fixture(self, root):
        faces = b"original curb geometry"
        (root / "blockfaces.json").write_bytes(faces)
        digest = hashlib.sha256(faces).hexdigest()
        cache = dict(
            meta=dict(blockfaces_sha256=digest, source=dict(sha256="unused")),
            features={"face-1": dict(category="residential")},
        )
        (root / "blockface_landuse.json").write_text(json.dumps(cache))
        return dict(
            features=[dict(id="face-1")],
            meta=dict(source_manifest={"blockfaces.json": dict(sha256=digest)}),
        )

    def test_matching_classifications_are_attached(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            payload = self.fixture(root)
            attach_landuse(payload, root)
            self.assertEqual(
                payload["features"][0]["land_use"]["category"], "residential"
            )

    def test_changed_geometry_is_rejected_even_if_ids_match(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            payload = self.fixture(root)
            (root / "blockfaces.json").write_text("changed geometry")
            with self.assertRaisesRegex(ValueError, "Blockface input differs"):
                attach_landuse(payload, root)

    def test_missing_face_ids_are_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            payload = self.fixture(root)
            payload["features"].append(dict(id="face-2"))
            with self.assertRaisesRegex(ValueError, "same blockface IDs"):
                attach_landuse(payload, root)


if __name__ == "__main__":
    unittest.main()
