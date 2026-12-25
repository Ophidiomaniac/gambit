import React, { useState } from "react";
import type { Progress } from "./progressApi";
import { LineChart } from "./LineChart";
const names={chesscom:"Chess.com Rapid",gambit:"Gambit estimate",coach_practice:"Puzzle rating"};
export function ProgressCharts({report}:{report:Progress}){
  const [kind,setKind]=useState<keyof typeof names>("chesscom");
  const [duration,setDuration]=useState("All");
  const all=report.ratings[kind];
  const cutoff=duration==="All"?-Infinity:Date.now()-Number(duration)*86400000;
  const points=all.filter(p=>Date.parse(p.date)>=cutoff).sort((a,b)=>Date.parse(a.date)-Date.parse(b.date));
  return <section className="card rating-card"><div className="row"><h2>Rating progress</h2>
    </div>
    <div className="actions rating-tabs">{(Object.keys(names) as (keyof typeof names)[]).map(k=><button key={k}
      className={kind===k?"active":""} onClick={()=>setKind(k)}>{names[k]}</button>)}</div>
    <p className="hint">{points.length?"Latest · "+points[points.length-1].rating:"No recorded rating"}</p>
    <div className="chart-controls"><label>Duration <select value={duration} onChange={e=>setDuration(e.target.value)}>{[["7","7 days"],["30","30 days"],["90","90 days"],["365","1 year"],["All","All time"]].map(([v,l])=><option key={v} value={v}>{l}</option>)}</select></label></div>
    <LineChart points={points.map(p=>({x:Date.parse(p.date),y:p.rating,label:p.date.slice(0,10)+" · "+p.rating}))} xLabel="Date" yLabel="Rating" formatX={v=>new Date(v).toLocaleDateString(undefined,{month:"short",day:"numeric"})} formatY={v=>Math.round(v).toString()}/>
    {kind!=="chesscom"&&<p className="hint">{report.rating_note}</p>}
  </section>
}

export function StudyReports({report}:{report:Progress}){
  return <section className="card study-reports"><div className="row"><h2>Study report</h2>
    </div>
    <h3>Game phases</h3><p className="hint">Errors include inaccuracies, mistakes, misses and blunders.</p>
    {Object.entries(report.phases).map(([name,v])=><div className="report-row" key={name}>
      <span>{name}</span><div className="report-track"><i style={{width:(100*v.errors/Math.max(1,v.moves))+"%"}}/></div>
      <small>{v.errors}/{v.moves} errors</small></div>)}
    {!Object.keys(report.phases).length&&<p className="empty">Analyze a game to see phase results.</p>}
    <h3>Openings</h3>
    {Object.entries(report.openings).map(([name,v])=><div className="row report-row" key={name}>
      <span>{name}</span><small>{v.games} games · {v.wins}W {v.draws}D {v.losses}L</small></div>)}
    {!Object.keys(report.openings).length&&<p className="empty">No analyzed openings with a known name yet.</p>}
  </section>
}
