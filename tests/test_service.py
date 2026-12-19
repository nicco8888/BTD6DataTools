import json
import os
import struct
import tempfile
import unittest
import zipfile
from importlib.util import find_spec
from pathlib import Path

from btd6tools import backend, profile

ENGLISH = b'<R><T id="sample">one</T></R>'


def unity_text(name, payload):
    """Minimal serialized Unity v17 file with one TextAsset."""

    def pack(fmt, *args):
        return struct.pack("<" + fmt, *args)

    def align(b):
        return b + b"\0" * (-len(b) % 4)

    def string(s):
        return align(pack("i", len(s)) + s)

    data = string(name) + string(payload)
    meta = (
        b"2020.3.0f1\0"
        + pack("i?ii?h", 19, False, 1, 49, False, -1)
        + bytes(16)
        + pack("i", 1)
    )
    meta = align(meta) + pack("qIIiiii", 1, 0, len(data), 0, 0, 0, 0) + b"\0"
    off = 20 + len(meta)
    return (
        struct.pack(">IIII", len(meta), off + len(data), 17, off)
        + bytes(4)
        + meta
        + data
    )


class TestService(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)
        self.dest = self.base / "snapshots"
        self.src = self.base / "test.zip"
        self.fixture()

    def fixture(self, english=ENGLISH):
        with zipfile.ZipFile(self.src, "w") as z:
            z.writestr("sim_model.bin", b"unknown")
            z.writestr("English.txt", english)
            z.writestr(
                "MonoBehaviour/round.json",
                json.dumps({"m_Name": "test", "rounds": [{"bloonGroups": []}]}),
            )

    def test_unknown(self):
        path, m = backend.build(self.src, self.dest)
        self.assertEqual(m["counts"], {"English": 1, "Rounds": 1})
        self.assertEqual(m["status"], "partial-unknown-model")
        self.assertRaises(ValueError, backend.export, path, self.base / "out.zip")
        self.assertRaises(ValueError, profile.decode, b"unknown", {})
        self.assertEqual(
            (path / "raw/gameplay.zip").read_bytes(), self.src.read_bytes()
        )

    def test_compare(self):
        first, _ = backend.build(self.src, self.dest)
        self.fixture(ENGLISH.replace(b"one", b"two"))
        second, _ = backend.build(self.src, self.dest)
        diff = backend.compare(first, second)
        self.assertIn("Upgrades", diff["skipped"])
        self.assertEqual(
            diff["changes"],
            [
                {
                    "table": "English",
                    "key": ["sample"],
                    "fields": {"Text": ["one", "two"]},
                }
            ],
        )

    def test_tampering(self):
        path, _ = backend.build(self.src, self.dest)
        (path / "game.sqlite").write_bytes(b"")
        self.assertRaises(ValueError, backend.verify, path)

    def test_failed_import(self):
        with zipfile.ZipFile(self.src, "a") as z:
            z.writestr("duplicate/sim_model.bin", b"bad")
        self.assertRaises(ValueError, backend.build, self.src, self.dest)
        self.assertEqual(list(self.dest.iterdir()), [])

    def test_bad_art(self):
        art = self.base / "art.zip"
        with zipfile.ZipFile(art, "w") as z:
            z.writestr(
                "manifest.json",
                json.dumps(
                    [{"tower": "a", "code": "b", "portrait": "../icons/a.webp"}]
                ),
            )
        with self.assertRaisesRegex(ValueError, "Unsafe"):
            backend.build(self.src, self.dest, art)
        self.assertEqual(list(self.dest.iterdir()), [])

    @unittest.skipUnless(find_spec("UnityPy"), "optional UnityPy")
    def test_unity(self):
        game = self.base / "game"
        data = game / "BloonsTD6_Data"
        data.mkdir(parents=True)
        for prefix, name, value in [
            ("game_model", b"sim_model", b"unknown"),
            ("game_data", b"other", b"{}"),
            ("localization", b"English", ENGLISH),
        ]:
            (data / (prefix + "_assets_all_a.bundle")).write_bytes(
                unity_text(name, value)
            )
        path, m = backend.build(game, self.dest)
        self.assertEqual(m["counts"]["English"], 1)
        self.assertEqual(len(list((path / "raw").glob("*.bundle"))), 3)

    @unittest.skipUnless(os.getenv("BTD6_GAMEPLAY"), "private gameplay fixture")
    def test_reference(self):
        art = os.getenv("BTD6_ART")
        path, m = backend.build(os.environ["BTD6_GAMEPLAY"], self.dest, art)
        self.assertEqual(m["status"], "decoded")
        self.assertEqual(backend.compare(path, path)["changes"], [])
        if art:
            self.assertEqual(m["images"], 852)
        out = backend.export(path, self.base / "web.zip")
        self.assertRaises(FileExistsError, backend.export, path, out)
        with zipfile.ZipFile(out) as z:
            self.assertIsNone(z.testzip())
            self.assertNotIn("game.sqlite", z.namelist())
            builds = json.loads(z.read("builds.json"))
            self.assertEqual(len(builds), 1742)
            self.assertEqual(sum(bool(r["upgrade"]) for r in builds), 419)
            dart = {r["Build"]: r for r in builds if r["Tower"] == "Dart Monkey"}
            self.assertEqual(dart["0-0-0"]["Range"], 32)
            self.assertEqual(dart["2-0-5"]["EstimatedTotal"], 24955)
            rounds = json.loads(z.read("Rounds.json"))
            self.assertEqual(len(rounds), 5496)
            self.assertEqual(len({r["Set"] for r in rounds}), 54)
            self.assertEqual(sum(len(r["Groups"]) for r in rounds), 22726)

    def test_previous_export(self):
        old = self.base / "GameArchive/run/Export-test"
        text = old / "TextAsset"
        text.mkdir(parents=True)
        (text / "00003_0000002_sim_model.bin").write_bytes(b"new")
        (text / "00004_0000332_English.txt").write_bytes(ENGLISH)
        (old / "MonoBehaviour").mkdir()
        (old / "MonoBehaviour/00008_wrong.json").write_bytes(b"bad")
        path, m = backend.build(self.base, self.dest)
        self.assertEqual(m["counts"]["English"], 1)
        self.assertEqual(backend.verify(path)["status"], "partial-unknown-model")

    @unittest.skipUnless(find_spec("UnityPy"), "optional UnityPy")
    def test_special_super_monkey_from_asset_references(self):
        from types import SimpleNamespace
        from unittest.mock import patch

        from PIL import Image

        from btd6tools import sprites

        for variant in ("Full", "Half"):
            folder = self.base / variant
            folder.mkdir()
            (folder / "asset_references_assets_all_test.bundle").touch()
        regular = self.base / "Full/asset_library_assets_all_test.bundle"
        regular.touch()
        full = self.base / "Full/asset_references_assets_all_test.bundle"
        rel = "super-monkey/special/5-5-5.webp"
        catalog = json.loads(Path(sprites.__file__).with_name("catalog.json").read_text())

        def candidate(kind, name, path):
            sample = bytes.fromhex(catalog["matches"][path]["sample"])
            image = Image.frombytes("RGB", (8, 8), sample)
            return SimpleNamespace(
                type=SimpleNamespace(name=kind),
                peek_name=lambda: name,
                read=lambda: SimpleNamespace(image=image),
            )

        dart = "dart-monkey/portraits/0-0-0.webp"
        objects = [
            candidate("Sprite", "555-SuperMonkey", dart),
            candidate("Texture2D", "555-SuperMonkey", rel),
            candidate("Texture2D", catalog["matches"][dart]["names"][0], dart),
        ]

        def load(*files):
            return SimpleNamespace(objects=objects if str(full) in files else [])

        with patch("UnityPy.load", side_effect=load) as loader:
            count, missing = sprites.collect(self.base, self.dest)
        loader.assert_any_call(str(full))
        self.assertEqual(count, 1)
        self.assertNotIn(rel, missing)
        rows = json.loads((self.dest / "manifest.json").read_text())
        self.assertEqual(rows, [r for r in catalog["rows"] if r["portrait"] == rel])
        with Image.open(self.dest / rel) as portrait:
            portrait.load()
            self.assertEqual(portrait.format, "WEBP")

    @unittest.skipUnless(find_spec("UnityPy"), "optional UnityPy")
    def test_unity_art(self):
        from types import SimpleNamespace
        from unittest.mock import patch

        from PIL import Image

        from btd6tools import sprites

        data = self.base / "Full"
        data.mkdir()
        (data / "asset_library_assets_all_test.bundle").touch()
        catalog = json.loads(
            Path(sprites.__file__).with_name("catalog.json").read_text()
        )
        ref = catalog["matches"]["dart-monkey/portraits/0-0-0.webp"]
        image = Image.frombytes("RGB", (8, 8), bytes.fromhex(ref["sample"]))
        obj = SimpleNamespace(
            type=SimpleNamespace(name="Texture2D"),
            peek_name=lambda: ref["names"][0],
            read=lambda: SimpleNamespace(image=image),
        )
        with patch("UnityPy.load", return_value=SimpleNamespace(objects=[obj])):
            count, missing = sprites.collect(self.base, self.dest)
        self.assertEqual((count, len(missing)), (1, 851))
        self.assertEqual(
            json.loads((self.dest / "manifest.json").read_text())[0]["tower"],
            "Dart Monkey",
        )
