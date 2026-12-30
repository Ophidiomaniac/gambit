import React, { useEffect, useRef, useState } from "react";
import type { InsightCue } from "./Board";
import { TeacherIcon } from "./TeacherIcon";
import { SavedCoachText } from "./SavedCoachText";

export type BoardInsight=InsightCue & {kind:string;text:string;path:string[]};
export type InsightOption={title:string;moves:string[];insights:BoardInsight[]};
export type BoardReview={played:InsightOption[];alternatives:InsightOption[];use_llm:boolean};

export function BoardCoach({data,ply,onInsight,onLine,exploration=false}:{data:BoardReview;ply:number;exploration?:boolean;
  onInsight:(insight:BoardInsight)=>void;onLine:(line:InsightOption)=>void}){
  const [section,setSection]=useState<"played"|"alternatives">("played");
  const [option,setOption]=useState(0),[step,setStep]=useState(0);
  const callback=useRef(onInsight);callback.current=onInsight;
  const timer=useRef<ReturnType<typeof setTimeout>|undefined>(undefined);
  const paused=useRef(false);
  const options=data[section],line=options[option],insight=line?.insights[step];
  useEffect(()=>{
    paused.current=false;
    if(insight)callback.current(insight);
  },[insight]);
  useEffect(()=>{
    function complete(e:Event){
      const d=(e as CustomEvent<{element:Element;spoken:boolean}>).detail;
      if(!d?.spoken||!d.element.closest(".board-insight-coach")||paused.current)return;
      clearTimeout(timer.current);
      if(step+1<(line?.insights.length??0))timer.current=setTimeout(()=>setStep(s=>s+1),400);
    }
    function pause(){paused.current=true;clearTimeout(timer.current)}
    window.addEventListener("gambit-coach-narration-complete",complete);
    window.addEventListener("gambit-board-coach-pause",pause);
    return ()=>{clearTimeout(timer.current);window.removeEventListener("gambit-coach-narration-complete",complete);
      window.removeEventListener("gambit-board-coach-pause",pause)};
  },[step,line]);
  function selectSection(s:"played"|"alternatives",i=0){
    clearTimeout(timer.current);paused.current=false;setSection(s);setOption(i);setStep(0);
  }
  function go(n:number){clearTimeout(timer.current);paused.current=false;setStep(Math.max(0,Math.min(n,(line?.insights.length??1)-1)))}
  return <section className="card coach-panel board-insight-coach">
    <h2><TeacherIcon/> Coach · {exploration?"Exploration":"Board insights"}</h2>
    <p className="hint">Verified board observations. Exchange estimates consider captures on one square.</p>
    {!exploration&&<><div className="coach-option-tabs">
      <button className={section==="played"?"primary":""} onClick={()=>selectSection("played")}>Played</button>
      <button disabled={!data.alternatives.length} className={section==="alternatives"?"primary":""}
        onClick={()=>selectSection("alternatives")}>Alternatives</button>
    </div>
    <div className="coach-option-tabs">{options.map((o,i)=><button key={i} className={i===option?"active":""}
      onClick={()=>selectSection(section,i)}>{section==="played"?"Reply line "+(i+1):o.title}</button>)}</div></>}
    {insight?<><p className="hint">Insight {step+1} / {line.insights.length}</p>
      <SavedCoachText key={ply+":"+section+":"+option+":"+step} id={"board-insight:"+ply+":"+section+":"+option+":"+step+":"+insight.text} className="lesson-content" text={insight.text}/>
      <div className="coach-navigation">
        {!exploration&&<button onClick={()=>{paused.current=true;clearTimeout(timer.current);onLine(line)}}>Show line on board</button>}
        <button disabled={!step} onClick={()=>go(step-1)}>Previous</button>
        <button className="primary" disabled={step>=line.insights.length-1} onClick={()=>go(step+1)}>Next</button>
      </div></>:<p className="hint">No verified observations for this move.</p>}
  </section>;
}
