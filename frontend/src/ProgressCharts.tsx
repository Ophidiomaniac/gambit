import React from "react";
import type { Progress } from "./progressApi";
import { RatingChart } from "./RatingChart";

export function ProgressCharts({report}:{report:Progress}){
  return <><RatingChart ratings={report.ratings}/><p className="hint">{report.rating_note}</p></>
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
