import React, { useEffect, useMemo, useState } from "react";
import { Board, squares } from "./Board";
import { Piece } from "./Piece";
import { TeacherIcon } from "./TeacherIcon";
import { DifficultyBadge, type Difficulty } from "./DifficultyBadge";
import { useTabState } from "./tabState";

type Position={fen:string;san:string|null;uci:string|null};
type Step={title:string;body:string;fen:string;highlight:string|null;line:Position[]};
type Section={title:string;steps:Step[]};
type Pattern={id:string;title:string;phase:string;context:string;description:string;fen:string;
  difficulty:Difficulty;completed:number[];stage_total:number};
type Detail=Pattern & {sections:Section[];analysis_status:"ready"|"pending"|"unavailable"};

async function request<T>(path:string,body?:unknown):Promise<T>{
  const r=await fetch("/api/patterns"+path,body===undefined?undefined:
    {method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(body)});
  if(r.status===401)window.dispatchEvent(new Event("gambit-session-expired"));
  const data=await r.json().catch(()=>({}));
  if(!r.ok)throw new Error(typeof data.detail==="string"?data.detail:"Pattern request failed");
  return data as T;
}

function MiniBoard({fen}:{fen:string}){
  const pieces=squares(fen);
  return <div className="pattern-mini" aria-hidden="true">{Array.from({length:64},(_,i)=>{
    const file=i%8,rank=8-Math.floor(i/8),piece=pieces["abcdefgh"[file]+rank];
    return <span key={i} className={(file+rank)%2===1?"mini-dark":"mini-light"}>{piece&&<Piece piece={piece}/>}</span>;
  })}</div>;
}

export function CommonPatternsView(){
  const [selected,setSelected]=useTabState<string|null>("pattern-lesson",null,true);
  const [items,setItems]=useState<Pattern[]>([]),[error,setError]=useState("");
  const [phase,setPhase]=useState("All"),[search,setSearch]=useState("");
  const [refresh,setRefresh]=useState(0);
  useEffect(()=>{request<Pattern[]>("").then(setItems).catch(e=>setError(e.message))},[refresh]);
  const filtered=useMemo(()=>items.filter(p=>(phase==="All"||p.phase===phase)&&
    (p.title+" "+p.context+" "+p.description).toLowerCase().includes(search.toLowerCase().trim()))
    .sort((a,b)=>a.difficulty.level-b.difficulty.level||a.title.localeCompare(b.title)),[items,phase,search]);
  if(selected)return <PatternStudy key={selected} id={selected} onClose={()=>{setSelected(null);setRefresh(v=>v+1)}}/>;
  return <div className="course-view"><div className="heading"><div><div className="eyebrow">LEARNINGS / COMMON PATTERNS</div>
    <h1>Common patterns</h1><p>Study recurring positions across openings, middlegames and endgames.</p></div></div>
    <section className="card pattern-catalog">
      <div className="pattern-filters">
        <div className="pattern-search"><label htmlFor="pattern-search">Search positions</label><div className="pattern-search-field">
          <svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="10.5" cy="10.5" r="6.5"/><path d="m16 16 5 5"/></svg>
          <input id="pattern-search" type="search" value={search} onChange={e=>setSearch(e.target.value)} placeholder="Search a position or opening"/>
          {search&&<button type="button" aria-label="Clear search" onClick={()=>setSearch("")}>×</button>}
        </div></div>
        <label className="pattern-phase"><span>Game phase</span><select value={phase} onChange={e=>setPhase(e.target.value)}>
          {["All","Opening","Middlegame","Endgame"].map(x=><option key={x} value={x}>{x==="All"?"All phases":x}</option>)}
        </select></label>
      </div>
      {error&&<p className="error" role="alert">{error}</p>}
      <p className="pattern-count" aria-live="polite">{filtered.length} {filtered.length===1?"position":"positions"} · easiest first</p>
      <div className="pattern-grid">{filtered.map(p=><article className="pattern-card" key={p.id}>
        <div className="pattern-card-main"><MiniBoard fen={p.fen}/><div className="pattern-card-title">
          <span className="pill">{p.phase}</span><h3>{p.title}</h3><p>{p.context}</p>
        </div></div>
        <DifficultyBadge difficulty={p.difficulty}/>
        <div className="pattern-card-footer"><span>{p.completed.length} / {p.stage_total} stages</span>
          <button className="primary" onClick={()=>setSelected(p.id)}>{p.completed.length===p.stage_total?"Revisit":p.completed.length?"Resume":"Study pattern"}</button>
        </div>
      </article>)}</div>
      {!filtered.length&&!error&&<div className="pattern-empty"><p>No positions match your filters.</p>
        <button onClick={()=>{setSearch("");setPhase("All")}}>Clear filters</button></div>}
    </section></div>;
}

