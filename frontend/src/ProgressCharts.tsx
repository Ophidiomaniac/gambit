import React from "react";
import type { Progress } from "./progressApi";
import { RatingChart } from "./RatingChart";

export function ProgressCharts({report,duration,setDuration}:{report:Progress;duration:string;setDuration:(v:string)=>void}){
  return <><RatingChart ratings={report.ratings} duration={duration} setDuration={setDuration}/><p className="hint">{report.rating_note}</p></>
}

export function StudyReports({report}:{report:Progress}){
  return <section className="card study-reports"><div className="row"><h2>Study report</h2>
    </div>
    <p className="hint">See how consistently you played in each phase and how your openings performed.</p>
    <h3>Game phases</h3><p className="hint">Accuracy is the share of your analyzed moves without an inaccuracy, mistake, miss or blunder.</p>
    {Object.entries(report.phases).map(([name,v])=><div className="report-row" key={name}>
      <span>{name}</span><div className="report-track accuracy-track"><i style={{width:(100*(v.moves-v.errors)/Math.max(1,v.moves))+"%"}}/></div>
      <small>{v.moves?Math.round(100*(v.moves-v.errors)/v.moves)+"%":"—"} accuracy · {v.moves} moves</small></div>)}
    {!Object.keys(report.phases).length&&<p className="empty">Analyze a game to see phase results.</p>}
    <h3>Openings</h3><p className="hint">Results from your analyzed games, shown as wins, draws and losses.</p>
    {Object.entries(report.openings).map(([name,v])=><div className="row report-row" key={name}>
      <span>{name}</span><small>{v.games} games · {v.wins}W {v.draws}D {v.losses}L</small></div>)}
    {!Object.keys(report.openings).length&&<p className="empty">No analyzed openings with a known name yet.</p>}
  </section>
}
