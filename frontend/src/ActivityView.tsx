import React, { useEffect, useState } from "react";
import { libraryRequest } from "./libraryApi";
import { progressRequest, type Progress } from "./progressApi";
import { ProgressCharts, StudyReports } from "./ProgressCharts";
import { Walkthrough } from "./walkthrough";

type Days=Record<string,Record<string,number>>;
function dayKey(d:Date){return d.toISOString().slice(0,10)}
function kindName(kind:string){
  return ({import:"Imported games",analysis:"Board analysis",game_review:"Game reviews",
    coach_lesson:"Lessons saved",coach_review:"Lessons reviewed",coach_practice:"Coach practice"} as Record<string,string>)[kind]??kind.replaceAll("_"," ");
}
export function ActivityView({active}:{active:boolean}){
  const [days,setDays]=useState<Days>({}),[error,setError]=useState(""),[selected,setSelected]=useState("");
  const [report,setReport]=useState<Progress|null>(null);
  useEffect(()=>{
    if(active)progressRequest().then(setReport).catch(e=>setError(e.message));
    if(active)libraryRequest<{days:Days}>("activity").then(r=>setDays(r.days)).catch(e=>setError(e.message));
  },[active]);
  const today=new Date(),end=new Date(Date.UTC(today.getUTCFullYear(),today.getUTCMonth(),today.getUTCDate()));
  const first=new Date(end);first.setUTCDate(first.getUTCDate()-364);first.setUTCDate(first.getUTCDate()-first.getUTCDay());
  const cells:Date[]=[];
  for(let d=new Date(first);d<=end;d.setUTCDate(d.getUTCDate()+1))cells.push(new Date(d));
  const total=Object.values(days).reduce((sum,k)=>sum+Object.values(k).reduce((a,b)=>a+b,0),0);
  const breakdown=Object.entries(days[selected]??{}).sort((a,b)=>b[1]-a[1]);
  const count=breakdown.reduce((sum,[,n])=>sum+n,0);
  return <div><div className="heading"><div><div className="eyebrow">TRAINING / ACTIVITY</div><h1>Activity</h1>
    <p>Your recent Gambit activity, grouped by UTC day.</p></div><Walkthrough title="Activity walkthrough" steps={["Switch rating series and duration to compare progress.","Hover the calendar to inspect daily actions.","Study reports summarize opening and phase results."]}/></div>
    {report&&<><ProgressCharts report={report}/><StudyReports report={report}/></>}
    <section className="card"><div className="row"><h2>Last 365 days</h2>
      </div><p className="muted">{total} recorded actions</p>
      {error&&<p className="error">{error}</p>}
      <div className="heatmap-wrap"><div className="heatmap">{cells.map(d=>{
        const key=dayKey(d),entries=Object.entries(days[key]??{}),n=entries.reduce((sum,[,v])=>sum+v,0);
        const description=key+" · "+n+" actions"+entries.map(([k,v])=>" · "+kindName(k)+": "+v).join("");
        return <button key={key} type="button" className={"heat-cell level-"+(n===0?0:n<3?1:n<8?2:n<20?3:4)}
          aria-label={description} title={description} onMouseEnter={()=>setSelected(key)}
          onFocus={()=>setSelected(key)} onClick={()=>setSelected(key)}/>;
      })}</div></div>
      <p className="hint">Less <span className="heat-legend">{[0,1,2,3,4].map(n=><i key={n} className={"heat-cell level-"+n}/>)}</span> More</p>
      {selected&&<div className="activity-breakdown"><strong>{selected} · {count} actions</strong>
        {breakdown.map(([kind,n])=><span key={kind}>{kindName(kind)} · {n}</span>)}</div>}
    </section>
    {report&&<section className="card"><h2>Training summary</h2>
      <p>{report.recent_games.length} recent analyzed games · {report.practice.attempts} practice attempts</p>
      <p className="hint">Practice accuracy · {report.practice.attempts?Math.round(100*report.practice.correct/report.practice.attempts)+"%":"No attempts yet"}</p>
      <div className="coach-tags">{Object.entries(report.owner_labels).map(([k,v])=><span className="pill" key={k}>{k} · {v}</span>)}</div>
    </section>}
  </div>
}
