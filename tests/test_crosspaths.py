import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from btd6tools import backend, crosspaths as cp, guide


class AnalysisTests(unittest.TestCase):
    def test_refresh_exports_notes_only_for_supported_changes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            notes = {"Wizard Monkey/0-2-0": {"ideal": "1-2-0"}}
            (root / "crosspaths.json").write_text(json.dumps(notes))
            folder = root / "new-snapshot"
            meta = dict(status="decoded", artReview=0, readIssues=0, mechanicsIssues=0)
            with (patch.object(backend.updates, "inspect", return_value=({"status": "initial"}, {})),
                  patch.object(backend, "build", return_value=(folder, meta)),
                  patch.object(backend, "export"), patch.object(guide, "export") as export):
                backend.check_updates("input", root, refresh=True)
                export.assert_called_once_with(folder, folder.with_suffix(".html"), notes)
            self.assertEqual(json.loads((root / "crosspaths.json").read_bytes()), notes)

    def test_signature_tracks_crosspath_values(self):
        base = dict(total=300, range=40, attacks=[], base={}, notes=[], options=["1-0-0", "1-1-0"])
        builds = {"1-0-0": base, "1-1-0": dict(base, total=400)}
        original = cp.signature(builds, "1-0-0")
        base["pic"] = "new.webp"
        self.assertEqual(cp.signature(builds, "1-0-0"), original)
        builds["1-1-0"]["range"] = 50
        self.assertNotEqual(cp.signature(builds, "1-0-0"), original)

    def test_duplicate_names_different_paths(self):
        tables = {"WeaponLinks": [], "DamagePaths": []}
        for i, attack in enumerate(["Fireball", "Wall of Fire"]):
            fields = {"Owner": "Wizard Monkey", "Build or level": "0-2-0", "Scope": "Other"}
            tables["WeaponLinks"].insert(0, {
                **fields, "Weapon ID": i, "Projectile ID": i+10,
                "Interval": 2+i, "Pierce": 1+i, "Projectile": "Projectile",
            })
            tables["DamagePaths"].append({
                **fields, "Kind": "Hit", "Damage field": 1,
                "ID chain": f"20 / 21 / {i} / {i+10} / 22",
                "Reference chain": f"Owner / AttackModel_Attack {attack}_ / WeaponModel_Weapon"
                                   " / ProjectileModel_Projectile / DamageModel_Projectile_",
            })
        rows = cp.attack_stats(tables)["Wizard Monkey", "0-2-0"]
        self.assertEqual([(r["name"], r["stats"]["Pierce"]) for r in rows if "Pierce" in r["stats"]],
                         [("Fireball", 1), ("Wall of Fire", 2)])
        self.assertFalse(any("benchmark" in r for r in rows))

    def test_rate_and_ambiguity(self):
        a = cp.record("Other", ["WeaponModel_Weapon"], {"Interval (s)": 2})
        b = cp.record("Other", ["WeaponModel_Weapon"], {"Interval (s)": 1})
        changes, review = cp.compare_stats([a], [b])
        self.assertFalse(review)
        self.assertEqual(changes[0]["ratePercent"], 100)
        self.assertEqual(cp.compare_stats([a, b], [b, a]), ([], False))
        self.assertEqual(cp.compare_stats([a], [a, b]), ([], True))

    def test_cheapest_tie_and_ability_isolation(self):
        e = {"properties": {"Camo": ["Blocked", "Review"]}, "notes": [], "range": 0,
             "review": True, "build": "2-0-2", "extra": 800,
             "changes": [{"ability": True, "attack": "Burst", "stat": "Damage", "from": 1, "to": 3}]}
        self.assertEqual(cp.suggest([e]), [])
        e["properties"]["Camo"][1] = "Pass"
        choices = cp.suggest([e, {**e, "build": "2-0-1", "extra": 400}])
        self.assertEqual(len(choices), 1)
        self.assertEqual(choices[0]["build"], "2-0-1")
        self.assertEqual(choices[0]["confidence"], "Limited")
