// Rank one complete crosspath at a time. Never sum overlapping damage sources.
function planCrosspath(builds, main, scenario, target, budget) {
 const base=builds[main], rows=[];
 const state=r=>({...r.base,...r.support?.[scenario],...r.mk?.[scenario]});
 const before=state(base);
 const covered=target && before[target]==="Pass";
 const coverage=e=>Object.keys(before).filter(k=>before[k]==="Blocked" && state(builds[e.build])[k]==="Pass");
 const choices=base.choices.filter(c=>{
  const prop=c.goal.replace(/ damage$/,"");
  if(c.goal==="Camo access")return coverage(c).includes("Camo");
  if(c.goal==="Radar Scanner" && ["radar","mib"].includes(scenario))return false;
  return !(prop in before)||coverage(c).includes(prop);
 });
 for(const e of base.effects){
  const after=state(builds[e.build]), gains=coverage(e);
  const losses=Object.keys(before).filter(k=>before[k]==="Pass" && after[k]!=="Pass");
  const lane=e.build.split("-").findIndex((d,i)=>d!==main.split("-")[i]);
  const upgrade=builds[e.build.split("-").map((v,i)=>i===lane?v:"0").join("-")];
  const offers=[];
  const offer=(weight,text)=>offers.push({weight,text});
  const tips=choices.filter(c=>c.build===e.build);
  const interactions={
   "Advanced Intel":[6,"Use other towers as spotters on distant lanes. Check detection on the target lane."],
   "Airburst Darts":[5,"Aim into a group so the three darts created on impact have follow-up targets."],
   "Seeking Shuriken":[5,"Favor homing shurikens at bends where straight shots would miss."],
   "Counter-Espionage":[4,"Strip Camo on damaging hits to help towers farther down the track."],
   "Caltrops":[3,"Use the track spikes for cleanup when Bloons get past the main attack."],
   "Acidic Mixture Dip":[6,"Place near a fast attacker needing Lead access or bonus damage to Ceramics and MOABs. The buff wears off after several attacks."],
   "Perishing Potions":[6,"Extend buff duration and strip Fortified from smaller Bloons."],
   "Shrapnel Shot":[5,"Line up Bloons behind the first hit to catch the shrapnel cone."],
   "Smart Spikes":[5,"Use the opening production burst and targeting controls to cover the intended exit."],
   "Heart of Vengeance":[4,"Count only the initial speed gain unless lives are lost after buying it. Restoring lives reduces the bonus."],
  };
  const interaction=interactions[upgrade?.name];
  if(interaction){
   offer(...interaction);
   choices.push({goal:upgrade.name,build:e.build,basis:upgrade.name,reason:interaction[1],confidence:"Limited"});
  }
  const added=gains.filter(k=>["Camo","Lead","DDT","Purple","Frozen"].includes(k));
  if(added.length)offer(added.some(k=>["Camo","Lead","DDT"].includes(k))?8:4,
    "Adds modeled damage against "+added.join(", ")+".");
  if(e.notes.some(n=>n.includes("Wall of Fire targeting")))offer(7,"Place Wall of Fire manually at a bend or lane overlap.");
  if(e.throughput && e.throughput[1]>e.throughput[0] && e.throughput[0]>0){
   const gain=Math.round(100*(e.throughput[1]/e.throughput[0]-1));
   offer(4+Math.min(3,gain/40),"Up to "+gain+"% more main attack damage per second at full pierce. Use on dense waves.");
  }
  for(const c of e.changes){
   if(c.ability)continue;
   const gain=c.to-c.from, stat=c.stat;
   if(stat==="Interval (s)"&&c.ratePercent>0)
    offer(5+Math.min(2,c.ratePercent/30),c.attack+" fires "+c.ratePercent+"% faster while continuously attacking.");
   if(gain<=0)continue;
   if(stat==="Batch income per round")offer(10+gain/10000,
    "+"+money(gain)+" per round with full collection. Break-even in "+Math.ceil(e.extra/gain)+" rounds.");
   if(stat==="Deposits before interest")offer(10+gain/10000,
    "About "+money(Math.round(gain))+" more deposited each round before interest and capacity limits.");
   if(stat==="Discount through tier 3 (%)")offer(5+gain/100,
    "Spend about "+money(Math.ceil(100*e.extra/gain))+" on eligible purchases in range to recover the discount cost before rounding.");
   if(stat==="Radar Scanner" && !["radar","mib"].includes(scenario))offer(9,"Give nearby towers Camo detection when the group lacks it.");
   if(stat==="Jungle Drums rate bonus (%)")offer(8,"Give eligible nearby attacks +"+gain+"% firing rate. Favor a cluster without Drums.");
   if(stat==="Aura radius")offer(4,"Extend the aura by "+gain+" to reach more nearby towers.");
   if(["Damage","Projectiles","Pierce","Child pierce","Damage per tick"].includes(stat))
    offer((stat==="Damage"?5:3)+Math.min(1.9,gain/Math.max(1,c.from)),
     c.attack+" gains "+gain+" "+stat.toLowerCase()+(stat.includes("ierce")?" for groups.":"."));
  }
  if(e.range>0 && e.offense)offer(2+Math.min(0.9,e.range/100),"Gain "+e.range+" range when placement limits track coverage.");
  for(const c of tips){
   if(c.basis && c.goal!=="Camo access")offer(["Clustered targets","Slow","Dart volley"].includes(c.goal)?6:3,c.reason);
   if(/^(Automatic withdrawal|Auto-collection|Full bank alert|Collection window|Grow Blocker)/.test(c.goal))offer(1.5,c.reason);
   if(c.goal.includes(" bonus"))offer(1,c.reason);
  }
  offers.sort((a,b)=>b.weight-a.weight);
  const top=offers[0];
  // A small cost penalty makes close gains favor cheaper options. If the
  // objective is a specific property, always use the cheapest passing build.
  const score=target?0:(top?.weight||0)/(1+e.extra/Math.max(1500,base.total||0));
  rows.push({...e,lane,losses,score,passes:after[target]==="Pass",description:upgrade?.desc,reason:target?
   "Passes the "+target+" check under the selected support.":top?.text,
   extraTip:offers.find(o=>o!==top && o.weight>=6)?.text});
 }
 const eligible=rows.filter(r=>r.extra<=budget && (target?r.passes:r.reason&&!r.losses.length))
  .sort((a,b)=>b.score-a.score || a.extra-b.extra);
 const pick=covered?null:eligible[0];
 const conditional=target&&!covered&&!pick?
  [{build:main,extra:0,losses:[],review:true},...rows]
   .filter(r=>r.extra<=budget && builds[r.build].capabilities?.[target]==="Conditional")
   .sort((a,b)=>a.extra-b.extra)[0]:null;
 if(conditional)conditional.reason="Conditional only. "+(builds[conditional.build].targetConditions?.[target]||[]).join("; ")+".";
 const supported=target&&!covered&&!pick?
  [{build:main,extra:0,losses:[],review:true},...rows]
   .filter(r=>r.extra<=budget && builds[r.build].capabilities?.[target]==="Supported")
   .sort((a,b)=>a.extra-b.extra)[0]:null;
 if(supported){
  const r=builds[supported.build];
  const buffs=Object.entries({...r.support,...r.mk}).filter(([k,d])=>d[target]==="Pass")
   .map(([k])=>({radar:"Radar Scanner",mib:"Monkey Intelligence Bureau"}[k]||k));
  supported.reason="Requires "+buffs.join(" or ")+". External support purchase price is excluded.";
 }
 let alt=eligible.find(r=>pick && r.lane!==pick.lane);
 if(!target && pick && !alt){
  const other=rows.filter(r=>r.lane!==pick.lane && !r.losses.length && r.extra<=budget && r.description)
   .sort((a,b)=>a.extra-b.extra)[0];
  if(other)alt={...other,review:true,reason:"Check the upgrade effect in this build. "+other.description};
 }
 let skip="";
 if(covered)skip=main+" already passes the "+target+" check.";
 else if(!pick)skip=target?"No affordable crosspath passes this check. Look for another damage source.":
  "No clear gain within budget while preserving existing coverage. Check the situational effects.";
 else {
  const costly=rows.find(r=>r.lane===pick.lane && r.extra>pick.extra);
  const risk=rows.find(r=>r.losses.length && r!==pick);
  const cheaper=rows.find(r=>r.lane===pick.lane && r.extra<pick.extra);
  if(costly)skip="Stop at "+pick.build+" to save "+money(costly.extra-pick.extra)+" over "+costly.build+(target?" for this check.":" unless you need its additional effects.");
  else if(risk)skip=risk.build+" loses confirmed coverage for "+risk.losses.join(", ")+".";
  else if(cheaper && target)skip=cheaper.build+" costs "+money(pick.extra-cheaper.extra)+" less but does not pass the "+target+" check.";
  else if(cheaper && cheaper.reason && !cheaper.losses.length)skip="Save "+money(pick.extra-cheaper.extra)+" by stopping at "+cheaper.build+" if this is enough. "+cheaper.reason;
  else if(pick.throughput && pick.throughput[1]>pick.throughput[0])skip="With few targets in reach, the full-pierce estimate can overstate the payoff.";
 }
 return {pick,alt,skip,choices,conditional,supported};
}
