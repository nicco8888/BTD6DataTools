// Purchase planning is a deterministic estimate; no game state is read or changed.
const discountChoices={0:"None",10:"Monkey Business (10%)",15:"1 Commerce (15%)",20:"2 Commerce (20%)",25:"3 Commerce (25%)"};
const emptyPurchase=()=>({owner:"Dart Monkey",current:"new",target:"0-2-3",cash:650,extra:0,discount:0,order:"main",farmShowAll:false});

function canUpgrade(builds,current,target){
 if(!Object.hasOwn(builds,target)||target==="paragon")return false;
 if(current==="new")return true;
 if(!Object.hasOwn(builds,current)||current==="paragon")return false;
 return target.split("-").map(Number).every((n,i)=>n>=Number(current.split("-")[i]));
}

function purchaseSteps(builds,current,target,difficulty="medium",discount=0,order="main"){
 if(!canUpgrade(builds,current,target)||!Object.hasOwn(discountChoices,discount))return null;
 const dest=target.split("-").map(Number),state=current==="new"?[0,0,0]:current.split("-").map(Number),steps=[];
 const add=(key,tier,after)=>{
  const row=builds[key],price=row.prices?.[difficulty]??row.cost;
  // Discount applies only to placement and individual tier 1-3 purchases.
  const cost=tier<=3&&discount?Math.floor((price*(100-discount)+250)/500)*5:price;
  steps.push({name:row.name,key,after,tier,price,cost});
 };
 if(current==="new")add("0-0-0",0,"0-0-0");
 const lanes=[0,1,2].sort((a,b)=>order==="cross"?dest[a]-dest[b]:dest[b]-dest[a]);
 for(const lane of lanes)for(let n=state[lane]+1;n<=dest[lane];n++){
  state[lane]=n;const after=state.join("-");if(!Object.hasOwn(builds,after))return null;
  add([0,1,2].map(i=>i===lane?n:0).join("-"),n,after);
 }
 return steps;
}

function projectPurchase(steps,cash,rounds,start,extra=0,difficulty="medium"){
 let balance=cash, round=start-1, index=0;const result=[];
 for(const s of steps){
  if(index===-1){result.push({...s,afford:null});continue}
  while(balance+1e-7<s.cost){
   const row=rounds?.[++round];if(!row||!Number.isFinite(row.cash)){index=-1;break}
   balance+=row.cash*(difficulty==="halfCash"?.5:1)+(difficulty==="chimps"?0:extra);
  }
  if(index===-1){result.push({...s,afford:null});continue}
  balance-=s.cost;result.push({...s,afford:round<start?"Now":round});
 }
 return result;
}

function farmIncome(row,difficulty="medium"){
 const stats=row.attacks?.find(a=>a.name==="Economy")?.stats||{};
 const factor=difficulty==="chimps"?0:difficulty==="halfCash"?.5:1;
 const cash=(stats["Combined round income"]??((stats["Batch income per round"]||0)+(stats["Fixed round income"]||0)))*factor;
 return {cash,deposit:(stats["Deposits before interest"]||0)*factor,interest:stats["Interest (%)"],capacity:stats["Bank capacity"],bank:Object.hasOwn(stats,"Deposits before interest")};
}

