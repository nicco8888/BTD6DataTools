import contextlib
import io
import json
import os
import tempfile
import unittest
from pathlib import Path

from btd6tools import backend, cli, mechanics, sources


def hit(mask=0, camo="Open", ability=None, conditional=False):
    return {
        "mask": mask, "camo": camo, "ability": ability,
        "conditional": conditional, "camoBasis": "filters",
    }


def build(*paths):
    return {
        "Owner": "Example", "Build": "0-0-0", "Paths": paths, "Knowledge": [],
        "Abilities": [], "Notes": [],
    }


class TestMechanics(unittest.TestCase):
    def test_immunities_must_pass_on_one_path(self):
        row = build(hit(1), hit(2))
        self.assertEqual(mechanics.evaluate(row, "Lead"), "Pass")
        self.assertEqual(mechanics.evaluate(row, "Black"), "Pass")
        self.assertEqual(mechanics.evaluate(row, "DDT"), "Blocked")
        self.assertEqual(mechanics.evaluate(row, "DDT", village="radar"), "Blocked")
        self.assertEqual(mechanics.evaluate(row, "DDT", village="mib"), "Pass")
        self.assertEqual(mechanics.evaluate(build(hit(2), hit(4)), "Zebra"), "Blocked")
        self.assertEqual(mechanics.evaluate(build(hit(1), hit(16)), "Lead", frozen=True), "Blocked")

    def test_camo_cannot_be_borrowed(self):
        row = build(hit(0, "Blocked"), hit(1, "Open"))
        self.assertEqual(mechanics.evaluate(row, "Camo"), "Pass")
        self.assertEqual(mechanics.evaluate(row, "Lead", camo=True), "Blocked")
        self.assertEqual(mechanics.evaluate(row, "DDT", village="radar"), "Pass")
        self.assertEqual(mechanics.evaluate(build(hit(0, "Review")), "Camo"), "Review")

    def test_review_is_distinct_from_immunity(self):
        self.assertEqual(mechanics.evaluate(build(), "Red", village="mib"), "Review")
        row = build(hit(1), hit(0, conditional=True))
        self.assertEqual(mechanics.evaluate(row, "Lead"), "Review")
        self.assertEqual(mechanics.evaluate(row, "Red"), "Pass")

    def test_ability_isolation(self):
        row = build(hit(8), hit(0, ability=1))
        row["Abilities"] = [{"name": "Burst", "id": 1}, {"name": "Buff", "id": 2}]
        self.assertEqual(mechanics.evaluate(row, "Purple"), "Blocked")
        self.assertEqual(mechanics.evaluate(row, "Purple", ability=1), "Pass")
        self.assertEqual(mechanics.evaluate(row, "Purple", ability=2), "Review")
        with self.assertRaises(ValueError):
            mechanics.evaluate(row, "Purple", ability=3)

    def test_knowledge_and_support_scope(self):
        row = build(hit(17, "Blocked"))
        row["Knowledge"] = ["HardTacks"]
        self.assertEqual(mechanics.evaluate(row, "Frozen", knowledge=["HardTacks"]), "Pass")
        self.assertEqual(mechanics.evaluate(row, "Lead", knowledge=["HardTacks"]), "Blocked")
        with self.assertRaises(ValueError):
            mechanics.evaluate(row, "Frozen", knowledge=["HotMagic"])
        row["Build"] = "paragon"
        with self.assertRaises(ValueError):
            mechanics.evaluate(row, "Lead", village="mib")

    def test_cli_and_tampering(self):
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            web = base / "web"
            web.mkdir()
            table = web / "Mechanics.json"
            backend.write(table, [build(hit(17, "Blocked"))])
            backend.write(base / "manifest.json", {
                "metadata": {"status": "decoded"},
                "checksums": {"web/Mechanics.json": sources.digest(table)},
            })
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                status = cli.main(["check", folder, "example", "0-0-0", "DDT", "--village", "mib"])
            self.assertEqual(status, 0)
            self.assertEqual(json.loads(output.getvalue())["result"], "Pass")
            with self.assertRaisesRegex(ValueError, "Unknown tower"):
                backend.check(base, "Example", "9-9-9")
            table.write_bytes(b"[]")
            with self.assertRaisesRegex(ValueError, "Verification failed"):
                backend.check(base, "Example", "0-0-0")

    def test_external_observations(self):
        row = build(hit(1), hit(0, ability=7, conditional=True))
        row["Abilities"] = [{"id": 7, "name": "Burst"}]
        trial = {"owner": "Example", "build": "0-0-0", "target": "Lead", "damage": True}
        trials = [trial, dict(trial, options={"village": "mib"}), dict(trial, options={"ability": 7})]
        result = mechanics.compare_trials([row], trials)
        self.assertEqual([r["status"] for r in result], ["Conflict", "Match", "Review"])
        with self.assertRaises(ValueError):
            mechanics.compare_trials([row], [dict(trial, damage="false")])
        with self.assertRaises(ValueError):
            mechanics.compare_trials([row], [dict(trial, options={"camo": "no"})])


