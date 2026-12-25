import React, { useEffect, useState } from "react";
import { libraryRequest } from "./libraryApi";
import { progressRequest, type Progress } from "./progressApi";
import { ProgressCharts, StudyReports } from "./ProgressCharts";
import { TrainingProgress } from "./TrainingProgress";

type Days=Record<string,Record<string,number>>;
function dayKey(d:Date){return d.toISOString().slice(0,10)}
function kindName(kind:string){
  return ({import:"Imported games",analysis:"Board analysis",game_review:"Game reviews",
    coach_lesson:"Lessons saved",coach_review:"Lessons reviewed",coach_practice:"Coach practice",bot_game:"Bot games"} as Record<string,string>)[kind]??kind.replaceAll("_"," ");
}
export function ActivityView({active}:{active:boolean}){
  const [days,setDays]=useState<Days>({}),[error,setError]=useState(""),[selected,setSelected]=useState("");
  const [report,setReport]=useState<Progress|null>(null),[duration,setDuration]=useState("30");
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
  return <div className="profile-view"><div className="heading"><div><div className="eyebrow">TRAINING / ACTIVITY</div><h1>Profile</h1>
    <p>Your recent Gambit activity, grouped by UTC day.</p></div></div>
    {report&&<><ResultsTable results={report.game_results??[]} duration={duration}/><ProgressCharts report={report} duration={duration} setDuration={setDuration}/><StudyReports report={report}/><TrainingProgress progress={report.training_progress}/></>}
    <section className="card"><div className="row"><h2>Last 365 days</h2>
      </div><p className="hint">Each square shows recorded actions for one UTC day. Select a day to see its breakdown.</p><p className="muted">{total} recorded actions</p>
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
  </div>
}

function ResultsTable({results,duration}:{results:Progress["game_results"];duration:string}){
  const today=Date.parse(new Date().toISOString().slice(0,10)+"T00:00:00Z");
  const selected=results.filter(r=>duration==="All"||Date.parse(r.date.slice(0,10)+"T00:00:00Z")>=today-(Number(duration)-1)*86400000);
  const wins=selected.filter(r=>r.outcome==="win").length, losses=selected.filter(r=>r.outcome==="loss").length, draws=selected.filter(r=>r.outcome==="draw").length;
  const known=wins+losses+draws;
  return <section className="card"><h2>Game results</h2><p className="hint">Results for the rating chart's selected duration. Win rate uses games with a known result.</p>
    <div className="result-sources">{[["Chess.com","chesscom"],["Gambit bots","bot"],["Other","other"]].map(([label,key])=><span key={key}>{label} · {selected.filter(r=>key==="other"?r.source!=="chesscom"&&r.source!=="bot":r.source===key).length}</span>)}</div>
    <table className="results-table"><thead><tr><th>Games played</th><th>Wins</th><th>Draws</th><th>Losses</th><th>Win rate</th></tr></thead>
      <tbody><tr><td>{selected.length}</td><td>{wins}</td><td>{draws}</td><td>{losses}</td><td>{known?(100*wins/known).toFixed(1)+"%":"—"}</td></tr></tbody></table></section>
}
