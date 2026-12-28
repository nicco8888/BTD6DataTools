/* Editorial strategy and measured ability changes are intentionally separate. */
function abilityComparison(primary,selected){
 const before=primary.abilities||[], after=selected.abilities||[];
 return after.map(a=>{
  const matches=before.filter(b=>b.name&&b.name===a.name);
  const b=matches.length===1&&after.filter(x=>x.name===a.name).length===1?matches[0]:null;
  const changes=b?Object.entries(a.results||{}).filter(([k,v])=>b.results?.[k]!==v).map(([k,v])=>({target:k,before:b.results?.[k],after:v})):[];
  return {ability:a,base:b,changes};
 });
}
function abilityStatChanges(primary,selected){
 const before=(primary.attacks||[]).filter(a=>a.ability),after=(selected.attacks||[]).filter(a=>a.ability);
 const changes=[];
 for(const a of after){
  const same=before.filter(b=>a.path===b.path&&a.name===b.name);
  if(same.length!==1||after.filter(b=>a.path===b.path&&a.name===b.name).length!==1)continue;
  const b=same[0];
  for(const [key,value] of Object.entries(a.stats||{}))if(Object.hasOwn(b.stats||{},key)&&value!==b.stats[key])
   changes.push({name:a.name,key,before:b.stats[key],after:value});
 }
 return changes;
}
function intelPanel(owner,main,selected){
 const t=D.towers[owner],r=t.builds[selected],primary=t.builds[main], data=D.intel?.[owner];
 if(main==="paragon"||main==="0-0-0")return "";
 const lane=main.split("-").findIndex(v=>Number(v)>0)+1, p=data?.[lane];
 if(!p)return "";
 const blocked=D.targets.filter(k=>displayedDamage(r,k,"base",difficulty)==="Blocked");
 const uncertain=D.targets.filter(k=>["Conditional","Review"].includes(displayedDamage(r,k,"base",difficulty)));
 const pair=abilityComparison(primary,r);
 const stats=abilityStatChanges(primary,r);
 const statRows=main!==selected&&stats.length?'<h3>Linked ability attack changes</h3><ul>'+stats.map(c=>'<li>'+esc(c.name+' - '+c.key+': '+c.before+' -> '+c.after)+'</li>').join("")+'</ul>':"";
 const abilities=pair.length?'<h3>Ability effects</h3>'+pair.map(({ability:a,base:b,changes})=>'<div class="note"><b>'+esc(a.name||"Unnamed ability")+'</b> '+esc(a.cooldown>0?a.cooldown+"s cooldown":"Cooldown unavailable")+(b&&b.cooldown!==a.cooldown?' (main path: '+esc(b.cooldown)+'s)':'')+
 (changes.length?'<div>'+changes.map(c=>esc(c.target+': '+(c.before||"Unknown")+' -> '+c.after)).join("; ")+'</div>':b&&main!==selected?'<div>No modeled ability coverage change.</div>':!b&&main!==selected?'<div>No uniquely matching main-path ability; comparison unavailable.</div>':'')+
 '<div class="tools">'+btn("Show ability damage","intel-scenario","a"+a.id)+'</div></div>').join("")+statRows+'<p class="tip">Compares modeled cooldown, property coverage and uniquely matching attack stats, not total ability DPS or undocumented interactions.</p>':"";
 const mk=difficulty==="chimps"?'<p class="tip">Monkey Knowledge is disabled in CHIMPS.</p>':data.knowledge.length?'<details><summary>Tower-specific Monkey Knowledge</summary>'+data.knowledge.map(k=>'<div class="note"><b>'+esc(k.name)+'</b> '+esc(k.desc)+(Object.hasOwn(r.mk||{},k.id)?' '+btn("Show modeled damage","intel-scenario",k.id):"")+'</div>').join("")+'<p class="tip">Check the listed upgrade and prerequisites; effects are not automatically included in price or cash estimates.</p></details>':"";
 return '<details class="panel intel-panel" '+(play.compact?"":"open")+'><summary>Strategy and synergies</summary><p class="tip">Editorial advice by main path, not a playtested ranking.'+(primary.strategy?.stale?' Balance review needed.':'')+'</p><dl><dt>Role</dt><dd>'+esc(primary.strategy?.role||"Path-specific utility")+'</dd><dt>Placement</dt><dd>'+esc(p.placement)+'</dd><dt>Pair with</dt><dd>'+esc(p.partners)+'</dd><dt>Watch out for</dt><dd>'+esc(p.weakness)+'</dd><dt>When to use</dt><dd>'+esc(p.progression)+'</dd></dl>'+
 (blocked.length?'<p class="note"><b>Native damage blocked:</b> '+esc(blocked.join(", "))+'</p>':"")+(uncertain.length?'<p class="tip">Conditional or unresolved: '+esc(uncertain.join(", "))+'</p>':"")+
 (p.hero?'<h3>Hero to consider</h3><div class="note">'+btn(p.hero.id+" Lv "+p.hero.level,"hero-open",p.hero.id+"|"+p.hero.level)+' '+esc(p.hero.desc)+'</div>':"")+abilities+mk+'</details>';
}
