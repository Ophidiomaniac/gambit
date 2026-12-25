import React, { useState } from "react";
import type { Progress, RatingPoint } from "./progressApi";
import { Walkthrough } from "./walkthrough";

const names={chesscom:"Chess.com Rapid",gambit:"Gambit estimate",coach_practice:"Coach practice"};
function Chart({points}:{points:RatingPoint[]}){
  if(!points.length)return <p className="empty">No rating data yet.</p>;
  const min=Math.min(...points.map(p=>p.rating))-30,max=Math.max(...points.map(p=>p.rating))+30;
  const first=Date.parse(points[0].date),last=Date.parse(points[points.length-1].date);
  const x=(i:number)=>12+(Date.parse(points[i].date)-first)*576/Math.max(1,last-first),y=(v:number)=>106-(v-min)*92/(max-min);
  return <svg className="rating-chart" viewBox="0 0 600 120" role="img" aria-label="Rating over time">
    <polyline points={points.map((p,i)=>x(i)+","+y(p.rating)).join(" ")} fill="none" stroke="#72d7ae" strokeWidth="2"/>
    {points.map((p,i)=><circle key={i} cx={x(i)} cy={y(p.rating)} r="3" fill="#91e7ca"><title>{p.date.slice(0,10)} · {p.rating}</title></circle>)}
  </svg>
}
export function ProgressCharts({report}:{report:Progress}){
  const [kind,setKind]=useState<keyof typeof names>("chesscom");
  const points=report.ratings[kind];
  return <section className="card rating-card"><div className="row"><h2>Rating progress</h2>
    <Walkthrough title="Rating progress" steps={["Chess.com points come from imported Rapid games.","Gambit and coach practice ratings are provisional estimates updated after practice.","Switch between series to compare progress."]}/></div>
    <div className="actions rating-tabs">{(Object.keys(names) as (keyof typeof names)[]).map(k=><button key={k}
      className={kind===k?"active":""} onClick={()=>setKind(k)}>{names[k]}</button>)}</div>
    <p className="hint">{points.length?"Latest · "+points[points.length-1].rating:"No recorded rating"}</p>
    <Chart points={points}/>
    {kind!=="chesscom"&&<p className="hint">{report.rating_note}</p>}
  </section>
}

export function StudyReports({report}:{report:Progress}){
  return <section className="card study-reports"><div className="row"><h2>Study report</h2>
    <Walkthrough title="Study report" steps={["Phase accuracy uses your analyzed moves.","Opening results include games with a known opening and colour.","Small samples can be misleading."]}/></div>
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
