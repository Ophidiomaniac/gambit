import React, { useEffect, useState } from "react";
import { CoachPractice } from "./CoachPractice";
import { coachRequest, tagName, type CoachSession, type Lesson } from "./coachApi";

export function CoachPanel({analysisId,ply}:{analysisId:number;ply:number}){
  const [session,setSession]=useState<CoachSession|null>(null),[question,setQuestion]=useState("");
  const [busy,setBusy]=useState(false),[error,setError]=useState("");
  const path="reviews/"+analysisId+"/moves/"+ply;
  useEffect(()=>{
    let live=true;
    coachRequest<CoachSession>(path).then(s=>{if(live)setSession(s)}).catch(e=>{if(live)setError(e.message)});
    return ()=>{live=false};
  },[path]);
  async function ask(text:string){
    if(!text.trim()||busy)return;
    setBusy(true);setError("");
    try{
      setSession(await coachRequest<CoachSession>(path+"/messages",{question:text.trim()}));
      setQuestion("");
    }catch(e){setError((e as Error).message)}finally{setBusy(false)}
  }
  async function save(){
    setBusy(true);setError("");
    try{
      await coachRequest(path+"/lesson",{});
      setSession(await coachRequest<CoachSession>(path));
    }catch(e){setError((e as Error).message)}finally{setBusy(false)}
  }
  return <section className="card coach-panel">
    <div className="row"><h2>Gambit Coach</h2><span className="pill">Local LLM</span></div>
    <p className="hint">Discuss this saved move using its Stockfish analysis.</p>
    {session&&<>
      <details className="coach-evidence"><summary>Position evidence</summary>
        <p className="hint">Played: {session.evidence.move}
          {session.evidence.played_is_top_engine_move?" · Top engine choice":""}</p>
        {session.evidence.best_move_facts&&<p className="hint">Engine alternative: {session.evidence.best_move_facts.san}
          {" · "}{session.evidence.best_move_facts.piece} from {session.evidence.best_move_facts.from} to {session.evidence.best_move_facts.to}</p>}
        {session.evidence.lines[0]&&<p className="hint">Top line: {session.evidence.lines[0].san.slice(0,6).join(" ")}</p>}
        {session.evidence.reply&&<p className="hint">After the played move: {session.evidence.reply.san.slice(0,4).join(" ")}</p>}
      </details>
      {busy&&<p className="hint" role="status">Coach is analysing the position…</p>}
      <div className="coach-tags">{session.evidence.tags.filter(t=>t!=="forced").map(t=><span key={t} className="pill">{tagName(t)}</span>)}</div>
      {session.messages.length>0&&<div className="coach-chat">{session.messages.map(m=><div key={m.id} className={"coach-message "+m.role}>
        <strong>{m.role==="user"?"You":"Coach"}</strong><p>{m.content}</p></div>)}</div>}
      {!session.messages.length&&<button className="primary" disabled={busy} onClick={()=>void ask("Explain this move and what I should learn from it.")}>Explain this move</button>}
      <form className="coach-form" onSubmit={e=>{e.preventDefault();void ask(question)}}>
        <textarea aria-label="Ask the coach" placeholder="Ask about this position…" maxLength={1000} rows={2}
          value={question} onChange={e=>setQuestion(e.target.value)}/>
        <div className="actions"><button className="primary" disabled={busy||!question.trim()}>{busy?"Working…":"Ask coach"}</button>
          {!!session.messages.length&&<button type="button" disabled={busy||session.saved} onClick={()=>void save()}>{session.saved?"Lesson saved":"Save lesson"}</button>}</div>
      </form>
    </>}
    {error&&<p className="error" role="alert">{error}</p>}
  </section>
}

export function CoachView({openReview}:{openReview:(gameId:number,analysisId:number,ply:number)=>void}){
  const [lessons,setLessons]=useState<Lesson[]>([]),[counts,setCounts]=useState<Record<string,number>>({});
  const [error,setError]=useState(""),[expanded,setExpanded]=useState<number|null>(null);
  const [practice,setPractice]=useState<string|null>(null);
  async function load(){
    const [l,c]=await Promise.all([coachRequest<Lesson[]>("lessons"),coachRequest<Record<string,number>>("weaknesses")]);
    setLessons(l);setCounts(c);
  }
  useEffect(()=>{void load().catch(e=>setError(e.message))},[]);
  async function review(id:number){
    try{await coachRequest("lessons/"+id+"/review",{});await load()}catch(e){setError((e as Error).message)}
  }
  const due=lessons.filter(l=>new Date(l.due_at+"Z").getTime()<=Date.now()).length;
  return <div><div className="heading"><div><div className="eyebrow">TRAINING / COACH</div><h1>Coach</h1>
    <p>Review lessons and patterns from your saved game analyses.</p></div></div>
    {error&&<p className="error">{error}</p>}
    <section className="card"><h2>Weakness report</h2><p className="hint">Your moves in the latest completed analysis of each game. Tactical clues are candidates for review.</p>
      {Object.keys(counts).length?<div className="coach-tags">{Object.entries(counts).sort((a,b)=>b[1]-a[1]).map(([t,n])=><button className="pill" key={t} onClick={()=>setPractice(t)}>{tagName(t)} · {n} · Practice</button>)}</div>:<p className="empty">Analyse a game with a known playing colour to build this report.</p>}</section>
    {practice&&<CoachPractice key={practice} tag={practice} close={()=>setPractice(null)}/>}
    <section className="card coach-lessons"><div className="row"><h2>Saved lessons</h2><span className="pill">{due} due</span></div>
      {!lessons.length&&<p className="empty">Open a saved game review, ask the coach about a move, and save a lesson.</p>}
      {lessons.map(l=><article key={l.id} className="lesson-item">
        <div className="row"><strong>Analysis #{l.analysis_id} · Ply {l.ply}</strong><span className="hint">Due {l.due_at.slice(0,10)}</span></div>
        <div className="coach-tags">{l.tags.map(t=><span className="pill" key={t}>{tagName(t)}</span>)}</div>
        <div className="actions"><button onClick={()=>setExpanded(expanded===l.id?null:l.id)}>{expanded===l.id?"Hide lesson":"Read lesson"}</button>
          <button onClick={()=>openReview(l.game_id,l.analysis_id,l.ply)}>Open position</button>
          <button onClick={()=>void review(l.id)}>Mark reviewed</button></div>
        {expanded===l.id&&<p className="lesson-content">{l.content}</p>}
      </article>)}
    </section>
  </div>
}
