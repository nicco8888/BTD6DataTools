import json
import os
import struct
import tempfile
import unittest
import zipfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from btd6tools import artwork, backend


class ArtworkTests(unittest.TestCase):
    def test_addressable_paths(self):
        data = bytearray(320)
        data[:8] = b"B\x89\xe3\r\x02\0\0\0"

        def put(offset, *values):
            struct.pack_into("<" + "I" * len(values), data, offset, *values)

        def string(offset, text):
            put(offset - 4, len(text))
            data[offset : offset + len(text)] = text.encode()

        key = "a" * 32
        put(8, 36)
        put(32, 8, 64, 144)
        put(68, 80)
        put(80, 96)
        string(96, key)
        put(140, 8, 156, 160)
        put(156, 0x400000B0, 0x400000B0)
        put(176, 208, 184, 240, 0xFFFFFFFF)
        string(208, "Red.png")
        string(240, "Assets/Bloons")
        self.assertEqual(artwork.addresses(data, {key}), {key: "Assets/Bloons/Red.png"})
        self.assertEqual(artwork.addresses(data, set()), {})
        # Ambiguous asset paths must remain unresolved.
        put(160, 208)
        self.assertEqual(artwork.addresses(data, {key}), {})
        put(184 + 4, 176)
        with self.assertRaisesRegex(ValueError, "chain"):
            artwork.addresses(data, {key})
        with self.assertRaisesRegex(ValueError, "Unsupported"):
            artwork.addresses(b"bad", {key})

    def test_stages_follow_model_and_skin(self):
        refs = {("Hero", level): "base" for level in range(1, 21)}
        refs["Hero", 7] = "special"
        self.assertEqual(
            artwork.stages(refs, "Hero", {"special": "skin"}),
            [
                {"first": 1, "last": 6, "portrait": "base"},
                {"first": 7, "last": 7, "portrait": "skin"},
                {"first": 8, "last": 20, "portrait": "base"},
            ],
        )

    def test_atlas_membership(self):
        def sprite(i):
            return SimpleNamespace(
                type=SimpleNamespace(name="Sprite"), path_id=i, peek_name=lambda: "Red"
            )

        a, b = sprite(1), sprite(2)
        atlas = SimpleNamespace(
            type=SimpleNamespace(name="SpriteAtlas"),
            read=lambda: SimpleNamespace(m_Name="Bloons", m_PackedSprites=[b]),
        )
        env = SimpleNamespace(objects=[a, b, atlas], container={})
        self.assertEqual(list(artwork.candidates(env)), [("Bloons[Red]", b)])

    def test_damage_texture_scope(self):
        for name in ("DdtCamoDamageState4Diffuse", "VortexEliteTextureDS1", "LychTexture"):
            self.assertTrue(artwork.model_texture(name))
        for name in ("BfbDamage1PizzaDiffuse", "BadIcon", "MoabDamage7Diffuse"):
            self.assertFalse(artwork.model_texture(name))

    def test_supplemental_buttons(self):
        prefix = "Assets/ResizedImages/UI/UpgradeIcons/"
        self.assertEqual(artwork.supplemental(prefix + "Corvus/Vision.png"), ("spells", "Vision"))
        self.assertEqual(
            artwork.supplemental(prefix + "Geraldo/Gadgeteer/BladeTrapGadgeteer.png"),
            ("shop", "Gadgeteer/BladeTrapGadgeteer"),
        )
        self.assertEqual(
            artwork.supplemental(prefix + "Corvus/DarkRitualAA.png"),
            ("buttons", "Corvus/DarkRitualAA"),
        )
        self.assertIsNone(artwork.supplemental(prefix + "Corvus/CorvusSpellbook.png"))
        self.assertIsNone(artwork.supplemental(prefix + "Other/Portrait.png"))

    def test_broken_catalog_preserves_tower_export(self):
        def towers(data, target, **kwargs):
            target.mkdir()
            (target / "manifest.json").write_text("[]")
            return 1, []

        def broken(data, archive, tables, refs, web, library, progress):
            web.mkdir()
            (web / "unfinished.webp").touch()
            raise ValueError("Unsupported Addressables catalog")

        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            game = base / "game"
            (game / "BloonsTD6_Data").mkdir(parents=True)
            with (
                patch("btd6tools.updates.fingerprint", return_value={}),
                patch("btd6tools.sources.from_unity", side_effect=lambda s, r: (r / "gameplay.zip").touch()),
                patch("btd6tools.backend.prepare", return_value=("abc", True, {})),
                patch("btd6tools.sprites.collect", side_effect=towers),
                patch("btd6tools.artwork.collect", side_effect=broken),
            ):
                out, meta = backend.build(game, base / "snapshots")
            self.assertEqual(meta["artReview"], 1)
            self.assertEqual(meta["extendedImages"], 0)
            self.assertIn("Unsupported Addressables", (out / "raw/art-review.json").read_text())
            self.assertFalse((out / "web/art").exists())
            self.assertEqual(
                json.loads((out / "web/index.json").read_bytes())["files"],
                {"art": "sprites/manifest.json"},
            )

    @unittest.skipUnless(os.getenv("BTD6_GAMEPLAY"), "private gameplay fixture")
    def test_game_references(self):
        archive = Path(os.environ["BTD6_GAMEPLAY"])
        refs = {"heroes": {}, "abilities": {}}
        _, known, tables = backend.prepare(archive, refs=refs)
        self.assertTrue(known)
        doc, groups = artwork.plan(tables, refs, *artwork.game_art(archive))
        self.assertEqual(len(doc["bloons"]), 235)
        self.assertEqual(doc["bloons"]["DiamondbackHeadElite3"]["fallback"], "DiamondbackElite3")
        self.assertEqual(doc["bloons"]["RedRegrowCamo"]["icon"], "Bloons[RedRegrowCamo]")
        self.assertEqual(len(doc["knowledge"]), 145)
        self.assertEqual(len(doc["abilities"]), 1151)
        self.assertEqual(sum(v is None for v in doc["abilities"].values()), 73)
        self.assertEqual(len(doc["heroes"]), 18)
        self.assertEqual(sum(map(len, doc["heroes"].values())), 52)
        for hero, skins in doc["heroes"].items():
            for skin in skins.values():
                stages = skin["stages"]
                self.assertEqual(
                    [i for s in stages for i in range(s["first"], s["last"] + 1)],
                    list(range(1, 21)),
                )
                for s in stages:
                    self.assertEqual(groups[s["portrait"]], "heroes")
                    original = refs["heroes"][hero, s["first"]]
                    if not skin["default"]:
                        self.assertIn(original, skin["swaps"])
                        self.assertEqual(s["portrait"], skin["swaps"][original])
        cyber = doc["heroes"]["Quincy"]["Cyber Quincy"]
        self.assertEqual([s["first"] for s in cyber["stages"]], [1, 3, 7, 10, 20])

    @unittest.skipUnless(os.getenv("BTD6_SNAPSHOT"), "complete private Steam snapshot")
    def test_steam_snapshot(self):
        from PIL import Image

        snapshot = Path(os.environ["BTD6_SNAPSHOT"])
        meta = backend.verify(snapshot)
        self.assertEqual((meta["artReview"], meta["readIssues"]), (0, 0))
        self.assertEqual(meta["artSource"], "Unity")
        self.assertEqual(meta["towerImages"], 852)
        web = snapshot / "web"
        index = json.loads((web / "index.json").read_bytes())
        for rel in index["files"].values():
            self.assertTrue((web / rel).is_file(), rel)
        doc = json.loads((web / index["files"]["artwork"]).read_bytes())
        refs = set(doc["properties"].values()) | set(doc["knowledge"].values())
        for section in ("shop", "spells", "buttons"):
            refs.update(doc[section].values())
        self.assertIn("Overload", doc["spells"])
        self.assertIn("BladeTrap", doc["shop"])
        self.assertIn("DartlingMonkey/EmergencyUnlockMkAA", doc["buttons"])
        refs.update(x for x in doc["abilities"].values() if x)
        for item in doc["bloons"].values():
            refs.add(item["icon"] or doc["bloons"][item["fallback"]]["icon"])
        for skins in doc["heroes"].values():
            for skin in skins.values():
                refs.update((skin["icon"], skin["square"]))
                refs.update(skin["swaps"])
                refs.update(skin["swaps"].values())
                refs.update(r["portrait"] for r in skin["stages"] + skin["store"])
        for base, damage in doc["damage"].items():
            self.assertIn(base, refs)
            refs.update(damage.values())
        self.assertTrue(doc["defeat"].keys() <= refs)
        refs.update(doc["defeat"].values())
        self.assertEqual(doc["missing"], [])
        self.assertEqual(refs, set(doc["files"]))
        links = {"art/" + p for p in doc["files"].values()}
        self.assertEqual(len(links), meta["extendedImages"])
        towers = json.loads((web / index["files"]["art"]).read_bytes())
        links.update("sprites/" + r[k] for r in towers for k in ("icon", "portrait") if r[k])
        self.assertEqual(len(links), meta["images"])
        self.assertEqual(links, {p.relative_to(web).as_posix() for p in web.rglob("*.webp")})
        with zipfile.ZipFile(snapshot.with_suffix(".web.zip")) as z:
            self.assertIsNone(z.testzip())
            self.assertEqual(set(z.namelist()), {
                p.relative_to(web).as_posix() for p in web.rglob("*") if p.is_file()
            })
            for name in z.namelist():
                self.assertEqual(z.read(name), (web / name).read_bytes(), name)
        for path in links:
            with Image.open(web / path) as image:
                image.load()
                self.assertEqual(image.format, "WEBP")
                self.assertTrue(image.getbbox(), path)
        count = 0
        for folder in ("towers", "extended"):
            root = snapshot / "artwork" / folder
            inventory = json.loads((root / "manifest.json").read_bytes())
            if folder == "extended":
                inventory = inventory["objects"]
            for item in inventory.values():
                with Image.open(root / item["file"]) as image:
                    image.load()
                    self.assertEqual(image.size, (item["width"], item["height"]))
                    self.assertEqual(image.format, "PNG")
                count += 1
        self.assertEqual(count, meta["archivedImages"])
        self.assertEqual(count, len(list(snapshot.rglob("*.png"))))
