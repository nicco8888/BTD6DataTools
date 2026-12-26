import json
import tempfile
import unittest
from importlib.util import find_spec
from pathlib import Path
from unittest.mock import patch

from btd6tools import backend, updates
from test_service import ENGLISH, unity_text


@unittest.skipUnless(find_spec("UnityPy"), "optional UnityPy")
class TestUpdates(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)
        self.game = self.base / "steamapps/common/BloonsTD6"
        self.data = self.game / "BloonsTD6_Data"
        self.full = self.data / "StreamingAssets/aa/Full"
        self.full.mkdir(parents=True)
        self.manifest = self.base / "steamapps/appmanifest_960090.acf"
        self.manifest.write_text('"installdir" "BloonsTD6"\n"buildid" "101"\n"LastOwner" "private"')
        self.dest = self.base / "snapshots"
        for prefix, name, payload in (
            ("game_model", b"sim_model", b"unknown"),
            ("game_data", b"other", b"data"),
            ("localization", b"English", ENGLISH),
        ):
            self.bundle(prefix).write_bytes(unity_text(name, payload))
        for prefix in updates.ART:
            self.bundle(prefix).write_bytes(b"art")
        (self.full.parent / "catalog.bin").write_bytes(b"catalog")

    def bundle(self, prefix):
        return self.full / (prefix + "_assets_all_example.bundle")

    def test_initial_partial_and_noop(self):
        result = backend.check_updates(self.game, self.dest)
        self.assertEqual(result["status"], "initial")
        self.assertFalse(result["supported"])
        self.assertFalse(self.dest.exists())
        initial = backend.check_updates(self.data, self.dest, refresh=True)
        folder = Path(initial["snapshot"])
        self.assertEqual(initial["statusAfterBuild"], "partial-unknown-model")
        self.assertNotIn("export", initial)
        self.assertFalse(folder.with_suffix(".web.zip").exists())
        self.assertNotIn("private", (folder / "manifest.json").read_text())
        self.assertEqual(initial["steamBuild"], "101")
        self.bundle("game_data").touch()
        self.bundle("asset_library").rename(self.full / "asset_library_assets_all_renamed.bundle")
        result = backend.check_updates(self.game, self.dest, refresh=True)
        self.assertEqual(result["status"], "unchanged")
        self.assertEqual(list(self.dest.iterdir()), [folder])

    def test_separate_updates_and_diff(self):
        folder, _ = backend.build(self.game, self.dest)
        self.bundle("asset_references").write_bytes(b"new artwork")
        self.assertEqual(backend.check_updates(self.game, self.dest)["changed"], ["asset_references"])
        self.bundle("localization").write_bytes(unity_text(b"English", ENGLISH.replace(b"one", b"two")))
        self.manifest.write_text('"installdir" "BloonsTD6"\n"buildid" "102"')
        result = backend.check_updates(self.game, self.dest, refresh=True)
        self.assertTrue(result["buildChanged"])
        self.assertFalse(result["modelChanged"])
        self.assertEqual(result["changed"], ["asset_references", "localization"])
        self.assertEqual(result["summary"]["byTable"], {"English": 1})
        self.assertIn("Mechanics", result["skipped"])
        diff = json.loads(Path(result["diff"]).read_bytes())
        self.assertEqual(diff["images"]["status"], "unavailable")
        self.assertEqual(diff["inputs"]["afterBuild"], "102")
        backend.verify(folder)
        self.bundle("game_model").write_bytes(unity_text(b"sim_model", b"different"))
        changed = backend.check_updates(self.game, self.dest)
        self.assertTrue(changed["modelChanged"])
        self.assertEqual(changed["changed"], ["game_model"])

    def test_legacy_and_full_preference(self):
        old, _ = backend.build(self.game, self.dest)
        path = old / "manifest.json"
        doc = json.loads(path.read_bytes())
        del doc["metadata"]["installation"]
        backend.write(path, doc)
        half = self.full.parent / "Half"
        half.mkdir()
        (half / "game_model_assets_all_alternate.bundle").write_bytes(b"ignored")
        result = backend.check_updates(self.game, self.dest, old)
        self.assertEqual(result["status"], "incomplete-baseline")
        self.assertEqual(set(result["uncompared"]), {*updates.ART, "catalog"})
        self.assertEqual(result["changed"], [])
        self.assertFalse(result["modelChanged"])

    def test_installation_guard_and_race(self):
        with self.assertRaisesRegex(ValueError, "outside"):
            backend.build(self.data, self.game / "output")
        with self.assertRaisesRegex(ValueError, "changed"):
            backend.build(self.game, self.dest, expected_installation={})
        with patch("btd6tools.updates.fingerprint", side_effect=[{"a": 1}, {"a": 2}]):
            with self.assertRaisesRegex(ValueError, "changed during extraction"):
                backend.build(self.game, self.dest)
        self.assertFalse(list(self.dest.iterdir()))

    def test_art_changes(self):
        first = self.base / "first"
        second = self.base / "second"
        first.mkdir()
        second.mkdir()
        backend.write(first / "manifest.json", {"checksums": {
            "web/art/a.webp": "abc", "web/art/b.webp": "def", "raw/skip": "abc",
        }})
        backend.write(second / "manifest.json", {"checksums": {
            "web/art/b.webp": "xyz", "web/art/c.webp": "new",
        }})
        clean = {"artReview": 0}
        report = updates.image_diff(first, second, clean, clean)
        self.assertEqual(report["added"], ["web/art/c.webp"])
        self.assertEqual(report["removed"], ["web/art/a.webp"])
        self.assertEqual(report["changed"], ["web/art/b.webp"])
        self.assertNotIn("removed", updates.image_diff(first, second, clean, {"artReview": 1}))

    def test_reordered_evidence_and_different_multiplicity(self):
        a = self.base / "first/web"
        b = self.base / "second/web"
        a.mkdir(parents=True)
        b.mkdir(parents=True)
        item = {"Owner": "Tower", "Build or level": "1-1-0", "Ability": "Blast",
                "Alias": "Blast", "Cooldown field": 10, "ID": 1}
        other = dict(item, Ability="Boost")
        backend.write(a / "AbilityLinks.json", [item, other, item])
        backend.write(b / "AbilityLinks.json", [other, dict(item, ID=42)])
        report = updates.evidence_diff(a.parent, b.parent)["tables"]["AbilityLinks"]
        self.assertEqual(report["added"], [])
        self.assertEqual(report["removed"][0]["copies"], 1)
        self.assertEqual(report["removed"][0]["row"]["Ability"], "Blast")
