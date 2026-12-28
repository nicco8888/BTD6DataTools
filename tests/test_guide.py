import base64
import hashlib
import http.client
import json
import os
import re
import struct
import tempfile
import threading
import unittest
from pathlib import Path

from btd6tools import desktop, guide


class GuideTests(unittest.TestCase):
    def test_crosspaths(self):
        self.assertEqual(len(set(guide.main_codes())), 15)
        self.assertEqual(guide.options("0-2-0", {"1-2-0", "0-2-2", "3-2-0"}),
                         ["0-2-0", "1-2-0", "0-2-2"])
        for code in ("paragon", "0-0-0"):
            self.assertEqual(guide.options(code, {"1-0-0"}), [code])

    def test_embedded_notes(self):
        note = "</script><script>alert(1)</script>"
        html = guide.page({"notes": note})
        self.assertNotIn(note.encode(), html)
        self.assertIn(b"\\u003c/script>", html)
        self.assertNotIn(b"/*PAYLOAD*/", html)

    def test_icon_embedded_in_portable_guide(self):
        raw = (guide.STATIC / "fieldguide.ico").read_bytes()
        reserved, kind, count = struct.unpack_from("<HHH", raw)
        self.assertEqual((reserved, kind), (0, 1))
        sizes = {raw[6 + i * 16] or 256 for i in range(count)}
        self.assertTrue({16, 32, 48, 256}.issubset(sizes))
        html = guide.page({})
        match = re.search(rb'href="data:image/x-icon;base64,([^"]+)"', html)
        self.assertIsNotNone(match)
        self.assertEqual(base64.b64decode(match.group(1)), raw)

    def test_legacy_and_corruption(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            (p / "web").mkdir()
            path = p / "web/Mechanics.json"
            path.write_bytes(b'[{"Kind":"Tower"}]')
            doc = {"metadata": {"status": "decoded"},
                   "checksums": {"web/Mechanics.json": hashlib.sha256(path.read_bytes()).hexdigest()}}
            (p / "manifest.json").write_text(json.dumps(doc))
            self.assertIn("predates", guide.Snapshot(p).status)
            path.write_bytes(b"[]")
            with self.assertRaisesRegex(ValueError, "Checksum"):
                guide.Snapshot(p)

    def test_session(self):
        with tempfile.TemporaryDirectory() as tmp, desktop.server_for(tmp) as server:
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                def request(route, method="GET", **headers):
                    conn = http.client.HTTPConnection(server.host, timeout=5)
                    try:
                        conn.request(method, route, b'{"op":"unknown"}', headers)
                        res = conn.getresponse()
                        res.read()
                        return res.status
                    finally:
                        conn.close()

                prefix = server.prefix
                self.assertEqual(request("/"), 404)
                self.assertEqual(request(prefix, Host="example.org"), 404)
                self.assertEqual(request(prefix), 200)
                self.assertEqual(request(prefix + "job"), 200)
                self.assertEqual(request(prefix + "img/../manifest.json"), 404)
                self.assertEqual(request(prefix + "action", "POST"), 403)
                headers = {"Origin": "http://" + server.host, "X-BTD6": "1"}
                self.assertEqual(request(prefix + "action", "POST", **headers), 400)
                self.assertFalse(any(Path(tmp).iterdir()))
            finally:
                server.shutdown()
                thread.join()


@unittest.skipUnless(os.getenv("BTD6_SNAPSHOT"), "requires a local Steam snapshot")
class SnapshotGuideTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.snap = guide.Snapshot(os.environ["BTD6_SNAPSHOT"])

    def test_every_build_reachable(self):
        snap = self.snap
        self.assertEqual(len(snap.towers), 27)
        self.assertEqual(len(snap.heroes), 18)
        self.assertEqual(len(snap.rows), 2102)
        for tower in snap.towers.values():
            builds = tower["builds"]
            nodes = [v for v in builds.values() if "options" in v]
            self.assertEqual({c for v in nodes for c in v["options"]}, set(builds))
            self.assertTrue(all(v["pic"] for v in nodes))
        for name, hero in snap.heroes.items():
            self.assertIn(name, hero["skins"])
            for skin in hero["skins"].values():
                self.assertTrue(all(s["pic"] for s in skin["stages"]))
        self.assertTrue(any("555 Super Monkey" in item[2] for item in snap.gallery))

    def test_local_changes(self):
        with tempfile.TemporaryDirectory() as tmp:
            app = desktop.Workspace(tmp)
            app.snap = self.snap
            req = dict(id=self.snap.folder.name, op="note", tower="Wizard Monkey",
                       code="0-2-0", ideal="1-2-0", why="targeting", alternate="")
            app.action(req)
            self.assertEqual(app.notes()["Wizard Monkey/0-2-0"]["why"], "targeting")
            self.assertEqual(app.notes()["Wizard Monkey/0-2-0"]["signature"],
                             self.snap.towers["Wizard Monkey"]["builds"]["0-2-0"]["signature"])
            for bad in ({"ideal": "5-2-0"}, {"id": "stale"}):
                with self.assertRaises(ValueError):
                    app.action({**req, **bad})
            trial = dict(id=req["id"], op="trial", owner=req["tower"], build="1-2-0",
                         target="DDT", options={}, damage=True)
            self.assertEqual(app.action(trial)["status"], "Conflict")
            row = app.action(dict(id=req["id"], op="audit"))["trials"][0]
            self.assertEqual(row["owner"], "Wizard Monkey")
            self.assertEqual(row["target"], "DDT")
            self.assertEqual(row["status"], "Conflict")

    def test_crosspath_effects(self):
        count = 0
        for tower in self.snap.towers.values():
            for code in guide.main_codes():
                r = tower["builds"][code]
                self.assertEqual([e["build"] for e in r["effects"]], r["options"][1:])
                self.assertEqual(len(r["effects"]), 4)
                for choice in r["choices"]:
                    self.assertIn(choice["build"], r["options"][1:])
                count += 1
        self.assertEqual(count, 405)
        wiz = self.snap.towers["Wizard Monkey"]["builds"]["0-2-0"]
        effects = {e["build"]: e for e in wiz["effects"]}
        self.assertEqual(effects["0-2-2"]["range"], 10)
        self.assertEqual(effects["0-2-2"]["properties"]["Camo"], ["Blocked", "Pass"])
        expected = {("Main attack", 8), ("Wall of Fire", 15)}
        if "web/ProjectileStats.json" in self.snap.checks:
            expected.add(("Fireball / Explosion", 20))
        self.assertEqual({(c["attack"], c["to"]) for c in effects["0-2-1"]["changes"]}, expected)
        self.assertEqual({c["attack"] for c in effects["2-2-0"]["changes"]},
                         {"Main attack", "Fireball / Explosion"})
        choices = {c["goal"]: c["build"] for c in wiz["choices"]}
        self.assertEqual(choices["Fire placement"], "1-2-0")
        self.assertEqual(choices["Pierce · Wall of Fire"], "0-2-1")
        if "web/BuildDetails.json" in self.snap.checks:
            self.assertTrue(self.snap.towers["Banana Farm"]["builds"]["0-2-0"]["choices"])

    def test_export(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "guide.html"
            guide.export(self.snap, out)
            html = out.read_bytes()
            self.assertIn(b"data:image/webp;base64,", html)
            self.assertNotIn(str(self.snap.folder).encode(), html)
            with self.assertRaises(FileExistsError):
                guide.export(self.snap, out)
            with self.assertRaises(ValueError):
                guide.export(self.snap, self.snap.folder / "guide.html")
