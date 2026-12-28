import json
import os
import shutil
import subprocess
import tempfile
import unittest

from btd6tools import desktop, guide, rounds


class PlayTests(unittest.TestCase):
    def test_round_income_and_unknown(self):
        bloons = [{"ID": "Red", "Family": "Red", "Tags": "Red", "Children": ""},
                  {"ID": "Blue", "Family": "Blue", "Tags": "Blue", "Children": "1 xRed"}]
        group = {"bloon": "Blue", "count": 10, "duration": 1, "start": 0}
        data = rounds.reference([{ "Set": "DefaultRoundSet", "Round": 1, "Groups": [group]},
                                 { "Set": "DefaultRoundSet", "Round": 51, "Groups": [group]},
                                 { "Set": "Special", "Round": 1, "Groups": [group]},
                                 { "Set": "DefaultRoundSet", "Round": 2, "Groups": [{**group, "bloon": "Missing"}]}], bloons)
        self.assertEqual(data['sets']['DefaultRoundSet']['1']['cash'], 121)
        self.assertEqual(data['sets']['DefaultRoundSet']['51']['cash'], 161)
        self.assertIsNone(data['sets']['DefaultRoundSet']['2']['cash'])
        self.assertIsNone(data['sets']['Special']['1']['cash'])

    def test_preferences_are_separate(self):
        with tempfile.TemporaryDirectory() as tmp:
            app = desktop.Workspace(tmp)
            prefs = {"compact": True, "favorites": ["Dart Monkey"], "rounds": {"current": 63}}
            app.action({"op": "preferences", "preferences": prefs})
            self.assertEqual(desktop.Workspace(tmp).payload()['preferences'], prefs)
            self.assertEqual(app.notes(), {})
            with self.assertRaises(ValueError):
                app.action({"op": "preferences", "preferences": ['bad']})


@unittest.skipUnless(os.getenv('BTD6_SNAPSHOT'), 'Requires local snapshot')
class SnapshotPlayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.snap = guide.Snapshot(os.environ['BTD6_SNAPSHOT'])

    def test_round_reference(self):
        data = self.snap.rounds
        self.assertEqual(sum(map(len, data['sets'].values())), len(self.snap.table('Rounds')))
        self.assertEqual(len(data['sets']['DefaultRoundSet']), 140)
        self.assertEqual(len(data['sets']['AlternateRoundSet']), 140)
        for n, income in [(1,121),(40,521),(63,2826)]:
            self.assertEqual(data['sets']['DefaultRoundSet'][str(n)]['cash'], income)
        self.assertEqual(round(data['sets']['DefaultRoundSet']['121']['cash']), 2966)

    @unittest.skipUnless(shutil.which('node'), 'Node required')
    def test_finder_all_modes(self):
        script = '\n'.join((guide.STATIC / f).read_text(encoding='utf8') for f in ('scenarios.js','planner.js','play.js'))+r'''
const assert=require('node:assert/strict');
const {towers,rounds}=JSON.parse(require('fs').readFileSync(0,'utf8'));
for(const difficulty of ['easy','medium','hard','impoppable','chimps','halfCash'])for(const scenario of ['base','radar','mib']){
 const filters={budget:5000,targets:['Camo','Lead'],scenario};
 const hits=findBuilds(towers,filters,difficulty);
 assert(hits.length>0);
 assert.equal(new Set(hits.map(h=>h.owner+'/'+h.code)).size,hits.length);
 for(const h of hits){const b=towers[h.owner].builds[h.code];assert(h.cost<=5000);assert.equal(h.cost,b.totals[difficulty]);assert(towers[h.owner].builds[h.main].options.includes(h.code));for(const t of filters.targets)assert.equal(displayedDamage(b,t,scenario,difficulty),'Pass');assert.notEqual(h.code,'paragon');}
 assert.equal(findBuilds(towers,{...filters,budget:0},difficulty).length,0);
}
assert(findBuilds(towers,{role:'moab',budget:5000}).length);
assert(findBuilds(towers,{role:'income',budget:5000}).length);
assert.equal(findBuilds(towers,{role:'income',budget:5000},'chimps').length,0);
const r=roundThreats(rounds.sets.DefaultRoundSet['63'].groups,rounds.bloons);
assert.equal(r.total,197);assert.equal(r.threats.Ceramic,122);assert.equal(r.threats.Lead,75);
'''
        result=subprocess.run(['node','-e',script], input=json.dumps({'towers':self.snap.towers,'rounds':self.snap.rounds}).encode(),capture_output=True,timeout=60)
        self.assertEqual(result.returncode,0,result.stderr.decode(errors='replace'))

    @unittest.skipUnless(shutil.which('node'), 'Node required')
    def test_finder_portraits(self):
        script = '\n'.join((guide.STATIC / f).read_text(encoding='utf8') for f in ('scenarios.js','planner.js','play.js'))+r'''
const assert=require('node:assert/strict');
const towers=JSON.parse(require('fs').readFileSync(0,'utf8'));
let exact=0, fallback=0;
for(const role of Object.keys(roleFilters)){
 for(const scenario of ['base','radar','mib']){
  for(const hit of findBuilds(towers,{role,scenario})){
   const b=towers[hit.owner].builds;
   assert(hit.pic,hit.owner+' '+hit.code);
   assert.equal(hit.pic,b[hit.code].pic||b[hit.main].pic||b['0-0-0'].pic);
   assert.equal(hit.pic,b[hit.portraitCode].pic);
   if(hit.portraitCode===hit.code)exact++;else fallback++;
  }
 }
}
assert(exact>0 && fallback>0);
const matches=findBuilds(towers,{targets:['Camo','Lead']},'easy');
assert(matches.length>0);
assert(matches.every(h=>h.pic));
const sniper=matches.find(h=>h.owner==='Sniper Monkey'&&h.code==='1-1-0');
assert(sniper && sniper.portraitCode===sniper.main);
const builds=towers['Sniper Monkey'].builds;
builds[sniper.main].pic='';
const withBase=findBuilds(towers,{targets:['Camo','Lead']},'easy').find(h=>h.owner==='Sniper Monkey'&&h.code==='1-1-0');
assert.equal(withBase.portraitCode,'0-0-0');
console.log(matches.length+' Camo + Lead results; '+exact+' exact and '+fallback+' fallback portrait checks');
'''
        result=subprocess.run(['node','-e',script], input=json.dumps(self.snap.towers).encode(),capture_output=True,timeout=60)
        self.assertEqual(result.returncode,0,result.stderr.decode(errors='replace'))
        print(result.stdout.decode().strip())
