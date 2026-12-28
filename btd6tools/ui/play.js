// Play-time tools. All results use the same snapshot, scenario and purchase prices.
const roleFilters={any:"Any role",moab:"MOAB-focused",crowd:"Crowd damage / control",support:"Support / debuff",income:"Income"};
const rolePatterns={moab:/\b(moab|blimp|single.target|critical|sticky|boss|revolver|shredder|fighter)\b/i,
 crowd:/crowd|group|splash|cluster|area|pierce|cleanup|control|stall|slow|freeze|burn|ricochet|volley/i,
 support:/support|buff|debuff|decamo|stripping|amplification|control|stun|slow|stall|placement|relocation|synergy|knockback/i,
 income:/income|economy|bank|merchant|trade|market|discount/i};

function candidateMain(builds, build, role="any") {
 const choices=Object.entries(builds).filter(([code,r])=>r.options?.includes(build));
 const matching=choices.filter(([code,r])=>role==="any"||rolePatterns[role]?.test(r.strategy?.role||""));
 return matching.sort((a,b)=>Math.max(...b[0].split("-").map(Number))-Math.max(...a[0].split("-").map(Number)) ||
  Number(b[1].strategy?.preferred===build)-Number(a[1].strategy?.preferred===build))[0];
}

function findBuilds(towers, filters, difficulty="medium") {
 const {budget=Infinity,targets=[],scenario="base",role="any",category="any",query="",sort="price",includeConditional=false}=filters;
 const hits=[];
 for(const [owner,t] of Object.entries(towers)){
  if(category!=="any"&&t.category!==category)continue;
  if(difficulty==="chimps"&&(owner==="Banana Farm"||role==="income"))continue;
  const builds=t.builds;
  for(const [code,b] of Object.entries(builds)){
   if(code==="paragon")continue; // full sacrifice/degree costs are not available
   const cost=buildPrice(b,difficulty);
   if(!Number.isFinite(cost)||cost>budget)continue;
   const main=candidateMain(builds,code,role==="income"&&owner==="Banana Farm"?"any":role);if(!main)continue;
   const [mainCode,base]=main, strategy=base.strategy;
   if(query&&!`${owner} ${code} ${base.name} ${strategy?.role||""}`.toLowerCase().includes(query.toLowerCase().trim()))continue;
   const values=targets.map(k=>displayedDamage(b,k,scenario,difficulty));
   if(!damageScenarios(b,difficulty)[scenario]?.[1]||values.some(v=>v!=="Pass"&&!(includeConditional&&v==="Conditional")))continue;
   if(role==="any" && targets.length===0 && !Object.values(b.base).includes("Pass"))continue;
   // Most mixed builds have no separate portrait in the artwork archive.
   // Prefer exact art, then the displayed main upgrade, then the base tower.
   const portraitCode=[code,mainCode,"0-0-0"].find(c=>builds[c]?.pic);
   hits.push({owner,code,main:mainCode,name:base.name,role:strategy?.role||"Basic tower",cost,pic:builds[portraitCode]?.pic||"",portraitCode,
    conditional:values.includes("Conditional"),preferred:!!strategy&&!strategy.stale&&strategy.preferred===code,
    coverage:Object.keys(b.base).filter(k=>displayedDamage(b,k,scenario,difficulty)==="Pass").length});
  }
 }
 return hits.sort((a,b)=>Number(a.conditional)-Number(b.conditional)||
  (sort==="reviewed"?Number(b.preferred)-Number(a.preferred):sort==="coverage"?b.coverage-a.coverage:0)||a.cost-b.cost||a.owner.localeCompare(b.owner)||a.code.localeCompare(b.code));
}

function roundThreats(groups,bloons){
 const counts={}, threats={};
 for(const g of groups){
  counts[g.bloon]=(counts[g.bloon]||0)+g.count;
  const b=bloons[g.bloon]||{}, family=b.family||g.bloon, tags=b.tags||[];
  const flags=new Set(tags.filter(t=>["Camo","Fortified","Regrow","Lead","Purple","Black","White","Zebra","Ceramic","Glass"].includes(t)));
  if(tags.includes("Moabs")||["Moab","Bfb","Zomg","Ddt","Bad"].includes(family))flags.add("MOAB-class");
  if(family==="Ddt")flags.add("DDT");
  for(const key of flags)threats[key]=(threats[key]||0)+g.count;
 }
 return {counts,threats,total:Object.values(counts).reduce((a,b)=>a+b,0)};
}

function openBuild(owner,main,selected,scenario){
 tower=owner;code=main;build=selected;mode=scenario;page="Towers";render();window.scrollTo(0,0);
}

