import React, { useEffect, useState } from "react";
import { coachRequest, tagName } from "./coachApi";
import { progressRequest, type Progress } from "./progressApi";
import { StudyReports } from "./ProgressCharts";
import { labels, quality, symbols } from "./classifications";
import { Walkthrough } from "./walkthrough";

export function CoachView({openReview,openPractice}:{openReview:(gameId:number,analysisId:number,ply:number)=>void;openPractice:(tag:string)=>void}){
  const [counts,setCounts]=useState<Record<string,number>>({}),[report,setReport]=useState<Progress|null>(null);
  const [error,setError]=useState("");
  useEffect(()=>{
    let live=true;
    Promise.all([coachRequest<Record<string,number>>("weaknesses"),progressRequest()])
      .then(([c,r])=>{if(live){setCounts(c);setReport(r)}}).catch(e=>{if(live)setError(e.message)});
    return ()=>{live=false};
  },[]);
  return <div><div className="heading"><div><div className="eyebrow">TRAINING / COACH</div><h1>Coach</h1>
    <p>Review your games, practise key positions and track recurring patterns.</p></div>
    <Walkthrough title="Coach walkthrough" steps={["Choose a weakness or practice all positions.","Practice on the board using shuffled positions from your analyzed games.","Open a recent game to review its coaching steps.","Study reports summarize opening and phase results."]}/></div>
    {error&&<p className="error">{error}</p>}
    <section className="card"><div className="row"><h2>Weakness report</h2>
      </div>
      <p className="hint">Patterns in your moves across the latest analysis of each game.</p>
      <div className="coach-tags practice-filters"><button className="primary compact" onClick={()=>openPractice("all")}>Practice all positions</button>
      {Object.entries(counts).sort((a,b)=>b[1]-a[1]).map(([t,n])=>
        <button className="pill" key={t} onClick={()=>openPractice(t)}>{tagName(t)} · {n}</button>)}</div>
      {!Object.keys(counts).length&&<p className="empty">Analyze games to build your report.</p>}
    </section>
    {report&&<>
      <section className="card coach-lessons"><div className="row"><h2>Recent analyzed games</h2><span className="pill">{Math.min(10,report.recent_games.length)}</span></div>
        {!report.recent_games.length&&<p className="empty">Analyze a library game to see it here.</p>}
        <div className="recent-games-grid">{report.recent_games.slice(0,10).map(g=><article className="lesson-item recent-game-card" key={g.analysis_id}>
          <div className="row"><strong>{g.white} vs {g.black}</strong><button onClick={()=>openReview(g.game_id,g.analysis_id,0)}>Open review</button></div>
          <p className="hint">{g.finished_at?.slice(0,10)} · {Object.values(g.labels).reduce((a,b)=>a+b,0)} moves</p>
        </article>)}</div>
      </section>
      <section className="card"><h2>Move quality overview</h2><div className="coach-tags">
        {labels.map(l=><span key={l} className={quality(l)}>{symbols[l]} {l} · {report.owner_labels[l]??0}</span>)}</div>
        <p className="hint">{report.practice.correct} correct out of {report.practice.attempts} practice attempts.</p></section>
      <StudyReports report={report}/>
    </>}
  </div>
}
