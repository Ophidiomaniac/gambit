import { useTabState } from "./tabState";
import React, { useEffect, useState } from "react";
import { libraryRequest } from "./libraryApi";
import { progressRequest, type Progress } from "./progressApi";
import { ProgressCharts, StudyReports, OpeningReports } from "./ProgressCharts";
import { TrainingProgress } from "./TrainingProgress";
import { MoveStatistics } from "./MoveStatistics";
import { indiaDay } from "./indiaTime";

type Days=Record<string,Record<string,number>>;
function kindName(kind:string){
  return ({analysis:"Board analysis",game_review:"Game reviews",
    coach_lesson:"Lessons saved",coach_review:"Lessons reviewed",coach_practice:"Coach practice",bot_game:"Bot games",
    learning_lesson_completed:"Lessons completed",pattern_completed:"Patterns studied",
    opening_lesson_completed:"Opening lessons",opening_challenge_completed:"Opening challenges",
    endgame_lesson_completed:"Endgame lessons",endgame_challenge_completed:"Endgame challenges",
    notation_puzzle_solved:"Notation exercises solved",general_puzzle_solved:"Puzzles solved"} as Record<string,string>)[kind]??kind.replaceAll("_"," ");
}
export function ActivityView({active}:{active:boolean}){
  const [days,setDays]=useState<Days>({}),[error,setError]=useState("");
  const [tip,setTip]=useState<{key:string;left:number;top:number}|null>(null);
  const [report,setReport]=useState<Progress|null>(null),[duration,setDuration]=useTabState<string>("profile-duration","30");
  useEffect(()=>{
    if(active)progressRequest().then(setReport).catch(e=>setError(e.message));
    if(active)libraryRequest<{days:Days}>("activity").then(r=>setDays(r.days)).catch(e=>setError(e.message));
    if(!active)setTip(null);
  },[active]);
  const end=Date.parse(indiaDay(new Date())+"T00:00:00Z");
  const cells=Array.from({length:90},(_,i)=>new Date(end-(89-i)*86400000).toISOString().slice(0,10));
  const padding=new Date(cells[0]+"T00:00:00Z").getUTCDay();
  const total=cells.reduce((sum,key)=>sum+Object.values(days[key]??{}).reduce((a,b)=>a+b,0),0);
  const breakdown=tip?Object.entries(days[tip.key]??{}).sort((a,b)=>b[1]-a[1]):[];
  const count=breakdown.reduce((sum,[,n])=>sum+n,0);
  function show(key:string,el:HTMLButtonElement){
    const r=el.getBoundingClientRect();
    setTip({key,left:Math.max(8,Math.min(window.innerWidth-220,r.left+r.width/2-105)),top:r.top>120?r.top-8:r.bottom+8});
  }
  return <div className="profile-view"><div className="heading"><div><div className="eyebrow">TRAINING / ACTIVITY</div><h1>Profile</h1>
    <p>Your Gambit activity, grouped by Indian Standard Time (IST).</p></div></div>
    {error&&<p className="error">{error}</p>}
    {report&&<><div className="profile-ratings"><ProgressCharts report={report} duration={duration} setDuration={setDuration}/></div>
      <MoveStatistics report={report}/>
      <div className="profile-grid"><ResultsTable results={report.game_results??[]} duration={duration}/><TrainingProgress progress={report.training_progress} notation={report.notation_progress}/></div>
      <div className="profile-grid"><StudyReports report={report}/>{Calendar()}</div><OpeningReports report={report}/></>}
    {!report&&Calendar()}
    {tip&&<div className="activity-tooltip" role="tooltip" style={{left:tip.left,top:tip.top,transform:tip.top>120?"translateY(-100%)":undefined}}>
      <strong>{tip.key} · {count} actions</strong>{breakdown.length?breakdown.map(([k,n])=><span key={k}>{kindName(k)} · {n}</span>):<span>No activity</span>}
    </div>}
  </div>;
  function Calendar(){
    const totals:Record<string,number>={};
    for(const day of cells)for(const [kind,n] of Object.entries(days[day]??{}))totals[kind]=(totals[kind]??0)+n;
    const distribution=Object.entries(totals).sort((a,b)=>b[1]-a[1]);
    return <section className="card activity-calendar"><h2>Last 90 days</h2>
      <p className="hint">Daily activity in IST. Hover or focus a square for details.</p><p className="muted">{total} recorded actions</p>
      <div className="calendar-content"><div><div className="heatmap-wrap"><div className="heatmap">
        {Array.from({length:padding},(_,i)=><span key={"pad"+i}/>)}
        {cells.map(key=>{
          const entries=Object.entries(days[key]??{}),n=entries.reduce((sum,[,v])=>sum+v,0);
          return <button key={key} type="button" className={"heat-cell level-"} style={{background:n===0?"#29363a":n<3?"#285a48":n<8?"#398061":n<20?"#4ca77d":"#78dfaa"}}
            aria-label={key+" · "+n+" actions"} onMouseEnter={e=>show(key,e.currentTarget)} onMouseLeave={()=>setTip(null)}
            onFocus={e=>show(key,e.currentTarget)} onBlur={()=>setTip(null)} onClick={e=>show(key,e.currentTarget)}/>;
        })}</div></div>
      <p className="hint">Less <span className="heat-legend">{[0,1,2,3,4].map(n=><i key={n} className={"heat-cell level-"+n}/>)}</span> More</p></div>
      <div className="action-distribution"><h3>Action breakdown</h3>{distribution.length?distribution.map(([kind,n])=><div key={kind}><span>{kindName(kind)}</span><strong>{n}</strong></div>):<p className="hint">No actions in this period.</p>}</div></div>
    </section>
  }
}

