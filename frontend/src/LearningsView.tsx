import React, { useEffect, useState } from "react";
import { OpeningsView } from "./OpeningsView";
import { EndgamesView } from "./EndgamesView";
import { GeneralPuzzles } from "./GeneralPuzzles";

export function LearningsView(){
  const [section,setSection]=useState<"openings"|"endgames"|"puzzles"|null>(null);
  const [counts,setCounts]=useState<{openings:number;endgames:number}|null>(null);
  useEffect(()=>{
    Promise.all([fetch("/api/openings"),fetch("/api/training/endgames")]).then(async ([a,b])=>{
      if(!a.ok||!b.ok)throw new Error();
      const [o,e]=await Promise.all([a.json(),b.json()]);setCounts({openings:o.length,endgames:e.length});
    }).catch(()=>{});
  },[]);
  if(section)return <><button className="back-learnings" onClick={()=>setSection(null)}>← All learnings</button>
    {section==="openings"?<OpeningsView/>:section==="endgames"?<EndgamesView/>:<GeneralPuzzles/>}</>;
  const paths=[{id:"openings" as const,title:"Openings",count:counts?.openings,description:"Practise White and Black repertoires with guided lines and challenges."},
    {id:"endgames" as const,title:"Endgames",count:counts?.endgames,description:"Learn essential king, pawn and piece endings with interactive practice."},
    {id:"puzzles" as const,title:"General puzzles",count:null,description:"Solve tactical sequences, calibrate your puzzle rating and track themes."}];
  return <div><div className="heading"><div><div className="eyebrow">TRAINING / LEARNINGS</div><h1>Learnings</h1>
    <p>Build your chess skills through guided courses and tactical practice.</p></div></div>
    <section className="card"><h2>Learning paths</h2><p className="hint">Choose a topic to start training.</p>
      <div className="opening-grid learning-paths">{paths.map(p=><article className="lesson-item" key={p.id}>
        {p.count!=null&&<span className="pill">{p.count} lessons</span>}<h3>{p.title}</h3><p className="hint">{p.description}</p>
        <button className="primary" onClick={()=>setSection(p.id)}>Explore {p.title.toLowerCase()}</button></article>)}</div>
    </section></div>
}