@unittest.skipUnless(os.getenv("BTD6_GAMEPLAY"), "private gameplay fixture")
class TestInstalledModel(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        _, known, cls.tables = backend.prepare(Path(os.environ["BTD6_GAMEPLAY"]))
        if not known:
            raise AssertionError("Expected the supported game model")
        cls.rows = {(r["Owner"], r["Build"]): r for r in cls.tables["Mechanics"]}

    def test_complete_coverage(self):
        self.assertEqual(len(self.rows), 2102)
        self.assertEqual(sum(len(r["Paths"]) for r in self.rows.values()), 5477)
        self.assertEqual(sum(len(r["Abilities"]) for r in self.rows.values()), 1015)
        checks = self.tables["MechanicsChecks"]
        self.assertEqual(len(checks), 68)
        self.assertEqual([c for c in checks if c["Status"] != "Match"], [])
        report = mechanics.audit(self.tables["Mechanics"])
        self.assertEqual(sum(report["baseTotals"].values()), 21020)
        cases = [(g["owner"], code, g["target"]) for g in report["reviewGroups"] for code in g["builds"]]
        self.assertEqual(len(cases), len(set(cases)))
        self.assertEqual(set(cases), {(owner, code, k) for (owner, code), r in self.rows.items()
                                     for k, v in r["Base"].items() if v == "Review"})
        self.assertEqual(report["towers"], 1742)
        self.assertEqual(report["heroLevels"], 360)
        for row in self.rows.values():
            self.assertEqual(row["Base"], mechanics.summarize(row))
            for ability in row["Abilities"]:
                self.assertEqual(ability["results"], mechanics.summarize(row, ability=ability["id"]))

    def test_crosspaths_and_detection(self):
        self.assertEqual(self.rows["Ninja Monkey", "0-0-0"]["Base"]["Camo"], "Pass")
        spike = self.rows["Spike Factory", "0-0-0"]
        self.assertEqual(spike["Base"]["Camo"], "Pass")
        self.assertEqual(spike["Paths"][0]["target"], "Blocked")
        self.assertEqual(spike["Base"]["DDT"], "Blocked")
        self.assertEqual(self.rows["Spike Factory", "2-0-0"]["Base"]["DDT"], "Pass")
        self.assertEqual(self.rows["Dart Monkey", "4-0-2"]["Base"]["DDT"], "Pass")
        self.assertEqual(self.rows["Dart Monkey", "4-0-0"]["Base"]["DDT"], "Blocked")
        self.assertEqual(self.rows["Dart Monkey", "0-0-2"]["Base"]["DDT"], "Blocked")
        frag = self.rows["Bomb Shooter", "0-0-2"]
        self.assertEqual([frag["Base"][k] for k in ("Lead", "Black")], ["Pass", "Pass"])
        self.assertEqual(mechanics.evaluate(frag, "DDT", village="radar"), "Blocked")
        self.assertTrue(self.rows["Wizard Monkey", "1-2-0"]["Notes"])
        self.assertFalse(self.rows["Wizard Monkey", "0-2-2"]["Notes"])
        self.assertEqual(self.rows["Banana Farm", "0-0-0"]["Base"]["Lead"], "Blocked")

    def test_knowledge_activation(self):
        sky = self.rows["Skywarden", "0-0-0"]
        self.assertEqual(sky["KnowledgeChanges"]["HotMagic"], {"Frozen": "Pass"})
        avatar = self.rows["Super Monkey", "3-0-2"]
        self.assertEqual(avatar["KnowledgeChanges"]["StrikeDownTheFalse"], {"Purple": "Pass"})
        self.assertNotIn("StrikeDownTheFalse", self.rows["Super Monkey", "2-0-2"]["Knowledge"])
        charge = self.rows["Boomerang Monkey", "0-4-2"]
        mk = ["BionicAugmentation"]
        self.assertEqual(mechanics.evaluate(charge, "DDT", knowledge=mk), "Blocked")
        active = charge["Abilities"][0]["id"]
        self.assertEqual(mechanics.evaluate(charge, "DDT", ability=active), "Blocked")
        self.assertEqual(mechanics.evaluate(charge, "DDT", knowledge=mk, ability=active), "Pass")
        tech = self.rows["Super Monkey", "0-4-0"]
        self.assertEqual(tech["Base"]["Purple"], "Blocked")
        self.assertEqual(tech["Abilities"][0]["results"]["Purple"], "Pass")

    def test_filter_scope_and_primary_blasts(self):
        for name, code in [
            ("Sniper Monkey", "0-0-0"), ("Mortar Monkey", "0-0-0"),
            ("Dartling Gunner", "0-3-0"), ("Bomb Shooter", "0-0-5"),
            ("Monkey Sub", "0-2-0"), ("Glue Gunner", "2-0-0"),
        ]:
            row = self.rows[name, code]
            self.assertEqual(row["Base"]["Red"], "Pass", name)
            self.assertTrue(any(p["assumptions"] for p in row["Paths"]), name)
        ice = self.rows["Ice Monkey", "2-0-0"]
        self.assertEqual(ice["Base"]["DDT"], "Blocked")
        self.assertTrue(any("Moabs" in p["excludedTags"] for p in ice["Paths"]))
        wizard = self.rows["Wizard Monkey", "1-2-0"]
        self.assertEqual(wizard["Base"]["Purple"], "Review")
        self.assertTrue(any("secondary projectile" in p["review"] for p in wizard["Paths"]))
        self.assertEqual(self.rows["Monkey Sub", "4-0-0"]["Base"]["Red"], "Pass")
        self.assertEqual(self.rows["Glue Gunner", "0-0-0"]["Base"]["Red"], "Blocked")

    def test_carriers_and_trigger_scope(self):
        for owner, build, target, expected in [
            ("Ice Monkey", "0-0-0", "Frozen", "Blocked"),
            ("Ice Monkey", "0-0-2", "Frozen", "Pass"),
            ("Ice Monkey", "2-0-0", "Lead", "Pass"),
            ("Bloonscrapper", "0-0-0", "Camo", "Blocked"),
            ("Bloonscrapper", "0-3-0", "Camo", "Pass"),
            ("Bloonscrapper", "0-3-0", "DDT", "Review"),
            ("Quincy", "6", "Lead", "Blocked"), ("Quincy", "7", "Lead", "Pass"),
            ("Psi", "1", "Camo", "Pass"), ("Psi", "5", "Lead", "Blocked"),
            ("Psi", "6", "Lead", "Pass"), ("Psi", "11", "Purple", "Pass"),
            ("Psi", "20", "DDT", "Pass"), ("Etienne", "1", "Red", "Pass"),
            ("Beast Handler", "0-1-0", "Lead", "Blocked"),
            ("Beast Handler", "0-2-0", "Lead", "Pass"),
            ("Monkey Village", "0-2-0", "Camo", "Blocked"),
        ]:
            with self.subTest(owner=owner, build=build, target=target):
                self.assertEqual(self.rows[owner, build]["Base"][target], expected)

    def test_production_and_support(self):
        values = {(r["Tower"], r["Build"]): r["Stats"] for r in self.tables["BuildDetails"]}
        self.assertEqual(values["Banana Farm", "2-0-3"]["Batch income per round"], 400)
        self.assertEqual(values["Banana Farm", "0-2-3"]["Batch income per round"], 400)
        self.assertEqual(values["Banana Farm", "2-3-0"]["Deposits before interest"], 325)
        self.assertEqual(values["Banana Farm", "0-0-5"]["Combined round income"], 5120)
        self.assertEqual(values["Monkey Village", "0-1-0"]["Grow Blocker"], 1)
        self.assertEqual(values["Monkey Village", "2-0-2"]["Discount through tier 3 (%)"], 15)
        self.assertEqual(values["Monkey Village", "2-0-2"]["Jungle Drums rate bonus (%)"], 17.65)
        self.assertEqual(values["Monkey Buccaneer", "0-0-3"]["Fixed round income"], 200)
        self.assertEqual(next(r["Base round income"] for r in self.tables["Heroes"]
                              if r["Hero"] == "Benjamin" and r["Level"] == 17), 5000)

    def test_projectile_and_bonus_ownership(self):
        by_build = {(r["Tower"], r["Build"]): r for r in self.tables["AttackStats"]}
        for key, count in [(("Tack Shooter", "0-0-0"), 8), (("Dart Monkey", "0-3-0"), 3),
                           (("Druid", "0-0-0"), 5), (("Ninja Monkey", "4-0-0"), 5)]:
            self.assertEqual(by_build[key]["Attacks"][0]["stats"]["Projectiles"], count)
        bomb = by_build["Bomb Shooter", "0-3-0"]["Attacks"]
        self.assertTrue(any(r["name"] == "Explosion" and r["stats"].get("MOAB-class bonus") == 15 for r in bomb))
        self.assertEqual(by_build["Engineer Monkey", "1-0-0"]["Units"], [{"scope": "Ordinary", "name": "Sentry"}])
        self.assertIn({"scope": "Ability", "name": "Phoenix"}, by_build["Wizard Monkey", "0-4-0"]["Units"])

    def test_goal_coverage(self):
        effects = {(r["Tower"], r["Build"]): r["Effects"] for r in self.tables["CrosspathEffects"]}
        self.assertEqual(len(effects), 405)
        for r in self.tables["CrosspathSuggestions"]:
            legal = {e["build"] for e in effects[r["Tower"], r["Build"]]}
            self.assertTrue(r["Choices"])
            self.assertTrue(all(c["build"] in legal for c in r["Choices"]))