function PatternStudy({id,onClose}:{id:string;onClose:()=>void}){
  const [cursor,setCursor]=useTabState<{stage:number;step:number}>("pattern-cursor:"+id,{stage:0,step:0});
  const [data,setData]=useState<Detail|null>(null),[error,setError]=useState(""),[busy,setBusy]=useState(false);
  const [ply,setPly]=useState(0),[retryCount,setRetryCount]=useState(0);
  useEffect(()=>{
    let live=true;
    let timer:number|undefined;
    const load=()=>request<Detail>("/"+id).then(d=>{
      if(!live)return;
      setData(d);
      if(d.analysis_status==="pending")timer=window.setTimeout(()=>void load(),5000);
    }).catch(e=>{if(live)setError(e.message)});
    void load();
    return()=>{live=false;if(timer!==undefined)clearTimeout(timer)};
  },[id,retryCount]);
  const stage=Math.max(0,Math.min(9,cursor.stage)),section=data?.sections[stage];
  const index=Math.max(0,Math.min(cursor.step,(section?.steps.length??1)-1)),step=section?.steps[index];
  useEffect(()=>{setPly(0)},[stage,index]);
  async function next(){
    if(!section||!step)return;
    if(index+1<section.steps.length){setCursor({stage,step:index+1});return}
    setBusy(true);setError("");
    try{
      const r=await request<{completed:number[]}>("/"+id+"/progress",{stage});
      setData(old=>old?{...old,completed:r.completed}:old);
      if(stage<9)setCursor({stage:stage+1,step:0});
    }catch(e){setError((e as Error).message)}finally{setBusy(false)}
  }
  function previous(){
    if(index>0)setCursor({stage,step:index-1});
    else if(stage>0)setCursor({stage:stage-1,step:Math.max(0,(data?.sections[stage-1].steps.length??1)-1)});
  }
  async function retry(){
    try{await request("/"+id+"/retry",{});setError("");setRetryCount(v=>v+1)}catch(e){setError((e as Error).message)}
  }
  if(!data||!section)return <section className="card"><button onClick={onClose}>← All patterns</button><p>{error||"Loading pattern…"}</p></section>;
  const frame=step?.line[Math.min(ply,Math.max(0,step.line.length-1))];
  return <div className="course-view">
    <div className="course-title"><div><div className="eyebrow">COMMON PATTERNS / {data.phase.toUpperCase()}</div><h2>{data.title}</h2></div>
      <button onClick={onClose}>← All patterns</button></div>
    {error&&<p className="error" role="alert">{error}</p>}
    <div className="course-layout"><section className="course-board">
      <div className="course-board-title"><strong>{section.title}</strong><span>{stage<5?"White":"Black"} perspective</span></div>
      <Board fen={frame?.fen??step?.fen??data.fen} info={null} flipped={stage>=5} selected={null}
        last={frame?.uci??null} focusSquare={ply?frame?.uci?.slice(2,4)??null:step?.highlight}
        onSelect={()=>{}} onMove={()=>{}} arrows={[]} free={false}/>
      {!!step&&step.line.length>1&&<div className="actions course-controls">
        <button disabled={!ply} onClick={()=>setPly(v=>v-1)}>← Previous move</button>
        <span className="hint">{ply?frame?.san:"Start"} · {ply}/{step.line.length-1}</span>
        <button disabled={ply>=step.line.length-1} onClick={()=>setPly(v=>v+1)}>Next move →</button></div>}
      <p className="hint">Purple highlights the piece discussed by the coach.</p>
    </section><aside className="course-side">
      <section className="card course-stages"><h3>Study stages</h3><p className="hint">{data.completed.length} / 10 completed</p>
        <div className="step-progress"><div style={{width:data.completed.length*10+"%"}}/></div>
        {[0,1].map(side=><details key={side} open={Math.floor(stage/5)===side}><summary>{side?"Black":"White"} perspective</summary>
          <div className="stage-list">{data.sections.slice(side*5,side*5+5).map((s,j)=>{const i=side*5+j;
            return <button key={i} className={stage===i?"active":""} onClick={()=>setCursor({stage:i,step:0})}>
              <span>{data.completed.includes(i)?"✓":i+1}</span>{s.title.split(" · ")[1]}</button>})}</div></details>)}
      </section>
      <section className="card course-coach"><div className="course-coach-head"><TeacherIcon/><h3>Coach</h3></div>
        {step?<><p className="hint">Step {index+1} / {section.steps.length}</p>
          <h4>{step.title}</h4><p>{step.body}</p>
          {section.steps.length>1&&<label className="study-chapter-select">Jump to step
            <select value={index} onChange={e=>setCursor({stage,step:Number(e.target.value)})}>
              {section.steps.map((s,i)=><option key={i} value={i}>{s.title}</option>)}</select></label>}
          <div className="actions"><button disabled={stage===0&&index===0} onClick={previous}>← Previous step</button>
            <button className="primary" disabled={busy} onClick={()=>void next()}>
              {stage===9&&index===section.steps.length-1?"Finish study":"Next step →"}</button></div>
        </>:<><p className="hint">{data.analysis_status==="unavailable"?"Engine analysis is unavailable.":"Stockfish is preparing candidate lines…"}</p>
          {data.analysis_status==="unavailable"&&<button onClick={()=>void retry()}>Retry analysis</button>}</>}
        {stage===9&&data.completed.includes(9)&&<button onClick={onClose}>Back to patterns</button>}
      </section>
    </aside></div>
  </div>;
}
