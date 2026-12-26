import json
import os
import shutil
import subprocess
import unittest
from pathlib import Path

from btd6tools import guide, mechanics


class ConditionalTests(unittest.TestCase):
    def test_secondary_does_not_bypass_filters(self):
        path = dict(mask=1, camo="Blocked", ability=None, conditional=True,
                    camoBasis="filters", uncertainMask=4, condition="blast", assumptions=[])
        row = dict(Paths=[path], Knowledge=[], Build="0-0-0")
        self.assertEqual(mechanics.evaluate(row, "Black"), "Review")
        for target, expected in [("Black", "Pass"), ("Lead", "Blocked"),
                                 ("White", "Review"), ("Camo", "Blocked")]:
            self.assertEqual(mechanics.evaluate(row, target, triggered=True), expected)
        self.assertTrue(path["conditional"])


@unittest.skipUnless(os.getenv("BTD6_SNAPSHOT"), "Requires local snapshot")
class PlannerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.snap = guide.Snapshot(Path(os.environ["BTD6_SNAPSHOT"]))

    def test_profile(self):
        weapons = self.snap.table("WeaponLinks")
        if "Burst spacing (s)" not in weapons[0]:
            self.skipTest("Historical snapshot")
        self.assertEqual(sum(bool(w["Projectiles"]) for w in weapons), 3207)
        self.assertEqual({w["Projectiles"] for w in weapons if w["Emission type"] == 368299},
                         {1, 2, 3, 4, 5, 6, 8})
        self.assertEqual({w["Burst spacing (s)"] for w in weapons if w["Emission type"] == 341682},
                         {0.17, 0.5})
        towers = self.snap.towers
        bomb = towers["Bomb Shooter"]["builds"]["0-0-0"]
        estimate = next(a["benchmark"] for a in bomb["attacks"] if "benchmark" in a)
        self.assertTrue(estimate["blast"])
        self.assertEqual(estimate["full"], round(22 / 1.5, 2))
        sentries = towers["Engineer Monkey"]["builds"]["4-0-0"]["attacks"]
        self.assertTrue(any("perUnit" in a for a in sentries))
        self.assertFalse(any("benchmark" in a and "perUnit" in a for a in sentries))
        for owner, code, prop in [("Wizard Monkey", "1-2-0", "Purple"),
                                  ("Mortar Monkey", "0-0-2", "Black"),
                                  ("Skywarden", "0-0-3", "Frozen")]:
            row = towers[owner]["builds"][code]
            self.assertEqual(row["base"][prop], "Review")
            self.assertEqual(row["triggered"][prop], "Pass")

    @unittest.skipUnless(shutil.which("node"), "Node required")
    def test_all_plans(self):
        script = (guide.STATIC / "planner.js").read_text(encoding="utf8") + r"""
const assert=require("node:assert/strict"), money=String;
const towers=JSON.parse(require("fs").readFileSync(0,"utf8"));
let count=0;
for(const {builds} of Object.values(towers)){
 for(const [code,b] of Object.entries(builds)){
  if(!b.effects?.length)continue;
  count++;
  for(const mode of ["base","radar","mib",...Object.keys(b.mk)]){
   const plan=(target="",budget=Infinity)=>planCrosspath(builds,code,mode,target,budget);
   const state=r=>({...r.base,...r.support[mode],...r.mk[mode]});
   assert(!plan("",0).pick);
   const {pick,alt}=plan();
   if(pick)assert(!pick.losses.length && b.options.includes(pick.build));
   if(alt)assert.notEqual(alt.lane,pick.lane);
   for(const target of Object.keys(b.base)){
    const eligible=b.effects.filter(e=>state(builds[e.build])[target]==="Pass");
    const want=state(b)[target]==="Pass"||!eligible.length?undefined:Math.min(...eligible.map(e=>e.extra));
    assert.equal(plan(target).pick?.extra,want);
   }
  }
 }
}
assert.equal(count,405);
const dart=towers["Dart Monkey"].builds;
assert.equal(planCrosspath(dart,"0-3-0","base","Camo",290).pick.build,"0-3-2");
assert(!planCrosspath(dart,"0-3-0","base","Camo",289).pick);
assert(!planCrosspath(dart,"0-3-0","radar","Camo",290).pick);
assert.equal(planCrosspath(dart,"0-3-0","radar","",500).pick.build,"2-3-0");
"""
        result = subprocess.run(["node", "-e", script], capture_output=True,
                                input=json.dumps(self.snap.towers).encode(), timeout=60)
        self.assertEqual(result.returncode, 0, result.stderr[:800])
