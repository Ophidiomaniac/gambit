import { CourseCompletionBadge } from "./CourseCompletionBadge";
import { CourseBackLinks } from "./LearningNav";
import React, { useEffect, useMemo, useState } from "react";
import { Board, squares, type InsightCue } from "./Board";
import {MasterclassMoveInsight} from "./MasterclassMoveInsight";
import { Piece } from "./Piece";
import { TeacherIcon } from "./TeacherIcon";
import { DifficultyBadge, type Difficulty } from "./DifficultyBadge";
import { useTabState } from "./tabState";
import { VideoPlaylist, type LessonVideo } from "./VideoPlaylist";

type Position={fen:string;san:string|null;uci:string|null};
type Step={title:string;body:string;fen:string;highlight:string|null;line:Position[];videos?:LessonVideo[]};
type Section={title:string;group?:string;steps:Step[]};
type Pattern={id:string;title:string;phase:string;context:string;description:string;fen:string;
  difficulty:Difficulty;completed:number[];stage_total:number;pinned:boolean};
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
    .sort((a,b)=>Number(b.pinned)-Number(a.pinned)||a.difficulty.level-b.difficulty.level||a.title.localeCompare(b.title)),[items,phase,search]);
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
      <div className="pattern-grid">{filtered.map(p=><article className={"pattern-card"+(p.pinned?" pinned-pattern":"")+(p.completed.length===p.stage_total?" course-finished":"")} key={p.id}>
        <CourseCompletionBadge complete={p.completed.length===p.stage_total}/>
        <div className="pattern-card-main"><MiniBoard fen={p.fen}/><div className="pattern-card-title">
          <div className="pattern-card-labels"><span className="pill">{p.phase}</span>{p.pinned&&<span className="pin-indicator" title="Pinned lesson" aria-label="Pinned lesson"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="m15 4 5 5-4 1-4 4-1 5-2-2 1-5 4-4zM4 20l6-6"/></svg>Pinned</span>}</div><h3>{p.title}</h3><p>{p.context}</p>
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
  const [studyCue,setStudyCue]=useState<InsightCue|null>(null);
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
  const stage=Math.max(0,Math.min((data?.sections.length??1)-1,cursor.stage)),section=data?.sections[stage];
  const stageGroups=useMemo(()=>{
    if(!data)return [];
    const groups:{title:string;indices:number[]}[]=[];
    data.sections.forEach((s,i)=>{
      const title=s.group??(s.title.startsWith("White ·")?"White perspective":s.title.startsWith("Black ·")?"Black perspective":s.title==="Optional videos"?"Optional videos":s.title.split(" · ")[0]);
      let group=groups.find(g=>g.title===title);
      if(!group){group={title,indices:[]};groups.push(group)}
      group.indices.push(i);
    });
    return groups;
  },[data]);
  const index=Math.max(0,Math.min(cursor.step,(section?.steps.length??1)-1)),step=section?.steps[index];
  useEffect(()=>{setPly(0);setStudyCue(null)},[stage,index]);
  useEffect(()=>{setStudyCue(null)},[ply]);
  async function next(){
    if(!section||!step)return;
    if(index+1<section.steps.length){setCursor({stage,step:index+1});return}
    setBusy(true);setError("");
    try{
      const r=await request<{completed:number[]}>("/"+id+"/progress",{stage});
      setData(old=>old?{...old,completed:r.completed}:old);
      if(stage<(data?.sections.length??1)-1)setCursor({stage:stage+1,step:0});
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
      <CourseBackLinks onClose={onClose} label="All patterns"/></div>
    {error&&<p className="error" role="alert">{error}</p>}
    <div className="course-layout"><section className="course-board">
      <div className="course-board-title"><strong>{section.title.replace(/^\d{2} · /,"")}</strong><span>{section.group??(section.title.startsWith("White ·")?"White perspective":section.title.startsWith("Black ·")?"Black perspective":step?.videos?"Optional viewing":"Study position")}</span></div>
      <Board fen={frame?.fen??step?.fen??data.fen} info={null} flipped={section.title.startsWith("Black ·")} selected={null}
        last={frame?.uci??null} focusSquare={ply?frame?.uci?.slice(2,4)??null:step?.highlight}
        onSelect={()=>{}} onMove={()=>{}} arrows={[]} insightCue={studyCue} free={false}/>
      {!!step&&step.line.length>1&&<div className="actions course-controls">
        <button disabled={!ply} onClick={()=>setPly(v=>v-1)}>← Previous move</button>
        <span className="hint">{ply?frame?.san:"Start"} · {ply}/{step.line.length-1}</span>
        <button disabled={ply>=step.line.length-1} onClick={()=>setPly(v=>v+1)}>Next move →</button></div>}
          {!step?.videos&&<p className="hint">Purple highlights the piece discussed by the coach.</p>}
    </section><aside className="course-side">
      <section className="card course-stages"><h3>Study stages</h3><p className="hint">{data.completed.length} / {data.stage_total} completed</p>
        <div className="step-progress"><div style={{width:data.completed.length/data.stage_total*100+"%"}}/></div>
        {stageGroups.map(group=><details key={group.title} open={group.indices.includes(stage)}><summary>{group.title}</summary>
          <div className="stage-list">{group.indices.map(i=>{const s=data.sections[i];
            return <button key={i} className={stage===i?"active":""} onClick={()=>setCursor({stage:i,step:0})}>
              <span>{data.completed.includes(i)?"✓":i+1}</span>{s.title.replace(/^\d{2} · /,"").replace(/^(White|Black) · /,"")}</button>})}</div></details>)}
      </section>
      <section className="card course-coach"><div className="course-coach-head"><TeacherIcon/><h3>Coach</h3></div>
        {step?<><p className="hint">Step {index+1} / {section.steps.length}</p>
          <div data-coach-speech><h4>{step.title}</h4><p>{step.body}</p></div>
          {ply>0&&step.line[ply-1]&&frame?.uci&&<MasterclassMoveInsight
            key={stage+":"+index+":"+ply} fen={step.line[ply-1].fen} uci={frame.uci} onCue={setStudyCue}/>}
          {step.videos&&<VideoPlaylist videos={step.videos}/>}
          {section.steps.length>1&&<label className="study-chapter-select">Jump to step
            <select value={index} onChange={e=>setCursor({stage,step:Number(e.target.value)})}>
              {section.steps.map((s,i)=><option key={i} value={i}>{s.title}</option>)}</select></label>}
          <div className="actions"><button disabled={stage===0&&index===0} onClick={previous}>← Previous step</button>
            <button className="primary" disabled={busy} onClick={()=>void next()}>
              {stage===data.sections.length-1&&index===section.steps.length-1?"Finish study":"Next step →"}</button></div>
        </>:<><p className="hint">{data.analysis_status==="unavailable"?"Engine analysis is unavailable.":"Stockfish is preparing candidate lines…"}</p>
          {data.analysis_status==="unavailable"&&<button onClick={()=>void retry()}>Retry analysis</button>}</>}
        {stage===data.sections.length-1&&data.completed.includes(stage)&&<button onClick={onClose}>Back to patterns</button>}
      </section>
    </aside></div>
  </div>;
}