function purchaseView(){
 const p=play.purchase; if(!D.towers[p.owner]){p.owner=Object.keys(D.towers)[0];p.current="new";p.target="0-0-0"} const t=D.towers[p.owner], builds=t.builds;
 const targets=Object.keys(builds).filter(c=>canUpgrade(builds,p.current,c));
 if(!targets.includes(p.target))p.target=targets[0]||"0-0-0";
 const names=c=>c==="new"?"Not placed yet":c+" · "+(candidateMain(builds,c)?.[1].name||builds[c].name);
 const sorted=cs=>cs.sort((a,b)=>buildPrice(builds[a],difficulty)-buildPrice(builds[b],difficulty)||a.localeCompare(b));
 const roundSet=play.rounds.set,start=play.rounds.current,rounds=D.rounds?.sets?.[roundSet];
 const banned=difficulty==="chimps"&&p.owner==="Banana Farm";
 const steps=purchaseSteps(builds,p.current,p.target,difficulty,p.discount,p.order)||[];
 const total=steps.reduce((a,b)=>a+b.cost,0), original=steps.reduce((a,b)=>a+b.price,0);
 const projected=banned?[]:projectPurchase(steps,p.cash,rounds,start,p.extra,difficulty),end=projected.at(-1)?.afford;
 const currentFarm=p.owner==="Banana Farm"&&p.current!=="new"?farmIncome(builds[p.current],difficulty):null;
 const targetFarm=p.owner==="Banana Farm"?farmIncome(builds[p.target],difficulty):null;
 const gain=targetFarm?targetFarm.cash-(currentFarm?.cash||0):0;
 const payoff=targetFarm&&!targetFarm.bank&&!currentFarm?.bank&&gain>0?Math.ceil(total/gain):null;
 const farmNote=targetFarm?'<div class="note"><b>Target farm:</b> '+(targetFarm.bank?money(targetFarm.deposit)+' estimated deposit/round before interest; not immediately spendable.':money(targetFarm.cash)+' estimated collected cash/round.')+(payoff!==null?' Incremental payback: '+payoff+' rounds (full collection).':'')+'</div>':'';
 const control=(id,label,options)=>'<label>'+label+' <select id="'+id+'">'+options+'</select></label>';
 $("main").innerHTML='<div class="bar"><h1>Purchase planner</h1>'+btn("Change round","plan-round")+'</div><section class="panel purchase-controls"><div class="tools">'+
 control("planOwner","Tower",Object.keys(D.towers).map(n=>option(n,n,p.owner)).join(""))+
 control("planCurrent","Already purchased",["new",...sorted(Object.keys(builds).filter(c=>c!=="paragon"))].map(c=>option(c,names(c),p.current)).join(""))+
 control("planTarget","Target build",sorted(targets).map(c=>option(c,names(c),p.target)).join(""))+'</div><div class="tools">'+
 '<label>Available cash <input id="planCash" type="number" min="0" step="1" value="'+p.cash+'"></label><label>Extra cash per round <input id="planExtra" type="number" min="0" step="1" '+(difficulty==="chimps"?"disabled":"")+' value="'+(difficulty==="chimps"?0:p.extra)+'"></label>'+
 control("planDiscount","Existing Village discount",Object.entries(discountChoices).map(([k,v])=>option(k,v,String(p.discount))).join(""))+
 control("planOrder","Purchase order",[["main","Main path first"],["cross","Crosspath first"]].map(([k,v])=>option(k,v,p.order)).join(""))+'</div><p class="tip">Before round '+start+' · '+esc(D.rounds?.labels?.[roundSet]||roundSet)+'. Use Rounds to change the start or round set. Extra cash is actual expected income after game-mode modifiers. Discounts are estimated on placement and tiers 1–3 only; assume an existing nearby Village.</p></section>'+
 (banned?'<p class="note Review">Banana Farms are unavailable in CHIMPS.</p>':'<div class="metrics">'+metric("Remaining price",money(total),"price")+metric("Discount savings",money(original-total))+metric("Cash still needed",money(Math.max(0,total-p.cash)))+metric("Target affordable",!steps.length?"Already owned":end===null?"Not projected":end==="Now"?"Now":"After R"+end)+ '</div>')+
 (!banned&&steps.length?'<section class="panel"><h2>Purchase sequence</h2><div class="scroll"><table><thead><tr><th>Upgrade</th><th>Result</th><th>Cost</th><th>Affordable</th></tr></thead><tbody>'+projected.map(s=>'<tr><td>'+esc(s.name)+'</td><td class="mono">'+s.after+'</td><td>'+money(s.cost)+'</td><td>'+esc(s.afford===null?"Unknown":s.afford==="Now"?"Now":"After R"+s.afford)+'</td></tr>').join("")+'</tbody></table></div>'+btn("Mark next purchase","plan-buy","",p.cash>=steps[0].cost?"primary":"")+(!p.cash||p.cash<steps[0].cost?'<p class="tip">Enter your actual cash before recording a purchase.</p>':'')+'</section>':'')+farmNote+
 (currentFarm&&!currentFarm.bank&&difficulty!=="chimps"?btn("Set extra income to owned farm income","plan-farm-income"):"")+
 '<p class="tip">Models one tower, no selling or crosspath reversal. No automatic farm purchase income, Hero/Knowledge/free upgrades, sacrifices, merges, race/boss modifiers or other spending. Hero income and other collected income can be entered manually. CHIMPS starts on round 6; set your actual current round. Cash projections assume every modeled round is completed with full pop income.</p>'+farmTable();
 $("planOwner").onchange=()=>{p.owner=$("planOwner").value;p.current="new";p.target="0-0-0";purchaseView();persistPlay()};
 $("planCurrent").onchange=()=>{p.current=$("planCurrent").value;purchaseView();persistPlay()};
 $("planTarget").onchange=()=>{p.target=$("planTarget").value;purchaseView();persistPlay()};
 for(const [id,k] of [["planCash","cash"],["planExtra","extra"],["planDiscount","discount"]])$(id).onchange=()=>{p[k]=Math.max(0,Number($(id).value)||0);purchaseView();persistPlay()};
 $("planOrder").onchange=()=>{p.order=$("planOrder").value;purchaseView();persistPlay()};
}

function farmTable(){
 if(difficulty==="chimps"||!D.towers["Banana Farm"])return "";
 const p=play.purchase,builds=D.towers["Banana Farm"].builds;
 const rows=Object.entries(builds).filter(([c])=>c!=="paragon").map(([c,b])=>{
  const inc=farmIncome(b,difficulty),price=purchaseSteps(builds,"new",c,difficulty,p.discount).reduce((a,s)=>a+s.cost,0);
  return {c,inc,price,pay:!inc.bank&&inc.cash>0?price/inc.cash:null};
 }).sort((a,b)=>(a.pay??Infinity)-(b.pay??Infinity)||a.price-b.price);
 return '<section class="panel"><div class="bar"><h2>Farm efficiency</h2>'+btn(p.farmShowAll?"Show best 12":"Show all farms","plan-farms")+'</div><p class="tip">Full purchase cost / estimated per-round cash, full collection. Banks show deposits but no simple payback; interest, capacity, withdrawals, fleet bonuses, Knowledge and special abilities are excluded.</p><div class="scroll"><table><thead><tr><th>Build</th><th>Cost</th><th>Cash / round</th><th>Payback</th></tr></thead><tbody>'+rows.slice(0,p.farmShowAll?rows.length:12).map(r=>'<tr><td>'+btn(r.c,"plan-farm",r.c,"mono")+'</td><td>'+money(r.price)+'</td><td>'+money(r.inc.bank?r.inc.deposit:r.inc.cash)+(r.inc.bank?" deposit":"")+'</td><td>'+(r.pay===null?"—":Math.ceil(r.pay)+" rounds")+'</td></tr>').join("")+'</tbody></table></div></section>';
}
