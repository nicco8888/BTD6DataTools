import json
import os
import shutil
import subprocess
import unittest

from btd6tools import guide, intelligence


class IntelligenceTests(unittest.TestCase):
    def test_profiles(self):
        profiles = intelligence.profiles()
        self.assertEqual(len(profiles), 27)
        self.assertEqual(sum(map(len, profiles.values())), 81)
        for paths in profiles.values():
            self.assertEqual(set(paths), {"1", "2", "3"})
            for row in paths.values():
                self.assertTrue(all(row.values()))


@unittest.skipUnless(os.getenv("BTD6_SNAPSHOT"), "Requires local snapshot")
class SnapshotPlanningTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.snap = guide.Snapshot(os.environ["BTD6_SNAPSHOT"])

    def test_all_strategy_entries(self):
        self.assertEqual(set(self.snap.intel), set(self.snap.towers))
        count = 0
        for owner, tower in self.snap.towers.items():
            data = self.snap.intel[owner]
            self.assertTrue(data["knowledge"], owner)
            for k in data["knowledge"]:
                self.assertTrue(k["desc"])
            for code in guide.main_codes():
                lane = str(next(i+1 for i, n in enumerate(code.split("-")) if int(n)))
                p = data[lane]
                self.assertTrue(p["placement"])
                hero = p["hero"]
                self.assertEqual(hero["desc"], self.snap.heroes[hero["id"]]["levels"][str(hero["level"])]["desc"])
                count += 1
        self.assertEqual(count, 405)

    @unittest.skipUnless(shutil.which("node"), "Node required")
    def test_all_purchase_sequences(self):
        script = "\n".join((guide.STATIC / f).read_text(encoding="utf8") for f in ("purchase.js", "intelligence.js")) + r"""
const assert=require('node:assert/strict');
const towers=JSON.parse(require('fs').readFileSync(0,'utf8'));
let count=0;
for(const [owner,t] of Object.entries(towers)){
 const b=t.builds, codes=Object.keys(b).filter(c=>c!=='paragon');
 for(const target of codes)for(const current of ['new',...codes]){
  if(!canUpgrade(b,current,target))continue;
  for(const mode of ['easy','medium','hard','impoppable','chimps','halfCash'])for(const order of ['main','cross']){
   const s=purchaseSteps(b,current,target,mode,0,order), disc=purchaseSteps(b,current,target,mode,25,order);
   assert(s&&disc,owner+' '+current+' -> '+target);
   assert.equal(s.at(-1)?.after||current,target);
   const expected=b[target].totals[mode]-(current==='new'?0:b[current].totals[mode]);
   assert.equal(s.reduce((a,x)=>a+x.cost,0),expected,owner+' '+current+' -> '+target+' '+mode);
   assert.equal(s.length,disc.length);
   for(let i=0;i<s.length;i++){assert(disc[i].cost<=s[i].cost);if(s[i].tier>=4)assert.equal(s[i].cost,disc[i].cost);}
   count++;
  }
 }
 assert.equal(purchaseSteps(b,'0-0-5','5-0-0'),null);
}
assert(count>100000);
const seq=[{cost:100},{cost:100},{cost:100}], rounds={1:{cash:100},2:{cash:100},3:{cash:100}};
assert.deepEqual(projectPurchase(seq,100,rounds,1).map(x=>x.afford),['Now',1,2]);
assert.deepEqual(projectPurchase(seq,100,rounds,1,50,'halfCash').map(x=>x.afford),['Now',1,2]);
assert.deepEqual(projectPurchase(seq,0,{1:{cash:null},2:{cash:999}},1).map(x=>x.afford),[null,null,null]);
assert.deepEqual(projectPurchase(seq,0,rounds,1,1000,'chimps').map(x=>x.afford),[1,2,3]);
const farm=towers['Banana Farm'].builds;
for(const c of ['2-0-3','0-2-3'])assert.equal(farmIncome(farm[c]).cash,400);
assert.equal(farmIncome(farm['0-0-5']).cash,5120);
assert.equal(farmIncome(farm['2-0-0'],'halfCash').cash,80);
assert.equal(farmIncome(farm['2-0-0'],'chimps').cash,0);
assert.equal(farmIncome(farm['0-3-0']).deposit,225);
assert(farmIncome(farm['0-3-0']).bank);
const wizard=towers['Wizard Monkey'].builds;
const a=abilityComparison(wizard['0-4-0'],wizard['0-4-2'])[0];
assert.equal(a.ability.cooldown,45);assert(a.base);assert.notEqual(a.ability.id,a.base.id);assert.deepEqual(a.changes,[]);
console.log(count+' legal purchase/mode/order combinations');
"""
        r = subprocess.run(["node", "-e", script], input=json.dumps(self.snap.towers).encode(), capture_output=True, timeout=120)
        self.assertEqual(r.returncode, 0, r.stderr.decode(errors="replace"))
        print(r.stdout.decode().strip())
