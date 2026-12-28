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
      <small>{v.moves?Math.round(100*(v.moves-v.errors)/v.moves)+"%":"-"} accuracy · {v.moves} moves</small></div>)}
    {!Object.keys(report.phases).length&&<p className="empty">Analyze a game to see phase results.</p>}
    <h3>Openings</h3><p className="hint">Main opening families from your analyzed games. Win rate uses games with a known result.</p>
    {(["white","black"] as const).map(side=><section className="opening-report-group" key={side}>
      <h4>Opening as {side}</h4>
      {report.opening_report[side].length?<table className="opening-report-table">
        <thead><tr><th>Opening</th><th>Games</th><th>W / D / L</th><th>Win rate</th></tr></thead>
        <tbody>{report.opening_report[side].map(v=>{
          const known=v.wins+v.draws+v.losses;
          return <tr key={v.name}><th scope="row">{v.name}</th><td>{v.games}</td>
            <td>{v.wins} / {v.draws} / {v.losses}</td><td>{known?(100*v.wins/known).toFixed(1)+"%":"-"}</td></tr>;
        })}</tbody>
      </table>:<p className="empty">No analyzed openings as {side} yet.</p>}
    </section>)}
  </section>
}
