import React, { useEffect, useState } from "react";
import { OpeningsView } from "./OpeningsView";
import { EndgamesView } from "./EndgamesView";
import { ConceptCoursesView, conceptPaths, type ConceptCategory } from "./ConceptCoursesView";

type Section = "openings" | "endgames" | ConceptCategory;

export function LearningsView(){
  const [section,setSection]=useState<Section|null>(null);
  const [counts,setCounts]=useState<Partial<Record<Section,number>>>({});
  useEffect(()=>{
    Promise.all([fetch("/api/openings"),fetch("/api/training/endgames"),fetch("/api/learning")]).then(async ([a,b,c])=>{
      if(!a.ok||!b.ok||!c.ok)throw new Error();
      const [o,e,l]=await Promise.all([a.json(),b.json(),c.json()]);
      setCounts({openings:o.length,endgames:e.length,gambits:l.filter((x:{category:string})=>x.category==="gambits").length,
        traps:l.filter((x:{category:string})=>x.category==="traps").length,midgame:l.filter((x:{category:string})=>x.category==="midgame").length});
    }).catch(()=>{});
  },[]);
  if(section)return <><button className="back-learnings" onClick={()=>setSection(null)}>← All learnings</button>
    {section==="openings"?<OpeningsView/>:section==="endgames"?<EndgamesView/>:<ConceptCoursesView category={section}/>}</>;
  const paths:{id:Section;title:string;description:string}[]=[
    {id:"openings",title:"Openings",description:"Practise White and Black repertoires with guided lines and challenges."},
    {id:"endgames",title:"Endgames",description:"Learn essential king, pawn and piece endings with interactive practice."},
    ...(["gambits","traps","midgame"] as const).map(id=>({id,...conceptPaths[id]})),
    ];
  return <div><div className="heading"><div><div className="eyebrow">TRAINING / LEARNINGS</div><h1>Learnings</h1>
    <p>Build your chess skills through guided courses and tactical practice.</p></div></div>
    <section className="card"><h2>Learning paths</h2><p className="hint">Explore guided courses, practice and challenges. General puzzles are available in the Puzzles tab.</p>
      <div className="opening-grid learning-paths">{paths.map(p=><article className="lesson-item" key={p.id}>
        {counts[p.id]!=null&&<span className="pill">{counts[p.id]} lessons</span>}<h3>{p.title}</h3><p className="hint">{p.description}</p>
        <button className="primary" onClick={()=>setSection(p.id)}>Explore {p.title.toLowerCase()}</button></article>)}</div>
    </section></div>
}
