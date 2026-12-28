"use strict";
const $=id=>document.getElementById(id), D=JSON.parse($("data").textContent);
$("data").remove();
const local=!D.images, ready=!!Object.keys(D.towers||{}).length;
let page=ready?"Towers":"Snapshots", tower=D.towers?.["Wizard Monkey"]?"Wizard Monkey":Object.keys(D.towers||{})[0];
let code="0-2-0", build="0-2-0", hero="Quincy", skin="Quincy", level=1, mode="base";
let galleryPage=0, jobActive=false, jobText="", jobResult=null, toastId;
let objective="", spending="", difficulty="medium";
const difficulties={easy:"Easy",medium:"Medium",hard:"Hard",impoppable:"Impoppable",chimps:"CHIMPS",halfCash:"Half Cash"};
const defaultFinder=()=>({budget:"",targets:[],role:"any",category:"any",scenario:"base",query:"",sort:"price",includeConditional:false,limit:30});
const play={compact:false,favorites:[],finder:defaultFinder(),purchase:emptyPurchase(),rounds:{set:"DefaultRoundSet",current:1,horizon:5}};
let saved={};
try{saved=local?D.preferences||{}:JSON.parse(localStorage.getItem("btd6PlayPreferences")||"{}");if(!saved.difficulty)saved.difficulty=localStorage.getItem("btd6Difficulty")}catch{}
if(!saved||typeof saved!=="object")saved={};
if(Object.hasOwn(difficulties,saved.difficulty))difficulty=saved.difficulty;
if(D.towers?.[saved.tower]){tower=saved.tower;const b=D.towers[tower].builds;code=b[saved.code]?.options?saved.code:"0-0-0";build=b[code].options.includes(saved.build)?saved.build:code;}
if(typeof saved.mode==="string")mode=saved.mode;
play.compact=saved.compact===true;
if(Array.isArray(saved.favorites))play.favorites=[...new Set(saved.favorites.filter(n=>Object.hasOwn(D.towers||{},n)))].slice(0,27);
if(saved.finder&&typeof saved.finder==="object"){
 const f=saved.finder;for(const k of ["budget","query"])if(typeof f[k]==="string")play.finder[k]=f[k].slice(0,100);
 for(const [k,values] of Object.entries({role:Object.keys(roleFilters),category:["any","Primary","Military","Magic","Support"],scenario:["base","radar","mib"],sort:["price","reviewed","coverage"]}))if(values.includes(f[k]))play.finder[k]=f[k];
 if(Array.isArray(f.targets))play.finder.targets=[...new Set(f.targets.filter(k=>D.targets?.includes(k)))];play.finder.includeConditional=f.includeConditional===true;
}
if(saved.rounds&&typeof saved.rounds==="object"){
 if(typeof saved.rounds.set==="string")play.rounds.set=saved.rounds.set;
 if(Number.isInteger(saved.rounds.current))play.rounds.current=saved.rounds.current;
 if([1,5,10].includes(saved.rounds.horizon))play.rounds.horizon=saved.rounds.horizon;
}
if(saved.purchase&&typeof saved.purchase==="object"){
 const p=saved.purchase, b=D.towers?.[p.owner]?.builds;
 if(b&&canUpgrade(b,p.current,p.target)){play.purchase.owner=p.owner;play.purchase.current=p.current;play.purchase.target=p.target}
 for(const k of ["cash","extra"])if(Number.isFinite(p[k])&&p[k]>=0)play.purchase[k]=p[k];
 if(Object.hasOwn(discountChoices,p.discount))play.purchase.discount=Number(p.discount);
 if(["main","cross"].includes(p.order))play.purchase.order=p.order;
 play.purchase.farmShowAll=p.farmShowAll===true;
}
let prefsTimer, lastPrefs="";
function persistPlay(){
 if(!ready)return;
 const prefs={...play,finder:{...play.finder,limit:30},tower,code,build,mode,difficulty};const string=JSON.stringify(prefs);if(string===lastPrefs)return;lastPrefs=string;
 try{localStorage.setItem("btd6PlayPreferences",string)}catch{}
 if(local){clearTimeout(prefsTimer);prefsTimer=setTimeout(()=>api("preferences",{preferences:prefs}).catch(()=>{}),150)}
}
const props=["Camo","Lead","Purple","Black","White"];
const esc=s=>String(s??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const difficultyPrice=(n,d)=>n==null?n:d==="medium"?n:Math.floor((n*({easy:85,hard:108,impoppable:120,chimps:108,halfCash:108}[d])+250)/500)*5;
const money=n=>n==null?"—":"$"+n.toLocaleString("en-US");
const tag=(s,cls="")=>'<span class="'+cls+'">'+esc(s)+'</span>';
const btn=(text,action,value="",cls="")=>'<button class="'+cls+'" data-act="'+action+'" data-val="'+esc(value)+'">'+esc(text)+'</button>';
const option=(value,label,current)=>'<option value="'+esc(value)+'" '+(value===current?"selected":"")+'>'+esc(label)+'</option>';
const img=(p,cls="",alt="",title="")=>p?'<img draggable="false" class="'+cls+'" alt="'+esc(alt)+'"'+(title?' title="'+esc(title)+'"':"")+' src="'+esc(local?"img/"+p:D.images[p])+'">':'<span class="placeholder '+cls+'">◇</span>';
const metric=(title,value,cls="")=>'<div class="metric"><small>'+esc(title)+'</small><strong class="'+cls+'">'+esc(value)+'</strong></div>';
const legend='<div class="legend">'+["Pass","Blocked","Conditional","Review"].map(k=>tag(k,k)).join("")+'</div>';
const date=s=>new Date(s).toLocaleString(undefined,{dateStyle:"medium",timeStyle:"short"});
const modal=$("modal");
function toast(text){clearTimeout(toastId);$("toast").textContent=text;toastId=setTimeout(()=>$("toast").textContent="",5000)}
function show(title,body){
 modal.innerHTML='<div class="bar"><h2>'+esc(title)+'</h2>'+btn("Close","close")+'</div>'+body;
 if(!modal.open)modal.showModal();
}
async function api(op,fields={}){
 const res=await fetch("action",{method:"POST",headers:{"Content-Type":"application/json","X-BTD6":"1"},body:JSON.stringify({op,id:D.selected,...fields})});
 const reply=await res.json();if(!res.ok)throw Error(reply.error||"Request failed");return reply;
}
function header(){
 const tabs=[...(ready?["Towers","Finder","Rounds","Plan","Heroes"]:[]),...(local?[...(ready?["Artwork","Review"]:[]),"Snapshots"]:[])];
 $("tabs").innerHTML=tabs.map(t=>btn(t,"page",t,t===page?"active":"")).join("");
 $("difficultyControl").hidden=!ready;
 $("difficulty").innerHTML=Object.entries(difficulties).map(([k,v])=>option(k,v,difficulty)).join("");
 $("difficulty").onchange=()=>{difficulty=$("difficulty").value;try{localStorage.setItem("btd6Difficulty",difficulty)}catch{}; if(page==="Towers"||page==="Heroes")detail();else if(page==="Finder")finder();else if(page==="Rounds")roundView();else if(page==="Plan")purchaseView();persistPlay()};
 document.body.classList.toggle("compact",play.compact);
 $("playControls").hidden=!ready;$("playControls").innerHTML=btn(play.compact?"Full layout":"Compact","compact")+btn("Keys","shortcuts");
 $("version").textContent=(local?"Local":"Offline")+"  /  "+(D.meta?.installation?.steamBuild?"Build "+D.meta.installation.steamBuild:"Field Guide");
}
function render(){
 header();
 if(page==="Towers"||page==="Heroes"){
  $("workspace").innerHTML='<aside><input id="search" placeholder="Search '+page.toLowerCase()+'…" aria-label="Search"><div id="names"></div></aside><main id="main"></main>';
  $("search").oninput=names;
  $("search").onkeydown=ev=>{
   if(ev.key==="Escape"){ev.preventDefault();$("search").blur();return}
   if(ev.key==="Enter"||ev.key==="ArrowDown"){const first=document.querySelector('#names [data-act="owner"]');if(first){ev.preventDefault();if(ev.key==="Enter")first.click();else first.focus()}}
  };names();detail();
  const selected=document.querySelector("#names .chosen");
  if(selected)selected.scrollIntoView({block:"nearest",inline:"nearest"});
 }else{
  $("workspace").innerHTML='<div class="wide" id="main"></div>';
  if(page==="Finder")finder();else if(page==="Rounds")roundView();else if(page==="Plan")purchaseView();else if(page==="Artwork")gallery();else if(page==="Review")review();else snapshots();
 }
}
function heroPic(name,variant,lvl){
 const stages=D.heroes[name].skins[variant]?.stages||[];
 return stages.filter(s=>s.level<=lvl).at(-1)?.pic;
}
function names(){
 const towers=page==="Towers", q=$("search").value.trim().toLowerCase();
 const groups=towers?["Favorites","Primary","Military","Magic","Support"]:["Heroes"];
 $("names").innerHTML=groups.map(group=>{
  const items=Object.entries(towers?D.towers:D.heroes).filter(([k,r])=>(!towers||(group==="Favorites"?play.favorites.includes(k):r.category===group))&&k.toLowerCase().includes(q));
  if(!items.length)return "";
  return '<div class="group">'+esc(group)+'</div>'+items.map(([name,r])=>'<button data-act="owner" data-val="'+esc(name)+'" class="'+(name===(towers?tower:hero)?"chosen":"")+'">'+img(towers?r.builds["0-0-0"].pic:heroPic(name,name,1))+esc(name)+'</button>').join("");
 }).join("")||'<p class="tip">No matches</p>';
}
function property(k,state){
 const icon=k==="Frozen"?'<span class="orb" style="color:#9fe2ff;font-size:21px">❄</span>':img(D.icons[k],"orb",k+" "+state);
 return '<span class="property '+state+'" title="'+k+' · '+state+'">'+icon+'</span>';
}
function capabilityFor(row,k){return displayedDamage(row,k,mode,difficulty)}
function symbols(row){
 const values=props.map(k=>capabilityFor(row,k));
 if(values.every(v=>v===null))return '<div class="symbols scenario-unavailable" title="Selected scenario is not modeled for this build">Not modeled</div>';
 return '<div class="symbols">'+props.map((k,i)=>property(k,values[i]??"Review")).join("")+'</div>';
}
function scenarioControl(r){
 const modes=scenarios(r);
 return '<label class="scenario-control">Damage scenario <select id="mode" aria-label="Damage scenario">'+Object.entries(modes).map(([id,[name]])=>option(id,name,mode)).join("")+'</select></label>';
}
function node(k,cls=""){
 const r=D.towers[tower].builds[k];
 if(!r)return "";
 const base=k==="0-0-0",end=k==="paragon";
 const active=k===code?D.towers[tower].builds[build]:r;
 const label=base?"Base":end?"Paragon":k===code?build:k;
 return '<button title="'+esc(r.name+" · "+money(r.prices?.[difficulty]??r.cost))+'" data-act="tier" data-val="'+k+'" class="node '+cls+(k===code?" selected":"")+'">'+
 '<span class="code">'+label+'</span>'+img(r.pic,"pic")+'<span class="nodename">'+esc(r.name)+'</span>'+symbols(active)+'</button>';
}
function detail(){
 const showAutomatic=$("automatic")?.open;
 if(page==="Heroes")return heroDetail();
 const t=D.towers[tower], b=t.builds, primary=b[code], r=b[build], paragon=b.paragon;
 if(!scenarios(r)[mode])mode="base";
 const key=tower+"/"+code, note=D.notes[key]||{};
 const old=document.querySelector("#treeScroll")?.scrollLeft||0;
 const selectedCost=buildPrice(r,difficulty);
 $("main").innerHTML='<div class="bar"><div><div class="eyebrow">'+esc(t.category)+' · Tower guide</div><h1>'+esc(tower)+'</h1></div>'+
 '<div class="tools">'+scenarioControl(r)+legend+btn(play.favorites.includes(tower)?"★ Pinned":"☆ Pin","favorite",tower)+btn("Reset","reset")+'</div></div>'+
 '<div class="scroll" id="treeScroll"><div class="tree '+(paragon?"":"noend")+'">'+node("0-0-0","anchor")+
 D.codes.map((k,i)=>node(k,!paragon&&i%5===4?"stop":"")).join("")+node("paragon","anchor end")+'</div></div>'+
 '<div class="key">'+props.map(k=>'<span>'+img(D.icons[k],"orb")+k+'</span>').join("")+'<small>'+esc(scenarios(r)[mode][0])+' &middot; Red slash = blocked &middot; Orange = conditional &middot; Gold = review</small></div>'+
 '<div class="columns"><section class="panel"><div class="bar"><div><div class="eyebrow">Selected build</div><h2>'+esc(primary.name)+'</h2></div>'+tag(build,'badge mono')+'</div>'+
 '<div class="row">'+tag(money(selectedCost),'price')+tag(code==="paragon"?"upgrade only":"estimated total","muted")+tag("Range "+(r.range??"-"),"chip")+(code!=="paragon"?btn("Plan purchase","plan-selected",build):"")+'</div>'+
 '<p class="subtitle">'+esc(primary.desc)+'</p>'+
 (primary.options.length>1?'<div class="label">Crosspath</div><div class="tools">'+primary.options.map(k=>btn(k+(note.ideal===k?" ★":""),"cross",k,"mono "+(k===build?"selected":""))).join("")+'</div>':"")+
 (play.compact?'<details class="compact-details"><summary>Upgrade details and mechanics notes</summary>'+crossDetails(primary,r)+r.notes.map(n=>'<div class="note">'+esc(n)+'</div>').join("")+'</details>':crossDetails(primary,r)+r.notes.map(n=>'<div class="note">'+esc(n)+'</div>').join(""))+
 (D.codes.includes(code)?'<div class="bar" style="margin-top:16px"><h3>'+(note.ideal||note.why||note.alternate?"Crosspath notes":"Choose by goal")+'</h3>'+(local?btn("Edit notes","edit"):"")+'</div>'+
 (note.signature&&note.signature!==primary.signature?'<p class="Review">Stats changed since you saved this note. Check the recommendation.</p>':"")+
 (note.ideal?'<b>Preferred '+esc(note.ideal)+'</b>':"")+(note.why?'<p class="note">'+esc(note.why)+'</p>':"")+
 (note.alternate?'<p class="note">Alternative · '+esc(note.alternate)+'</p>':"")+
 suggestions(primary,!!note.ideal):"")+
 '</section><div class="analysis">'+results(r)+intelPanel(tower,code,build)+(play.compact?'<details class="panel"><summary>Detailed attack stats</summary>'+attackPanel(r)+'</details>':attackPanel(r))+'</div></div>';
 $("treeScroll").scrollLeft=old;
 persistPlay();
 bindMode();
 if(showAutomatic&&$("automatic"))$("automatic").open=true;
 if($("objective"))$("objective").onchange=ev=>{objective=ev.target.value;detail()};
 if($("budget"))$("budget").onchange=ev=>{
  spending=ev.target.value===""?"":String(Math.max(0,Math.floor(Number(ev.target.value))));
  detail();
 };
 if($("goal"))$("goal").onchange=ev=>{
  const choice=currentPlan(primary).choices[ev.target.value];
  if(!choice)return;
  build=choice.build;detail();
  const parent=$("goal").closest("details");
  for(let node=parent;node;node=node.parentElement.closest("details"))node.open=true;
  $("goal").value=ev.target.value;
  $("goalReason").textContent=choice.reason;
  $("goal").focus({preventScroll:true});
  document.querySelector(".columns").scrollIntoView({block:"start"});
 };
}
function currentPlan(primary){
 const context=mode in primary.support||mode in primary.mk?mode:"base";
 return planCrosspath(D.towers[tower].builds,code,context,objective,spending===""?Infinity:Number(spending),difficulty);
}
function suggestions(primary,manual){
 const {pick,alt,skip,choices,conditional,supported,curated}=currentPlan(primary);
 const review=primary.strategy;
 const scenario=scenarios(primary)[mode]?.[0];
 const context=mode in primary.support||mode in primary.mk?scenario:"Ordinary attacks";
 const card=(label,r)=>r?'<div class="pick">'+btn(r.build,"cross",r.build,"mono "+(build===r.build?"selected":""))+
  '<div><b>'+label+' · +'+money(r.extra)+'</b><div>'+esc(r.reason)+'</div>'+
  (r.extraTip&&!objective?'<div>'+esc(r.extraTip)+'</div>':"")+
  (r.losses.length?'<div class="Review">Loses coverage for '+esc(r.losses.join(", "))+'</div>':"")+
  (r.review?'<small>Limited confidence · check attack conditions</small>':"")+'</div></div>':"";
 const strategyNote=review?'<div class="note"><b>'+esc(review.role)+'</b> &middot; '+(review.stale?'Balance review needed; current stats differ from the reviewed snapshot.':'Individually reviewed against the local model (not playtested)')+'<br>Preferred '+btn(review.preferred,'cross',review.preferred,'mono')+': '+esc(review.why)+'<br>Alternative '+btn(review.alternative,'cross',review.alternative,'mono')+': '+esc(review.alternateWhy)+'</div>':"";
 const modeNote=difficulty==="chimps"?'<p class="Review">CHIMPS: no extra income, Monkey Knowledge or selling. Income-only recommendations do not apply.</p>':difficulty==="halfCash"?'<p class="tip">Half Cash uses Hard prices. See Plan for estimated reduced income.</p>':"";
 const advice=strategyNote+modeNote+'<div class="tools"><label>Priority <select id="objective">'+option("","General use",objective)+
  D.targets.map(k=>option(k,"Cheapest "+k+" damage",objective)).join("")+'</select></label>'+
  '<label>Extra budget <input id="budget" type="number" min="0" step="1" placeholder="Any" style="width:7em" value="'+esc(spending)+'"></label></div>'+
  '<p class="tip">Using '+esc(context)+'. Prices use the selected difficulty before discounts. Reviewed general picks consider role, placement and utility; property goals use modeled checks.</p>'+
  (pick?card(objective?"Lowest cost":curated?"Reviewed pick":"Model pick",pick):'<b>Save your cash</b>')+card("Other path",alt)+
  (skip?'<p class="note">'+esc(skip)+'</p>':"")+card("Conditional option",conditional)+card("With support",supported);
 const rows=primary.effects.map(e=>{
  const picks=choices.filter(c=>c.build===e.build);
  if(!picks.length)return "";
  const confidence=picks.some(c=>c.confidence==="Limited")?"Limited":"Moderate";
  return '<div class="pick">'+btn(e.build,"cross",e.build,"mono "+(build===e.build?"selected":""))+
   '<div><b>+'+money(crossPrice(D.towers[tower].builds,code,e.build,difficulty))+'</b> <small> · '+confidence+' confidence</small>'+
   picks.map(c=>'<div>'+(c.basis?'<strong>'+esc(c.basis)+'</strong> · ':"")+esc(c.reason)+'</div>').join("")+'</div></div>';
 }).join("");
 const select='<select id="goal" aria-label="Find a crosspath by goal"><option value="">Find a crosspath by goal…</option>'+
  choices.map((c,i)=>option(String(i),c.goal+" · "+c.build)).join("")+'</select><p class="subtitle" id="goalReason"></p>';
 const content=advice+(choices.length?'<details><summary>All upgrade goals · any budget</summary>'+select+'<p class="tip">Price-sensitive goals use the selected difficulty; income estimates exclude mode income modifiers. Named tips cover situational effects.</p>'+rows+'</details>':"");
 return manual?'<details id="automatic"><summary>View automatic suggestions</summary>'+content+'</details>':content;
}
function statValue(k,v){
 if(["Radar Scanner","MIB","Grow Blocker","Full bank alert","Automatic withdrawal"].includes(k))return v?"Yes":"No";
 if(["Batch income per round","Cash per batch","Deposits before interest","Bank capacity","Fixed round income","Combined round income"].includes(k))return money(v);
 return String(v);
}
function attackPanel(r){
 const units=(r.units||[]).map(u=>tag(u.name+(u.scope==="Ability"?" · Ability":""),"chip")).join("");
 const sources=units?'<div class="label">Linked units</div><div class="tools">'+units+'</div>':"";
 if(!r.attacks.length)return '<section class="panel"><h3>Attack stats</h3>'+sources+'<p class="tip">No linked positive damage. Support or indirect effects may still apply.</p></section>';
 const rows=r.attacks.map(a=>Object.entries(a.stats).map(([k,v])=>'<tr title="'+esc(a.path)+'"><td>'+esc(a.name)+(a.ability?' · Ability':'')+'</td><td>'+esc(k)+'</td><td>'+esc(statValue(k,v))+'</td></tr>').join("")).join("");
 const b=r.attacks.find(a=>a.benchmark)?.benchmark;
 const unitsDps=r.attacks.filter(a=>a.perUnit).map(a=>'<p>'+esc(a.name)+' · '+a.perUnit.single+' damage/s per projectile, up to '+a.perUnit.full+' at full pierce'+(a.perUnit.blast?' on blast contact':'')+'.</p>').join("");
 const perUnit=unitsDps?'<details><summary>Per deployed sentry</summary>'+unitsDps+'<p class="tip">One active unit firing continuously. Deployment time, unit count and expiration are excluded.</p></details>':"";
 const estimate=b?'<details><summary>Main attack estimates</summary>'+(b.blast?'<p>Assumes one primary blast per shot. Excludes fragments and later ticks.</p>':'')+'<p>One projectile hitting once per interval gives <b>'+b.single+'</b> damage/s, or <b>'+b.full+'</b> at full pierce.</p>'+(b.volley!=null?'<p>If every projectile connects, the volley gives <b>'+b.volley+'</b> damage/s at one hit each or <b>'+b.capacity+'</b> at full pierce.</p>':'<p>Volley count unavailable for this emission.</p>')+'<p class="tip">Assumes continuous fire with no misses, buffs or bonus damage. Spread and target spacing affect actual damage.</p></details>':"";
 const tip=tower==="Banana Farm"?"Base production assumes full collection. Deposits exclude interest, capacity limits and rounding.":tower==="Monkey Village"?"Buffs apply to eligible nearby towers. Active abilities and other Villages can change the result.":"Each weapon, ability and triggered effect has its own conditions. Bonus fields apply only to matching targets. These raw fields are independent of the damage scenario.";
 return '<section class="panel"><div class="bar"><h3>Build stats</h3>'+tag(build,"mono badge")+'</div>'+sources+'<div class="scroll"><table><thead><tr><th>Source</th><th>Stat</th><th>Value</th></tr></thead><tbody>'+rows+'</tbody></table></div><p class="tip">'+tip+'</p>'+estimate+perUnit+'</section>';
}
function crossDetails(primary,r){
 if(code===build)return "";
 const digits=build.split("-"), i=digits.findIndex((v,j)=>v!=="0"&&code.split("-")[j]==="0");
 const picks=Array.from({length:Number(digits[i])},(_,tier)=>{
  const extra=digits.map((_,j)=>i===j?tier+1:0).join("-");
  return D.towers[tower].builds[extra];
 });
 const e=primary.effects.find(e=>e.build===build);
 const changes=e.changes.map(c=>(c.ability?"Ability · ":"")+c.attack+" · "+c.stat+" "+statValue(c.stat,c.from)+" → "+statValue(c.stat,c.to)+
   (c.ratePercent!=null?" ("+(c.ratePercent>0?"+":"")+c.ratePercent+"% firing rate)":""));
 if(e.range&&!e.changes.some(c=>c.stat==="Aura radius"))changes.unshift("Range "+primary.range+" → "+r.range);
 const before=scenarios(primary)[mode]?.[1],after=scenarios(r)[mode]?.[1];
 if(before&&after){
  for(const k of D.targets){
   const a=capabilityFor(primary,k),b=capabilityFor(r,k);
   if(a!==b)changes.push(k+" "+a+" → "+b);
  }
 }else changes.push("Selected damage scenario is not modeled for both builds.");
 if(e.unmatched)changes.push("Some attack paths changed or could not be paired. Check attack stats.");
 return '<div class="note"><b>'+picks.map(p=>esc(p.name)).join(" + ")+' · +'+money(crossPrice(D.towers[tower].builds,code,e.build,difficulty))+'</b><br>'+picks.map(p=>esc(p.desc)).join("<br>")+'</div>'+
 '<p class="label">Changes from '+esc(code)+'</p>'+(changes.length?'<ul class="changes">'+changes.map(c=>'<li>'+esc(c)+'</li>').join("")+'</ul>':'<p class="tip">No measured difference in the tracked fields. Additional effects may apply.</p>');
}
function scenarios(r){return damageScenarios(r,difficulty)}
function results(r){
 const modes=scenarios(r);if(!modes[mode])mode="base";
 const [name,values]=modes[mode];
 return '<section class="panel"><div class="bar"><h3>Damage checks</h3>'+tag(name,"chip")+'</div>'+
 (mode==="triggered"?'<p class="note">Assumes '+esc(r.conditions.join(" and "))+'.</p>':"")+
 (r.income?'<p class="price">'+money(r.income)+' base income per round</p>':"")+
 (page==="Heroes"?r.notes.map(n=>'<div class="note">'+esc(n)+'</div>').join(""):"")+
 (values?'<div class="targets">'+D.targets.map(k=>{
 const state=capabilityFor(r,k)??"Review",icon=property(k,state);
 return '<button class="target" data-act="explain" data-val="'+k+'">'+icon+esc(k)+tag(state,state)+'</button>';
 }).join("")+'</div><p class="tip">Conditional requires the stated effect. Review means insufficient evidence. '+(local?"Select a property to inspect attacks or log a playtest.":"Predictions are not confirmed playtests.")+'</p>':'<p class="note">This scenario is not modeled for this build. Select Ordinary attacks to see its independent damage checks.</p>')+'</section>';
}
function bindMode(){$("mode").onchange=()=>{mode=$("mode").value;detail()}}
function heroDetail(){
 const h=D.heroes[hero], r=h.levels[level], info=h.skins[skin], pic=heroPic(hero,skin,level);
 if(!scenarios(r)[mode])mode="base";
 $("main").innerHTML='<div class="bar"><div><div class="eyebrow">Hero progression</div><h1>'+esc(hero)+'</h1></div><div class="tools">'+scenarioControl(r)+'<select id="skin" aria-label="Skin">'+Object.entries(h.skins).map(([k,s])=>option(k,s.name,skin)).join("")+'</select></div></div>'+
 '<section class="panel hero">'+img(pic)+'<div><div class="bar"><h2>Level '+level+'</h2>'+tag(money(level===1?difficultyPrice(r.cost,difficulty):difficultyPrice(h.levels[1].cost,difficulty))+" base", "price")+tag("Range "+r.range,"chip")+'</div><p class="subtitle">'+esc(r.desc)+'</p><div class="levels">'+Object.keys(h.levels).map(k=>btn(k,"level",k,k==level?"selected":"")).join("")+'</div><div class="label">Portrait changes</div><div class="tools">'+(info?.stages||[]).map(s=>btn("Lv "+s.level,"level",s.level,s.pic===pic?"selected":"")).join("")+'</div></div></section>'+results(r);
 persistPlay();$("skin").onchange=()=>{skin=$("skin").value;heroDetail()};bindMode();
}
function edit(){
 const n=D.notes[tower+"/"+code]||{},opts=D.towers[tower].builds[code].options;
 show(tower+" · "+code,'<label class="label" for="ideal">Preferred build</label><select id="ideal">'+option("","Undecided",n.ideal)+opts.map(k=>option(k,k,n.ideal)).join("")+'</select>'+
 '<label class="label" for="why">Why choose it?</label><textarea id="why" maxlength="3000" rows="4">'+esc(n.why)+'</textarea><label class="label" for="alternate">Situational alternatives</label><textarea id="alternate" rows="3" maxlength="3000">'+esc(n.alternate)+'</textarea><p class="subtitle">Saved outside your snapshots. Included in offline guides you export.</p>'+btn("Save notes","save","","primary"));
}
function query(target){
 const isTower=page==="Towers", r=isTower?D.towers[tower].builds[build]:D.heroes[hero].levels[level];
 const [scenario,values,options]=scenarios(r)[mode];
 if(!values||!options)throw Error("This scenario is not modeled for this build.");
 return {req:{owner:isTower?tower:hero,build:isTower?build:String(level),target,options},scenario,result:values[target]};
}
function verificationTip(req,paths){
 const reasons=new Set(paths.filter(p=>p.result==="Review").flatMap(p=>p.review));
 const tips=[];
 if(reasons.has("secondary projectile"))tips.push("Check the target alone, then beside an eligible trigger Bloon. Watch which layer takes the secondary hit.");
 if(reasons.has("dependent periodic damage"))tips.push("Separate impact damage from later ticks. Give the effect time to expire.");
 if(reasons.has("unresolved target or collision filter"))tips.push("Start with a fresh, isolated target in range and a clear line of sight. Check targeting separately from collision.");
 if(req.target==="Camo"||req.target==="DDT")tips.push("Compare native detection with Radar Scanner. Log the two scenarios separately.");
 if(req.owner==="Beast Handler")tips.push("Check each beast separately at the same merge power and placement.");
 if(req.owner==="Monkey Sub")tips.push("Test surfaced and submerged attacks separately.");
 return '<div class="note">'+esc(tips.join(" ")||"Observe the exact layer with no other towers dealing damage.")+'</div>';
}
async function explain(target){
 const {req,scenario,result}=query(target);
 const r=page==="Towers"?D.towers[tower].builds[build]:D.heroes[hero].levels[level];
 const status=capabilityFor(r,target)??"Review";
 let body='<p class="subtitle">'+esc(req.owner+" · "+req.build+" · "+scenario)+'</p>';
 if(status==="Conditional")body+='<div class="note Conditional"><b>Required condition</b><p>'+esc((r.targetConditions?.[target]||r.conditions).join(" or "))+'.</p></div>';
 if(mode==="base" && status==="Blocked"){
  const buffs=Object.entries({...r.support,...(difficulty==="chimps"?{}:r.mk)}).filter(([k,d])=>d[target]==="Pass").map(([k])=>({radar:"Radar Scanner",mib:"MIB"}[k]||k));
  if(buffs.length)body+='<div class="note"><b>Available buffs to evaluate separately</b><p>'+esc(buffs.join(", "))+'</p></div>';
 }
 const refs=[...(r.references||[]),...(status==="Review"?(r.reviewReferences||[]):[])];
 if(refs.length)body+='<details class="panel"><summary>Build evidence and references</summary>'+refs.map(e=>'<p><a href="'+esc(e.url)+'" target="_blank" rel="noopener noreferrer">'+esc(e.title)+'</a> · '+esc(e.claim)+'<br><small>'+esc(e.version)+' · '+esc(e.confidence)+'</small></p>').join("")+'</details>';
 if(local){
  const detail=await api("explain",req);
  body+=detail.notes.map(n=>'<p class="note">'+esc(n)+'</p>').join("");
  if(status==="Review")body+=verificationTip(req,detail.paths);
  body+=detail.paths.map(p=>'<div class="panel"><div class="bar"><b>'+esc(p.attack.replace(/^Attack(AirUnit)?Model_/,"").replaceAll("_"," ")||"Indirect effect")+'</b>'+tag(p.result,p.result)+'</div><small>Effect '+p.effect+' · Mask '+p.mask+' · '+esc(p.reason)+'</small><p class="tip">'+esc((p.assumptions||[]).join(" · "))+'</p></div>').join("")||'<p>No positive damage path found for this scenario.</p>';
  body+='<h3>Record an in-game observation</h3><p class="subtitle">Only record damage you observed on this layer with these exact settings.</p><div class="tools">'+btn("Damage observed","trial",target+"|yes")+btn("No damage","trial",target+"|no")+'</div>';
 }else body+=esc({Pass:"This build passes the modeled checks under the stated conditions.",Blocked:"No eligible damage in this scenario.",Conditional:"The documented condition clears the modeled checks; triggering it remains necessary.",Review:"A required interaction or damage path needs verification."}[status]);
 show(target+" · "+status,body);
}

function gallery(){
 const groups=[...new Set(D.gallery.map(r=>r[1]))].sort();
 $("main").innerHTML='<div class="bar"><h1>Artwork</h1><div class="tools"><input id="filter" aria-label="Search artwork" placeholder="Search artwork…"><select id="category" aria-label="Collection"><option value="">All collections</option>'+groups.map(g=>option(g,g)).join("")+'</select></div></div><div id="gallery"></div>';
 $("filter").oninput=$("category").onchange=()=>{galleryPage=0;tiles()};galleryPage=0;tiles();
}
function tiles(){
 const term=$("filter").value.toLowerCase().replace(/[^a-z0-9]/g,""),g=$("category").value;
 const items=D.gallery.filter(r=>(!g||r[1]===g)&&r.join("").toLowerCase().replace(/[^a-z0-9]/g,"").includes(term));
 const n=42,from=galleryPage*n;
 $("gallery").innerHTML='<div class="bar"><span class="muted">'+items.length+' images · Page '+(galleryPage+1)+' of '+Math.max(1,Math.ceil(items.length/n))+'</span><div class="tools">'+(from?btn("Previous","tiles","-1"):"")+(from+n<items.length?btn("Next","tiles","1"):"")+'</div></div><div class="cards">'+items.slice(from,from+n).map(([p,g,name])=>'<button class="tile" data-act="image" data-val="'+esc(p)+'">'+img(p)+esc(name)+'</button>').join("")+'</div>';
}
function changedNotes(){
 const changed=[], stale=[];
 for(const [name,t] of Object.entries(D.towers)){
  for(const k of D.codes){
   const n=D.notes[name+"/"+k];
   if(t.builds[k]?.strategy?.stale)stale.push(btn(name+" / "+k,"revisit",name+"|"+k));
   if(n?.signature&&n.signature!==t.builds[k].signature)changed.push(btn(name+" · "+k,"revisit",name+"|"+k));
  }
 }
 return (stale.length?'<section class="panel"><h3>Editorial recommendations needing review ('+stale.length+')</h3><p class="tip">Local evidence changed. The planner uses measured fallback picks until the editorial review is updated.</p><div class="tools">'+stale.join("")+'</div></section>':"")+(changed.length?'<section class="panel"><h3>Saved crosspaths with changed stats</h3><p class="tip">Review the changes and save your notes again to confirm them for this snapshot.</p><div class="tools">'+changed.join("")+'</div></section>':"");
}
async function review(){
 $("main").innerHTML='<h1>Review queue</h1><div id="report"></div><div class="bar"><select id="target" aria-label="Property">'+option("","All properties")+D.targets.map(k=>option(k,k)).join("")+'</select><select id="scope" aria-label="Owner">'+option("","All towers and heroes")+[...Object.keys(D.towers),...Object.keys(D.heroes)].map(k=>option(k,k)).join("")+'</select><label><input type="checkbox" id="untested"> Hide observed builds</label></div><div id="queue">Grouping checks…</div>';
 $("main").insertAdjacentHTML("afterbegin",changedNotes());
 const report=$("report");
 try{
 const a=await api("audit");if($("report")!==report)return;
 $("target").onchange=$("scope").onchange=$("untested").onchange=()=>queue(a);
 queue(a);
 $("report").innerHTML='<div class="metrics">'+Object.entries(displayDamageTotals(a.capabilityTotals||a.baseTotals)).map(([k,v])=>metric(k,v.toLocaleString(),k)).join("")+metric("Observations",a.trials.length)+metric("Conflicts",a.trials.filter(t=>t.status==="Conflict").length)+'</div>'+
 '<details class="panel"><summary>Review reasons and trial results</summary><p class="tip">'+esc(a.reviewCounting)+'</p>'+Object.entries(a.reviewReasons).map(([k,v])=>'<p>'+v+' · '+esc(k)+'</p>').join("")+'<pre>'+esc(JSON.stringify(a.trials,null,2))+'</pre></details>';
 }catch(e){toast(e.message)}
}
function queue(a){
 const target=$("target").value,scope=$("scope").value,hide=$("untested").checked;
 const observed=new Set(a.trials.filter(t=>!Object.keys(t.options||{}).length).map(t=>[t.owner,t.build,t.target].join("|")));
 let count=0;
 const groups=(a.unresolvedGroups||a.reviewGroups).filter(g=>(!scope||scope===g.owner)&&(!target||target===g.target)).map(g=>{
  const items=g.builds.map(k=>{
   const id=[g.owner,k,g.target].join("|"),seen=observed.has(id);
   if(hide&&seen)return "";
   count++;
   return btn(k+(seen?" · observed":""),"inspect",id,"mono");
  }).join("");
  if(!items)return "";
  const attacks=g.attacks.map(n=>n.replace(/^Attack(AirUnit)?Model_/,"").replaceAll("_"," ").trim()).join(", ");
  return '<section class="panel"><h3>'+esc(g.owner+" · "+g.target)+'</h3><p class="tip">'+esc([attacks,...g.reasons].filter(Boolean).join(" · "))+'</p><div class="tools">'+items+'</div></section>';
 }).filter(Boolean);
 $("queue").innerHTML='<p class="subtitle">'+count+' unresolved checks in '+groups.length+' groups with shared evidence. Each observation applies only to the selected build and conditions.</p>'+groups.join("");
}
function snapshots(){
 $("main").innerHTML='<div class="bar"><h1>Snapshots</h1><div class="tools">'+btn("Check Steam","job","check")+btn("Refresh if changed","job","update")+btn("New build","job","build","primary")+'</div></div><p class="subtitle">'+esc(D.root)+'</p>'+
 '<div class="panel"><h3>Active snapshot</h3><p class="subtitle">'+esc(D.selected||"None selected")+'</p><div class="tools">'+(D.selected?btn("Verify files","job","verify"):"")+(ready?btn("Export offline guide","job","guide","primary")+btn("Export data ZIP","job","zip"):"")+'</div><p class="tip">Steam checks use the latest direct Steam snapshot. Exports use the active snapshot and save alongside it. The offline guide includes your crosspath notes.</p></div>'+
 '<div id="job"></div><div class="panel scroll"><table><thead><tr><th>Created</th><th>Steam build</th><th>Status</th><th>WebPs</th><th>Actions</th></tr></thead><tbody>'+
 D.folders.map(f=>'<tr><td>'+esc(date(f.created))+'<br><small>'+esc(f.label||f.id)+'</small></td><td>'+esc(f.build||"—")+'</td><td>'+esc(f.status)+'</td><td>'+f.images+'</td><td><div class="tools">'+(f.id===D.selected?tag("Active","Pass"):btn("Open","select",f.id)+(D.selected?btn("Compare to active","compare",f.id):""))+'</div></td></tr>').join("")+'</tbody></table></div>'+
 (!ready?'<div class="note">'+esc(D.status)+'</div>':"")+(D.error?'<p>'+esc(D.error)+'</p>':"");
 jobView();
}
function jobView(){
 if(!$("job"))return;
 $("job").innerHTML=jobText?'<div class="panel"><h3>'+esc(jobText)+'</h3>'+(jobResult&&Object.keys(jobResult).length?'<pre>'+esc(JSON.stringify(jobResult,null,2))+'</pre>':"")+'</div>':"";
 document.querySelectorAll('[data-act="job"],[data-act="compare"],[data-act="select"]').forEach(b=>b.disabled=jobActive);
}
async function poll(watching=false){
 try{
 const r=await (await fetch("job")).json();
 jobActive=r.busy;jobText=r.message;jobResult=r.result;jobView();
 if(r.busy)setTimeout(()=>poll(true),1100);
 else if(watching&&r.reload&&D.selected!==r.result.snapshot.split(/[\\/]/).at(-1))location.reload();
 else if(r.message&&page!=="Snapshots")toast(r.message);
 }catch(e){toast("Connection lost. Reopen the desktop app.")}
}
function pickOwner(n){
 if(!["radar","mib"].includes(mode))mode="base";
 if(D.towers[n]){tower=n;code=build="0-0-0";page="Towers"}
 else{hero=skin=n;level=1;page="Heroes"}
}
document.addEventListener("click",async ev=>{
 const el=ev.target.closest("button[data-act]");if(!el)return;
 const {act,val}=el.dataset;
 try{
 switch(act){
 case "compact":play.compact=!play.compact;render();persistPlay();break;
 case "shortcuts":show("Keyboard shortcuts",'<div class="shortcut-list"><p><kbd>/</kbd> Search towers</p><p><kbd>T</kbd> Towers · <kbd>F</kbd> Finder · <kbd>R</kbd> Rounds / <kbd>B</kbd> Plan</p><p><kbd>C</kbd> Toggle compact layout · <kbd>P</kbd> Pin tower</p><p><kbd>←</kbd> <kbd>→</kbd> Upgrade tier · <kbd>↑</kbd> <kbd>↓</kbd> Change path</p><p><kbd>[</kbd> <kbd>]</kbd> Cycle crosspaths · <kbd>V</kbd> Cycle ordinary / Radar / MIB</p><p>On Rounds, left/right change the current round. Shortcuts apply only while this guide has focus.</p></div>');break;
 case "favorite":if(play.favorites.includes(val))play.favorites=play.favorites.filter(n=>n!==val);else play.favorites.unshift(val);names();detail();persistPlay();break;
 case "plan-selected":{
  const p=play.purchase;if(p.owner!==tower||!canUpgrade(D.towers[tower].builds,p.current,val))p.current="new";
  p.owner=tower;p.target=val;page="Plan";render();persistPlay();window.scrollTo(0,0);break}
 case "plan-round":page="Rounds";render();window.scrollTo(0,0);break;
 case "plan-farms":play.purchase.farmShowAll=!play.purchase.farmShowAll;purchaseView();persistPlay();break;
 case "plan-farm":Object.assign(play.purchase,{owner:"Banana Farm",current:"new",target:val});purchaseView();persistPlay();window.scrollTo(0,0);break;
 case "plan-farm-income":{const p=play.purchase;p.extra=farmIncome(D.towers[p.owner].builds[p.current],difficulty).cash;purchaseView();persistPlay();break}
 case "plan-buy":{
  const p=play.purchase, step=purchaseSteps(D.towers[p.owner].builds,p.current,p.target,difficulty,p.discount,p.order)?.[0];
  if(!step||p.cash<step.cost||(difficulty==="chimps"&&p.owner==="Banana Farm")){toast("Not enough available cash or purchase unavailable");break}
  p.cash-=step.cost;p.current=step.after;purchaseView();persistPlay();break}
 case "hero-open":{const [n,l]=val.split("|");pickOwner(n);level=Number(l);render();window.scrollTo(0,0);break}
 case "intel-scenario":mode=val;detail();document.querySelector(".analysis").scrollIntoView({block:"start"});break;
 case "finder-reset":play.finder=defaultFinder();finder();persistPlay();break;
 case "finder-more":play.finder.limit+=30;finderResults();break;
 case "found":openBuild(...val.split("|"));break;
 case "round-step":{const ns=Object.keys(D.rounds.sets[play.rounds.set]).map(Number).sort((a,b)=>a-b);play.rounds.current=ns[Math.max(0,Math.min(ns.length-1,ns.indexOf(play.rounds.current)+Number(val)))];roundView();persistPlay();break}
 case "round-jump":play.rounds.current=Number(val);roundView();persistPlay();break;
 case "round-find":{
  const r=D.rounds.sets[play.rounds.set][val],threats=roundThreats(r.groups,D.rounds.bloons).threats;
  const targets=Object.keys(threats).filter(k=>D.targets.includes(k));
  play.finder={...defaultFinder(),budget:play.finder.budget,scenario:["radar","mib"].includes(mode)?mode:"base",targets,role:threats["MOAB-class"]?"moab":threats.Ceramic?"crowd":"any"};page="Finder";render();persistPlay();window.scrollTo(0,0);break}
 case "page":page=val;if(!["radar","mib"].includes(mode))mode="base";render();window.scrollTo(0,0);break;
 case "owner":pickOwner(val);names();detail();window.scrollTo(0,0);break;
 case "reset":code=build="0-0-0";mode="base";detail();break;
 case "tier":code=build=val;detail();break;
 case "cross":build=val;detail();break;
 case "level":level=Number(val);detail();break;
 case "edit":edit();break;
 case "close":modal.close();break;
 case "save":{
 const note=await api("note",{tower,code,ideal:$("ideal").value,why:$("why").value,alternate:$("alternate").value});
 D.notes[tower+"/"+code]=note;modal.close();detail();toast("Crosspath notes saved");break}
 case "explain":await explain(val);break;
 case "trial":{
 const [target,answer]=val.split("|");el.disabled=true;
 const result=await api("trial",{...query(target).req,damage:answer==="yes"});
 modal.close();toast("Observation "+result.count+" saved · "+result.status);break}
 case "image":show(D.gallery.find(r=>r[0]===val)[2],img(val,"viewer")+'<pre>'+esc(val)+'</pre>');break;
 case "tiles":galleryPage+=Number(val);tiles();window.scrollTo(0,0);break;
 case "revisit":{
 const [name,k]=val.split("|");pickOwner(name);code=k;
 const ideal=D.notes[name+"/"+k]?.ideal;
 build=D.towers[name].builds[k].options.includes(ideal)?ideal:k;
 render();window.scrollTo(0,0);break}
 case "inspect":{
 const [name,k,target]=val.split("|");mode="base";pickOwner(name);
 if(page==="Towers"){
 build=k;code=Object.keys(D.towers[name].builds).filter(c=>D.towers[name].builds[c].options?.includes(k)).sort((a,b)=>Math.max(...b.split("-"))-Math.max(...a.split("-")))[0]||k;
 }else level=Number(k);
 render();await explain(target);break}
 case "select":await api("select",{id:val});location.reload();break;
 case "compare":case "job":await api(act==="compare"?"compare":val,{before:val});await poll(true);break;
 }
 }catch(e){if(modal.open)modal.close();toast(e.message)}
});
document.addEventListener("keydown",ev=>{
 if(!ready||modal.open||ev.ctrlKey||ev.altKey||ev.metaKey||/^(INPUT|SELECT|TEXTAREA)$/.test(ev.target.tagName)||ev.target.isContentEditable)return;
 const k=ev.key.toLowerCase();const click=(act,val)=>document.querySelectorAll('[data-act="'+act+'"]').forEach(el=>{if(val===undefined||el.dataset.val===val)el.click()});
 if(k==="/"){ev.preventDefault();if(!["Towers","Heroes"].includes(page)){page="Towers";render()}$("search").focus();return}
 if(["t","f","r","b"].includes(k)){ev.preventDefault();page={t:"Towers",f:"Finder",r:"Rounds",b:"Plan"}[k];render();window.scrollTo(0,0);return}
 if(k==="c"){ev.preventDefault();click("compact");return}
 if(page==="Rounds"&&["arrowleft","arrowright"].includes(k)){ev.preventDefault();click("round-step",k==="arrowleft"?"-1":"1");return}
 if(page!=="Towers")return;
 if(k==="p"){ev.preventDefault();click("favorite",tower);return}
 if(k==="v"){ev.preventDefault();const ms=["base","radar","mib"];mode=ms[(ms.indexOf(mode)+1)%3];detail();return}
 const b=D.towers[tower].builds;
 if(k==="["||k==="]"){ev.preventDefault();const opts=b[code].options;build=opts[(opts.indexOf(build)+(k==="["?-1:1)+opts.length)%opts.length];detail();return}
 if((k==="arrowdown"||k==="arrowup")&&ev.target.closest?.("#names")){
  const items=[...document.querySelectorAll('#names [data-act="owner"]')];const i=items.indexOf(ev.target);if(i>=0){ev.preventDefault();items[Math.max(0,Math.min(items.length-1,i+(k==="arrowdown"?1:-1)))].focus();return}
 }
 if(k.startsWith("arrow")){
  ev.preventDefault();const ds=code.split("-").map(Number);let lane=ds.findIndex(x=>x>0);if(lane<0||code==="paragon")lane=0;let tier=ds[lane]||1;
  if(k==="arrowup"||k==="arrowdown")lane=(lane+(k==="arrowup"?2:1))%3;
  else tier=Math.max(0,Math.min(5,(code==="0-0-0"?0:tier)+(k==="arrowleft"?-1:1)));
  const next=[0,0,0];next[lane]=tier;code=build=next.join("-");detail();return;
 }
});
render();
if(typeof ResizeObserver!=="undefined")new ResizeObserver(entries=>document.documentElement.style.setProperty("--header-height",entries[0].target.offsetHeight+"px")).observe(document.querySelector("header"));
if(local){poll(true);setInterval(()=>fetch("job").catch(()=>{}),45000)}
