import { LearningNavigation } from "./LearningNav";
import { useTabState, writeTab } from "./tabState";
import React, { useEffect, useState, type ReactNode } from "react";
import type { Difficulty } from "./DifficultyBadge";
import { OpeningsView } from "./OpeningsView";
import { CommonPatternsView } from "./CommonPatternsView";
import { EndgamesView } from "./EndgamesView";
import { ConceptCoursesView, conceptPaths, type ConceptCategory } from "./ConceptCoursesView";
import { MiscellaneousWatches } from "./MiscellaneousWatches";

type Gambit = {id:string;title:string;idea:string;started:boolean;stage:number;completed:number[];difficulty:Difficulty;parent:string};

type Section = "openings" | "endgames" | "patterns" | "exchange" | "watches" | ConceptCategory;

function LearningPage({ onAll, children }: { onAll: () => void; children: ReactNode }) {
  const [slot,setSlot]=useState<HTMLDivElement|null>(null);
  return <LearningNavigation.Provider value={slot}><div className="learning-subpage">
    <div className="learning-top-nav"><button onClick={onAll}>← All learnings</button><div ref={setSlot} className="learning-back-slot"/></div>
    {children}</div></LearningNavigation.Provider>;
}

export function LearningsView(){
  const [section,setSection]=useTabState<Section|null>("learnings-section",null,true);
  const [openingGambits,setOpeningGambits]=useState<Gambit[]>([]);
  const [selectedGambit,setSelectedGambit]=useTabState<string|null>("selected-gambit",null,true);
  const [counts,setCounts]=useState<Partial<Record<Section,number>>>({});
  useEffect(()=>{
    if(section==="exchange"){
      writeTab("concept-lesson:midgame","exchange-workshop");
      setSection("midgame");
    }
  },[section]);
  useEffect(()=>{
    let live=true;
    const load=async (url:string)=>{try{const r=await fetch(url);return r.ok?await r.json():null}catch{return null}};
    Promise.all([load("/api/openings"),load("/api/training/endgames"),load("/api/learning"),load("/api/patterns")])
      .then(([o,e,l,p])=>{
        if(!live)return;
        const gambits:Gambit[]=o?o.filter((x:Gambit)=>x.parent):[];
        if(o)setOpeningGambits(gambits);
        const next:Partial<Record<Section,number>>={};
        if(o)next.openings=o.length-gambits.length;
        if(e)next.endgames=e.length;
        if(p)next.patterns=p.length;
        if(l)for(const id of Object.keys(conceptPaths) as ConceptCategory[])
          next[id]=l.filter((x:{category:string})=>x.category===id).length+(id==="gambits"?gambits.length:0);
        setCounts(next);
      });
    return()=>{live=false};
  },[selectedGambit]);
  const allLearnings=()=>{setSelectedGambit(null);setSection(null)};
  if(selectedGambit)return <LearningPage onAll={allLearnings}>
    <OpeningsView initialLessonId={selectedGambit} onExit={()=>setSelectedGambit(null)}/></LearningPage>;
  if(section)return <LearningPage onAll={allLearnings}>
    {section==="exchange"?null:section==="watches"?<MiscellaneousWatches/>:section==="openings"?<OpeningsView/>:section==="endgames"?<EndgamesView/>:section==="patterns"?<CommonPatternsView/>:<ConceptCoursesView category={section} openingGambits={openingGambits}
      onOpenGambit={setSelectedGambit}/>}</LearningPage>;
  const paths:{id:Section;title:string;description:string}[]=[
    {id:"openings",title:"Openings",description:"Practise White and Black repertoires with guided lines and challenges."},
    {id:"midgame",...conceptPaths.midgame},
    {id:"calculation",...conceptPaths.calculation},
    {id:"defense",...conceptPaths.defense},
    {id:"structures",...conceptPaths.structures},
    {id:"endgames",title:"Endgames",description:"Learn essential king, pawn and piece endings with interactive practice."},
    {id:"patterns",title:"Common patterns",description:"Study recurring positions across openings, middlegames and endgames, piece by piece."},
    {id:"gambits",...conceptPaths.gambits},
    {id:"traps",...conceptPaths.traps},
    {id:"watches",title:"Miscellaneous watches",description:"Watch curated lessons on calculation, strategy, endings and game study."},
  ];
  return <div><div className="heading"><div><div className="eyebrow">TRAINING / LEARNINGS</div><h1>Learnings</h1>
    <p>Build your chess skills through guided courses and tactical practice.</p></div></div>
    <section className="card"><h2>Learning paths</h2><p className="hint">Explore guided courses, practice and challenges. General puzzles are available in the Puzzles tab.</p>
      <div className="opening-grid learning-paths">{paths.map(p=><article className="lesson-item" key={p.id}>
        {counts[p.id]!=null&&<span className="pill">{counts[p.id]} lessons</span>}<h3>{p.title}</h3><p className="hint">{p.description}</p>
        <button className="primary" onClick={()=>setSection(p.id)}>{p.id==="watches"?"Browse videos":"Explore course"}</button></article>)}</div>
    </section></div>
}
