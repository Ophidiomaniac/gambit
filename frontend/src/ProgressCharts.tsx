import React from "react";
import type { Progress } from "./progressApi";
import { RatingChart } from "./RatingChart";
import { MoveClassChart } from "./MoveClassChart";

export function ProgressCharts({report,duration,setDuration}:{report:Progress;duration:string;setDuration:(v:string)=>void}){
  return <><div className="profile-chart-grid"><RatingChart ratings={report.ratings} duration={duration} setDuration={setDuration}/>
    <MoveClassChart counts={report.retained_labels}/></div><p className="hint">{report.rating_note}</p></>;
}

export function StudyReports({report}:{report:Progress}){
  const total=Object.values(report.phases).reduce((n,p)=>n+p.moves,0);
  return <section className="card study-reports"><h2>Study report</h2>
    <p className="hint">Your analyzed move accuracy by game phase.</p>
    <div className="overall-accuracy"><strong>Overall move accuracy</strong><span>{total?report.overall_accuracy.toFixed(1)+"%":"0%"}</span></div>
    <h3>Game phases</h3>
    <p className="hint">Book, Excellent, Best, Great, Brilliant and Tricky earn full credit. Good earns half. Older archived phase summaries may use an estimate.</p>
    <table className="phase-report-table">
      <thead><tr><th scope="col">Phase</th><th scope="col">Accuracy</th><th scope="col">Moves</th></tr></thead>
      <tbody>{(["opening","middlegame","endgame"] as const).map(name=>{
        const v=report.phases[name]??{moves:0,errors:0,correct:0};
        const accuracy=v.moves?100*v.correct/v.moves:0;
        return <tr key={name}><th scope="row">{name[0].toUpperCase()+name.slice(1)}</th>
          <td><div className="phase-accuracy"><div className="report-track accuracy-track" aria-hidden="true">
            <i style={{width:accuracy+"%"}}/></div><span>{accuracy.toFixed(1)}%</span></div></td>
          <td>{v.moves}</td></tr>;
      })}</tbody>
    </table>
  </section>;
}

export function OpeningReports({report}:{report:Progress}){
  return <section className="card opening-reports"><h2>Openings</h2>
    <p className="hint">Main opening families from your analyzed games. Win rate uses known results.</p>
    <div className="opening-report-columns">{(["white","black"] as const).map(side=>
      <section className="opening-report-group" key={side}><h4>Opening as {side}</h4>
        {report.opening_report[side].length?<table className="opening-report-table">
          <thead><tr><th>Opening</th><th>Games</th><th>W / D / L</th><th>Win rate</th></tr></thead>
          <tbody>{report.opening_report[side].map(v=>{
            const known=v.wins+v.draws+v.losses;
            return <tr key={v.name}><th scope="row">{v.name}</th><td>{v.games}</td>
              <td>{v.wins} / {v.draws} / {v.losses}</td><td>{known?(100*v.wins/known).toFixed(1)+"%":"-"}</td></tr>;
          })}</tbody></table>:<p className="empty">No analyzed openings as {side} yet.</p>}
      </section>)}</div>
  </section>;
}
