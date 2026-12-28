// Presentation only: the original capability classification and decoded
// scenario results remain in the snapshot for auditing and the planner.
function damageScenarios(row, difficulty="medium") {
 const choices={base:["Ordinary attacks",row.base,{}]};
 for(const [key,label] of [["radar","Village - Radar Scanner"],["mib","Village - MIB"]]){
  const delta=row.support?.[key];
  choices[key]=[label,delta?{...row.base,...delta}:null,delta?{village:key}:null];
 }
 if(Object.keys(row.triggered||{}).length || row.conditions?.length)
  choices.triggered=["Secondary effect active",{...row.base,...row.triggered},{triggered:true}];
 if(difficulty!=="chimps")for(const [key,delta] of Object.entries(row.mk||{}))
  choices[key]=["MK - "+key.replace(/([a-z])([A-Z])/g,"$1 $2"),{...row.base,...delta},{knowledge:[key]}];
 for(const a of row.abilities||[]){
  choices["a"+a.id]=["Ability - "+(a.name||"Unnamed")+" #"+a.id+(a.cooldown>0?" - "+a.cooldown+"s cooldown":""),a.results,{ability:a.id}];
  if(a.withBionicAugmentation && difficulty!=="chimps")choices["b"+a.id]=[a.name+" + Bionic Augmentation",a.withBionicAugmentation,{ability:a.id,knowledge:["BionicAugmentation"]}];
 }
 return choices;
}

function displayedDamage(row,target,scenario="base",difficulty="medium") {
 if(scenario==="base")return row.capabilities?.[target]==="Conditional"?"Conditional":row.base[target];
 // No mixing of independent scenario deltas, no assumed Village effects on
 // Paragons, and no borrowing ability results from another build.
 return damageScenarios(row,difficulty)[scenario]?.[1]?.[target]??null;
}

function displayDamageTotals(totals) {
 // Preserve the raw audit response; only combine the visible counts.
 const {Supported=0,...visible}=totals;
 return {...visible,Blocked:(visible.Blocked||0)+Supported};
}
