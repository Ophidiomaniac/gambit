import type {LessonStep} from "./BoardLesson";

export type MatePlan={
  side:"white"|"black";distance:number;
  moves:{uci:string;san:string}[];
  frames:{fen:string;uci:string;san:string;kind:"move"|"attack"|"checkmate"}[];
};
type Pattern=Pick<MatePlan,"side"|"moves">;
type Part=LessonStep["parts"][number];
const decisions=new Map<string,Part>();
const memory=new Map<string,Pattern[]>();

function patterns(scope:string):Pattern[]{
  if(memory.has(scope))return memory.get(scope)!;
  let list:Pattern[]=[];
  try{
    const saved=JSON.parse(sessionStorage.getItem("gambit-mate-patterns:"+scope)??"[]");
    if(Array.isArray(saved))list=saved.filter(p=>
      (p?.side==="white"||p?.side==="black")&&Array.isArray(p.moves)&&
      p.moves.length>0&&p.moves.length<=5&&p.moves.every((m:{uci?:unknown;san?:unknown})=>
        typeof m?.uci==="string"&&typeof m?.san==="string")).slice(-5);
  }catch{/* storage is optional */}
  memory.set(scope,list);
  return list;
}
function save(scope:string,list:Pattern[]){
  memory.set(scope,list);
  try{sessionStorage.setItem("gambit-mate-patterns:"+scope,JSON.stringify(list))}catch{/* optional */}
}
function title(side:MatePlan["side"]){return side==="white"?"White":"Black"}
function arrows(frames:MatePlan["frames"]){
  return frames.map(f=>({from:f.uci.slice(0,2),to:f.uci.slice(2,4),kind:f.kind}));
}
function squares(frames:MatePlan["frames"]){
  return [...new Set(frames.flatMap(f=>[f.uci.slice(0,2),f.uci.slice(2,4)]))];
}
function scopeFor(key:string){
  const bits=key.split(":");
  return bits.length>=2?bits[0]+":"+bits[1]:key;
}

// Match the mating side's moves. Defences may differ between legal PVs.
// Only complete, engine-verified mating variations enter the pattern list.
export function resolveMateStep(step:LessonStep, memoryKey:string):LessonStep{
  if(!step.parts.some(p=>p.mate_plan))return step;
  const scope=scopeFor(memoryKey);
  const parts=step.parts.map((part,index)=>{
    const plan=part.mate_plan;
    if(!plan)return part;
    const id=memoryKey+"|"+index+"|"+plan.moves.map(m=>m.uci).join(",");
    const cached=decisions.get(id);
    if(cached)return cached;
    const list=patterns(scope);
    let shared=0;
    for(const prior of list){
      if(prior.side!==plan.side)continue;
      let n=0;
      while(n<prior.moves.length&&n<plan.moves.length&&
        prior.moves[prior.moves.length-1-n].uci===plan.moves[plan.moves.length-1-n].uci)n++;
      shared=Math.max(shared,n);
    }
    if(shared<2)shared=0;
    let result:Part=part;
    if(shared===plan.moves.length&&shared>0){
      result={text:title(plan.side)+" can follow the previously described mating sequence: "+
        plan.moves.map(m=>m.san).join(", ")+".",squares:[],arrows:[]};
    }else{
      if(shared>0){
        const prefix=plan.moves.length-shared;
        let own=0,end=0;
        for(let i=0;i<plan.frames.length;i++){
          if(plan.frames[i].uci===plan.moves[own]?.uci)own++;
          end=i+1;
          if(own>=prefix)break;
        }
        const frames=plan.frames.slice(0,end);
        result={...part,mate_plan:{...plan,frames},arrows:arrows(frames),squares:squares(frames),
          text:"The line starts "+frames.map(f=>f.san).join(", ")+
            ". The remaining moves follow the previously described mating pattern: "+
            plan.moves.slice(prefix).map(m=>m.san).join(", ")+"."};
      }
      save(scope,[...list,{side:plan.side,moves:plan.moves}].slice(-5));
    }
    decisions.set(id,result);
    if(decisions.size>150)decisions.delete(decisions.keys().next().value!);
    return result;
  });
  return {...step,parts,text:parts.map(p=>p.text).join(" ")};
}
