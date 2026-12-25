import React, { useState } from "react";
import { OpeningsView } from "./OpeningsView";

export function LearningsView(){
  const [section,setSection]=useState<"openings"|null>(null);
  if(section==="openings")return <><button className="back-learnings" onClick={()=>setSection(null)}>← All learnings</button><OpeningsView/></>;
  return <div><div className="heading"><div><div className="eyebrow">TRAINING / LEARNINGS</div><h1>Learnings</h1>
    <p>Build your chess skills through guided lessons and recall challenges.</p></div></div>
    <section className="card"><h2>Learning paths</h2><p className="hint">Choose a topic to start a structured course.</p>
      <div className="opening-grid learning-paths"><article className="lesson-item"><span className="pill">8 lessons</span><h3>Openings</h3>
        <p className="hint">Practise White and Black repertoires with interactive lines and challenges.</p>
        <button className="primary" onClick={()=>setSection("openings")}>Explore openings</button></article></div>
    </section></div>
}