function ResultsTable({results,duration}:{results:Progress["game_results"];duration:string}){
  const today=Date.parse(indiaDay(new Date())+"T00:00:00Z");
  const selected=results.filter(r=>duration==="All"||Date.parse(indiaDay(r.date)+"T00:00:00Z")>=today-(Number(duration)-1)*86400000);
  type Row={name:string;games:typeof selected};
  function table(rows:Row[],label:string){
    return <div className="results-table-wrap"><table className="results-table">
      <thead><tr><th>{label}</th><th>Played</th><th>Win</th><th>Draw</th><th>Loss</th><th>Win rate</th></tr></thead>
      <tbody>{rows.map(({name,games})=>{
        const win=games.filter(g=>g.outcome==="win").length,draw=games.filter(g=>g.outcome==="draw").length,loss=games.filter(g=>g.outcome==="loss").length;
        const known=win+draw+loss;
        return <tr key={name}><th scope="row">{name}</th><td data-label="Played">{games.length}</td><td data-label="Win">{win}</td><td data-label="Draw">{draw}</td><td data-label="Loss">{loss}</td><td data-label="Win rate">{known?(100*win/known).toFixed(1)+"%":"-"}</td></tr>
      })}</tbody></table></div>
  }
  const platforms:Row[]=[{name:"Chess.com",games:selected.filter(g=>g.source==="chesscom")},
    {name:"Gambit",games:selected.filter(g=>g.source==="bot")},
    {name:"Total",games:selected.filter(g=>g.source==="chesscom"||g.source==="bot")}];
  const ranges:Row[]=[];
  let low=0;
  for(const high of [600,1000,1200,1500,1800,2000,2100,2300,2600]){
    const floor=low;
    ranges.push({name:floor===0?"Under "+high:floor+"-"+(high-1),games:selected.filter(g=>g.opponent_rating!=null&&g.opponent_rating>=floor&&g.opponent_rating<high)});
    low=high;
  }
  ranges.push({name:"2600+",games:selected.filter(g=>g.opponent_rating!=null&&g.opponent_rating>=2600)},
    {name:"Unknown",games:selected.filter(g=>!g.opponent_rating)});
  return <section className="card results-section"><h2>Game results</h2>
    <p className="hint">Results for the rating chart's selected duration. Win rate uses known results.</p>
    <h3>By platform</h3>{table(platforms,"Platform")}
    <h3>By opponent rating</h3><p className="hint">Results grouped by the opponent's recorded rating.</p>
    {table(ranges.filter(r=>r.games.length>0),"Opponent ELO")}
    {!selected.length&&<p className="hint">No games in this period.</p>}
  </section>
}
