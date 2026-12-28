"""The UI classifies each displayed scenario without changing raw evidence."""
import json
import os
import shutil
import subprocess
import unittest

from btd6tools import guide


@unittest.skipUnless(shutil.which("node"), "Node required")
class ScenarioTests(unittest.TestCase):
    def run_js(self, script, payload=None):
        source = (guide.STATIC / "scenarios.js").read_text(encoding="utf8")
        result = subprocess.run(["node", "-e", source + "\n" + script],
                                input=json.dumps(payload).encode(), capture_output=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr.decode(errors="replace"))

    def test_display_rules(self):
        self.run_js(r"""
const assert=require('node:assert/strict');
const row={base:{Camo:'Blocked',Lead:'Blocked',Purple:'Review',Black:'Pass'},
 support:{radar:{Camo:'Pass'},mib:{Camo:'Pass',Lead:'Pass'}},
 mk:{HotMagic:{Lead:'Pass'}},triggered:{Purple:'Pass'},conditions:['a hit'],
 capabilities:{Camo:'Supported',Lead:'Supported',Purple:'Conditional',Black:'Pass'},
 abilities:[{id:123,name:'Test',results:{Camo:'Pass'}}]};
const orig=JSON.stringify(row);
assert.equal(displayedDamage(row,'Camo'),'Blocked');
assert.equal(displayedDamage(row,'Camo','radar'),'Pass');
assert.equal(displayedDamage(row,'Lead','radar'),'Blocked');
assert.equal(displayedDamage(row,'Lead','mib'),'Pass');
assert.equal(displayedDamage(row,'Purple'),'Conditional');
assert.equal(displayedDamage(row,'Purple','mib'),'Review'); // no inferred combined trigger
assert.equal(displayedDamage(row,'Purple','triggered'),'Pass');
assert.equal(displayedDamage(row,'Lead','HotMagic'),'Pass');
assert.equal(displayedDamage(row,'Lead','HotMagic','chimps'),null);
assert.equal(displayedDamage(row,'Camo','a123'),'Pass');
assert.equal(displayedDamage(row,'Camo','a999'),null);
assert.equal(displayedDamage({...row,support:{}},'Camo','mib'),null);
assert.equal(JSON.stringify(row),orig);
const raw={Pass:10,Blocked:4,Conditional:2,Supported:3,Review:1};
assert.deepEqual(displayDamageTotals(raw),{Pass:10,Blocked:7,Conditional:2,Review:1});
assert.equal(raw.Supported,3);
""")

    @unittest.skipUnless(os.getenv("BTD6_SNAPSHOT"), "requires local snapshot")
    def test_all_builds_and_scenarios(self):
        snap = guide.Snapshot(os.environ["BTD6_SNAPSHOT"])
        # All builds, not just the 405 main-path recommendations.
        rows = [r for tower in snap.towers.values() for r in tower["builds"].values()]
        rows += [r for hero in snap.heroes.values() for r in hero["levels"].values()]
        self.run_js(r"""
const assert=require('node:assert/strict');
const rows=JSON.parse(require('fs').readFileSync(0,'utf8'));
let ordinary=0;
for(const r of rows){
 for(const [k,raw] of Object.entries(r.base)){
  const expected=r.capabilities[k]==='Conditional'?'Conditional':raw;
  assert.equal(displayedDamage(r,k),expected);
  assert.notEqual(displayedDamage(r,k),'Supported');
  for(const [id,[label,values]] of Object.entries(damageScenarios(r))){
   if(id==='base')continue;
   assert.equal(displayedDamage(r,k,id),values?.[k]??null);
  }
  ordinary++;
 }
}
assert.equal(rows.length,2102);
assert.equal(ordinary,21020);
""", rows)
