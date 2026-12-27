import { useTabState } from "./tabState";
import React, { useEffect, useState } from "react";
import type { Difficulty } from "./DifficultyBadge";
import { OpeningsView } from "./OpeningsView";
import { ExchangeWorkshop } from "./ExchangeWorkshop";
import { CommonPatternsView } from "./CommonPatternsView";
import { EndgamesView } from "./EndgamesView";
import { ConceptCoursesView, conceptPaths, type ConceptCategory } from "./ConceptCoursesView";

type Gambit = {id:string;title:string;idea:string;started:boolean;stage:number;completed:number[];difficulty:Difficulty;parent:string};

type Section = "openings" | "endgames" | "patterns" | "exchange" | ConceptCategory;

export function LearningsView(){
  const [section,setSection]=useTabState<Section|null>("learnings-section",null,true);
  const [openingGambits,setOpeningGambits]=useState<Gambit[]>([]);
  const [selectedGambit,setSelectedGambit]=useTabState<string|null>("selected-gambit",null,true);
  const [counts,setCounts]=useState<Partial<Record<Section,number>>>({});
  useEffect(()=>{
    Promise.all([fetch("/api/openings"),fetch("/api/training/endgames"),fetch("/api/learning"),fetch("/api/patterns")]).then(async ([a,b,c,d])=>{
      if(!a.ok||!b.ok||!c.ok||!d.ok)throw new Error();
      const [o,e,l,p]=await Promise.all([a.json(),b.json(),c.json(),d.json()]);
      const gambits:Gambit[]=o.filter((x:Gambit)=>x.parent);
      setOpeningGambits(gambits);
      const next:Partial<Record<Section,number>>={openings:o.length-gambits.length,endgames:e.length,patterns:p.length};
      for(const id of Object.keys(conceptPaths) as ConceptCategory[])
        next[id]=l.filter((x:{category:string})=>x.category===id).length+(id==="gambits"?gambits.length:0);
      setCounts(next);
    }).catch(()=>{});
  },[selectedGambit]);
  if(selectedGambit)return <><button className="back-learnings" onClick={()=>setSelectedGambit(null)}>← Gambits</button>
    <OpeningsView initialLessonId={selectedGambit} onExit={()=>setSelectedGambit(null)}/></>;
  if(section)return <><button className="back-learnings" onClick={()=>setSection(null)}>← All learnings</button>
    {section==="exchange"?<ExchangeWorkshop onClose={()=>setSection(null)} backLabel="All learnings"/>:section==="openings"?<OpeningsView/>:section==="endgames"?<EndgamesView/>:section==="patterns"?<CommonPatternsView/>:<ConceptCoursesView category={section} openingGambits={openingGambits}
      onOpenGambit={setSelectedGambit}/>}</>;
  const paths:{id:Section;title:string;description:string}[]=[
    {id:"openings",title:"Openings",description:"Practise White and Black repertoires with guided lines and challenges."},
    {id:"endgames",title:"Endgames",description:"Learn essential king, pawn and piece endings with interactive practice."},
    {id:"patterns",title:"Common patterns",description:"Study recurring positions across openings, middlegames and endgames, piece by piece."},
    ...(Object.keys(conceptPaths) as ConceptCategory[]).map(id=>({id,...conceptPaths[id]})),
    ];
  return <div><div className="heading"><div><div className="eyebrow">TRAINING / LEARNINGS</div><h1>Learnings</h1>
    <p>Build your chess skills through guided courses and tactical practice.</p></div></div>
    <section className="card featured-learning"><div><span className="pill">Midgame masterclass · 30 stages</span>
      <h2>Exchange decisions masterclass</h2><p className="hint">Study when to trade, retreat, counterattack or keep tension with theory, 18 worked positions and 6 final challenges.</p></div>
      <button className="primary" onClick={()=>setSection("exchange")}>Open masterclass</button></section>
    <section className="card"><h2>Learning paths</h2><p className="hint">Explore guided courses, practice and challenges. General puzzles are available in the Puzzles tab.</p>
      <div className="opening-grid learning-paths">{paths.map(p=><article className="lesson-item" key={p.id}>
        {counts[p.id]!=null&&<span className="pill">{counts[p.id]} lessons</span>}<h3>{p.title}</h3><p className="hint">{p.description}</p>
        <button className="primary" onClick={()=>setSection(p.id)}>Explore course</button></article>)}</div>
    </section></div>
}