function finder(){
 const f=play.finder;
 $("main").innerHTML='<div class="bar"><h1>Tower finder</h1>'+btn("Reset filters","finder-reset")+'</div><section class="panel finder-controls"><div class="tools">'+
 '<label>Available cash <input id="findBudget" type="number" min="0" step="1" placeholder="Any" value="'+esc(f.budget)+'"></label>'+
 '<label>Role <select id="findRole">'+Object.entries(roleFilters).map(([id,n])=>option(id,n,f.role)).join("")+'</select></label>'+
 '<label>Class <select id="findCategory">'+["any","Primary","Military","Magic","Support"].map(c=>option(c,c==="any"?"All classes":c,f.category)).join("")+'</select></label>'+
 '<label>Damage scenario <select id="findScenario">'+Object.entries({base:"Ordinary attacks",radar:"Radar Scanner",mib:"MIB"}).map(([id,n])=>option(id,n,f.scenario)).join("")+'</select></label></div>'+
 '<label class="label">Required damage capabilities</label><div class="tools finder-properties">'+D.targets.map(k=>'<label><input type="checkbox" data-find-target="'+esc(k)+'" '+(f.targets.includes(k)?"checked":"")+'>'+esc(k)+'</label>').join("")+'</div>'+
 '<div class="tools"><label><input id="findConditional" type="checkbox" '+(f.includeConditional?"checked":"")+'> Include conditional matches</label><input id="findQuery" aria-label="Search matching towers" placeholder="Tower, upgrade or build" value="'+esc(f.query)+'"><label>Sort <select id="findSort">'+[["price","Lowest price"],["reviewed","Reviewed picks first"],["coverage","Most damage types"]].map(([k,n])=>option(k,n,f.sort)).join("")+'</select></label></div>'+
 '<p class="tip">Full purchase price before discounts. Each property is checked separately; use DDT for the combined DDT check. Role filters describe reviewed strategies, not measured comparative DPS. Paragons and merge/sacrifice expenses are excluded.</p></section><div id="findResults"></div>';
 const refresh=()=>{f.budget=$("findBudget").value;f.role=$("findRole").value;f.category=$("findCategory").value;f.scenario=$("findScenario").value;f.includeConditional=$("findConditional").checked;f.query=$("findQuery").value;f.sort=$("findSort").value;f.targets=[...document.querySelectorAll("[data-find-target]:checked")].map(n=>n.dataset.findTarget);f.limit=30;finderResults();persistPlay()};
 for(const id of ["findBudget","findQuery"])$(id).oninput=refresh;
 for(const id of ["findRole","findCategory","findScenario","findConditional","findSort"])$(id).onchange=refresh;
 document.querySelectorAll("[data-find-target]").forEach(n=>n.onchange=refresh);
 finderResults();
}
function finderResults(){
 const f=play.finder, hits=findBuilds(D.towers,{...f,budget:f.budget===""?Infinity:Math.max(0,Number(f.budget))},difficulty);
 $("findResults").innerHTML='<div class="bar"><h2>'+hits.length.toLocaleString()+' matching builds</h2><small>'+esc(difficulties[difficulty])+'</small></div>'+
 (hits.length?'<div class="finder-list">'+hits.slice(0,f.limit).map(h=>'<button class="find-card" data-act="found" data-val="'+esc([h.owner,h.main,h.code,f.scenario].join("|"))+'">'+img(h.pic,"find-pic",h.owner+" "+(h.portraitCode||h.code)+" portrait",h.portraitCode!==h.code?"Main upgrade / base portrait; exact crosspath artwork unavailable":"Exact build portrait")+'<div><b>'+esc(h.owner)+' <span class="mono">'+esc(h.code)+'</span></b><div>'+esc(h.name)+'</div><small>'+esc(h.role)+(h.preferred?' · Reviewed pick':'')+(h.conditional?' · Conditional':'')+'</small></div><div class="find-right"><strong class="price">'+money(h.cost)+'</strong>'+symbolsFor(D.towers[h.owner].builds[h.code],f.scenario)+'</div></button>').join("")+'</div>':'<p class="note">No matches. Increase your budget, remove a requirement or try a support scenario.</p>')+(hits.length>f.limit?btn("Show more","finder-more"):"");
}
function symbolsFor(row,scenario){return '<div class="symbols">'+props.map(k=>property(k,displayedDamage(row,k,scenario,difficulty)??"Review")).join("")+'</div>'}
function roundName(id){return id.replace(/(Fortified|Regrow|Camo)/g," $1").replace(/\b(Moab|Bfb|Zomg|Ddt|Bad)\b/g,x=>x.toUpperCase())}
function roundView(){
 const d=D.rounds||{}, sets=d.sets||{}, p=play.rounds;
 if(!Object.keys(sets).length){$("main").innerHTML='<h1>Round reference</h1><p class="note">No extracted round data in this snapshot. Refresh the game snapshot.</p>';return}
 if(!sets[p.set])p.set=sets.DefaultRoundSet?"DefaultRoundSet":Object.keys(sets)[0];
 const numbers=Object.keys(sets[p.set]).map(Number).sort((a,b)=>a-b);if(!numbers.includes(p.current))p.current=numbers.find(n=>n>=p.current)||numbers.at(-1);
 const idx=numbers.indexOf(p.current), next=numbers.slice(idx,idx+p.horizon), normal=["DefaultRoundSet","AlternateRoundSet"].includes(p.set);
 const fmtCash=n=>n==null?"—":money(Math.round(n*(difficulty==="halfCash"?.5:1)));
 const groupText=(id,n)=>'<span class="round-bloon">'+esc(roundName(id))+' <b>×'+n.toLocaleString()+'</b></span>';
 const rows=next.map(n=>{const r=sets[p.set][n],t=roundThreats(r.groups,d.bloons);return '<section class="panel round-card"><div class="bar"><div><h2>Round '+n+(n===p.current?' <small>Current</small>':'')+'</h2><small>'+t.total.toLocaleString()+' direct spawns · '+r.groups.length+' groups</small></div><strong class="price">'+fmtCash(r.cash)+'</strong></div><div class="tools round-threats">'+Object.entries(t.threats).map(([k,v])=>tag(k+' ×'+v,'threat-chip')).join("")+'</div><div class="round-bloons">'+Object.entries(t.counts).map(([k,v])=>groupText(k,v)).join("")+'</div><details><summary>Spawn groups and timing</summary><div class="scroll"><table><thead><tr><th>Bloon</th><th>Count</th><th>Start</th><th>Duration</th></tr></thead><tbody>'+[...r.groups].sort((a,b)=>a.start-b.start).map(g=>'<tr><td>'+esc(roundName(g.bloon))+'</td><td>'+g.count+'</td><td>'+g.start.toFixed(1)+'s</td><td>'+g.duration.toFixed(1)+'s</td></tr>').join("")+'</tbody></table></div></details><button data-act="round-find" data-val="'+n+'">Find counters</button></section>'}).join("");
 const otherSet=p.set==="DefaultRoundSet"?"AlternateRoundSet":"DefaultRoundSet", alternate=normal?sets[otherSet]?.[p.current]:null;
 const comparison=alternate?'<details class="panel"><summary>Compare current round with '+esc(d.labels[otherSet])+'</summary><div class="round-bloons">'+Object.entries(roundThreats(alternate.groups,d.bloons).counts).map(([k,v])=>groupText(k,v)).join("")+'</div><p>Estimated round cash: <b class="price">'+fmtCash(alternate.cash)+'</b></p></details>':"";
 const upcoming={};for(const n of next){const threats=roundThreats(sets[p.set][n].groups,d.bloons).threats;for(const k of Object.keys(threats))if(!(k in upcoming))upcoming[k]=n}
 $("main").innerHTML='<div class="bar"><h1>Round reference</h1><small>'+esc(difficulties[difficulty])+'</small></div><section class="panel"><div class="round-nav"><label>Round set <select id="roundSet">'+Object.keys(sets).sort((a,b)=>Number(!d.labels[a])-Number(!d.labels[b])||a.localeCompare(b)).map(k=>option(k,d.labels[k]||k,p.set)).join("")+'</select></label>'+btn("‹","round-step","-1")+'<label>Current round <input id="roundNumber" type="number" min="'+numbers[0]+'" max="'+numbers.at(-1)+'" value="'+p.current+'"></label>'+btn("›","round-step","1")+'<label>Look ahead <select id="roundHorizon">'+[1,5,10].map(n=>option(String(n),n===1?"This round":n+" rounds",String(p.horizon))).join("")+'</select></label></div><p class="tip">Manual round selection. Fixed extracted spawn groups, not a live game connection. Threat counts describe spawned Bloons, not all children. '+(normal?'Estimated full-pop cash includes end-of-round bonus, before other income and rounding; late-game estimates may differ.':'Cash estimates are not available for custom round sets.')+'</p></section>'+comparison+'<section class="panel"><h3>Upcoming threats</h3><div class="tools round-threats">'+Object.entries(upcoming).map(([k,n])=>btn(k+' · R'+n,"round-jump",String(n))).join("")+'</div></section><div class="round-list">'+rows+'</div>';
 $("roundSet").onchange=()=>{p.set=$("roundSet").value;roundView();persistPlay()};$("roundNumber").onchange=()=>{p.current=Number($("roundNumber").value)||numbers[0];roundView();persistPlay()};$("roundHorizon").onchange=()=>{p.horizon=Number($("roundHorizon").value);roundView();persistPlay()};
}
