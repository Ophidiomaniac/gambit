import React, { useEffect, useState } from "react";
import { Board } from "./Board";
import { post, type BoardInfo, type Position } from "./api";

type Lesson={id:string;title:string;colour:"white"|"black";idea:string;lesson_done:boolean;challenge_done:boolean};
type State={fen:string;path:string[];history:{uci:string;san:string}[];complete:boolean;feedback:string|null;hint:string|null};
type Mode="lesson"|"challenge";
type HumanLines={elo:number;lines:{opening:string;fen:string;lines:{san:string[];uci:string[]}[]}[]};
async function request<T>(path:string,body?:unknown):Promise<T>{
  const r=await fetch("/api/openings"+path,body===undefined?undefined:{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(body)});
  if(r.status===401)window.dispatchEvent(new Event("gambit-session-expired"));
  const data=await r.json().catch(()=>({}));
  if(!r.ok)throw new Error(typeof data.detail==="string"?data.detail:"Opening request failed");
  return data as T;
}
export function OpeningsView(){
  const [catalog,setCatalog]=useState<Lesson[]>([]),[lesson,setLesson]=useState<Lesson|null>(null);
  const [mode,setMode]=useState<Mode>("lesson"),[state,setState]=useState<State|null>(null),[info,setInfo]=useState<BoardInfo|null>(null);
  const [selected,setSelected]=useState<string|null>(null),[busy,setBusy]=useState(false),[error,setError]=useState(""),[hint,setHint]=useState(false);
  const [human,setHuman]=useState<HumanLines|null>(null),[humanStatus,setHumanStatus]=useState(""),[preview,setPreview]=useState<Position[]|null>(null),[previewIndex,setPreviewIndex]=useState(0);
  const displayFen=preview?.[previewIndex]?.fen??state?.fen;
  useEffect(()=>{
    setHuman(null);setPreview(null);setPreviewIndex(0);setHumanStatus("");
    if(!lesson)return;
    let live=true;setHumanStatus("Calculating continuations…");
    fetch("/api/openings/"+lesson.id+"/maia").then(async r=>{const data=await r.json().catch(()=>({}));if(!r.ok)throw new Error("Predictions unavailable");return data as HumanLines}).then(data=>{if(live){setHuman(data);setHumanStatus("")}}).catch(e=>{if(live)setHumanStatus(e.message)});
    return ()=>{live=false};
  },[lesson?.id]);
  function refresh(){request<Lesson[]>("").then(setCatalog).catch(e=>setError(e.message))}
  useEffect(()=>{refresh()},[]);
  useEffect(()=>{
    setInfo(null);setSelected(null);
    if(!displayFen)return;
    const c=new AbortController();
    post<BoardInfo>("position",{fen:displayFen},c.signal).then(setInfo).catch(e=>{if(e.name!=="AbortError")setError(e.message)});
    return ()=>c.abort();
  },[displayFen]);
  async function start(l:Lesson,m:Mode){
    setBusy(true);setError("");setHint(false);
    try{const s=await request<State>("/"+l.id,{mode:m});setLesson(l);setMode(m);setState(s)}
    catch(e){setError((e as Error).message)}finally{setBusy(false)}
  }
  async function play(uci:string){
    if(!lesson||!state||state.complete||busy)return;
    setBusy(true);setError("");setSelected(null);
    try{const s=await request<State>("/"+lesson.id,{mode,path:state.path,move:uci});setState(s);setHint(false);if(s.complete)refresh()}
    catch(e){setError((e as Error).message)}finally{setBusy(false)}
  }
  async function showHuman(fen:string,moves:string[]){
    try{const data=await post<{positions:Position[]}>("line",{fen,moves});setPreview(data.positions);setPreviewIndex(0)}catch(e){setError((e as Error).message)}
  }
  function move(from:string,to:string){
    if(preview)return;
    const choice=info?.legal.find(m=>m.uci.slice(0,2)===from&&m.uci.slice(2,4)===to);
    if(choice)void play(choice.uci);
  }
  function select(sq:string){
    if(preview)return;
    if(selected&&info?.legal.some(m=>m.uci.slice(0,2)===selected&&m.uci.slice(2,4)===sq)){move(selected,sq);return}
    setSelected(info?.legal.some(m=>m.uci.slice(0,2)===sq)&&selected!==sq?sq:null);
  }
  return <div><div className="heading"><div><div className="eyebrow">TRAINING / OPENINGS</div><h1>Opening lessons</h1>
    <p>Learn a repertoire through guided moves, then test your recall in a challenge.</p></div></div>
    {error&&<p className="error" role="alert">{error}</p>}
    {!lesson||!state?<section className="card"><h2>Opening course</h2><p className="hint">Choose a White or Black opening. Lesson and challenge completions are tracked separately.</p>
      <div className="opening-grid">{catalog.map(l=><article className="lesson-item" key={l.id}>
        <span className="pill">Play as {l.colour}</span><h3>{l.title}</h3><p className="hint">{l.idea}</p>
        <div className="actions"><button disabled={busy} onClick={()=>void start(l,"lesson")}>{l.lesson_done?"Repeat lesson":"Start lesson"}</button>
          <button disabled={busy} onClick={()=>void start(l,"challenge")}>{l.challenge_done?"Repeat challenge":"Challenge"}</button></div>
      </article>)}</div></section>:<>
      <div className="row"><h2>{lesson.title} · {mode==="lesson"?"Lesson":"Challenge"}</h2>
        <button onClick={()=>{setLesson(null);setState(null);refresh()}}>Back to course</button></div>
      <div className="workspace"><section className="board-area">
        <Board fen={displayFen!} info={info} flipped={lesson.colour==="black"} selected={selected}
          last={preview?preview[previewIndex]?.uci??null:state.history[state.history.length-1]?.uci??null} onSelect={select} onMove={move} arrows={[]} free={false}/>
        {preview&&<div className="actions"><button onClick={()=>setPreviewIndex(Math.max(0,previewIndex-1))}>‹</button><button onClick={()=>setPreviewIndex(Math.min(preview.length-1,previewIndex+1))}>›</button><button onClick={()=>setPreview(null)}>Return to lesson</button></div>}
        <div className="actions practice-board-controls"><button disabled={busy} onClick={()=>void start(lesson,mode)}>Restart</button>
          {state.complete&&<button className="primary" onClick={()=>void start(lesson,mode==="lesson"?"challenge":"lesson")}>{mode==="lesson"?"Try challenge":"Repeat lesson"}</button>}</div>
      </section><aside className="panels"><section className="card"><h2>{state.complete?"Completed":"Your move"}</h2>
        <p>{lesson.idea}</p><p className="hint">{state.complete?"Your completion is saved.":"Play as "+lesson.colour+". The opponent replies automatically."}</p>
        {state.feedback&&<p role="status">{state.feedback}</p>}
        {!state.complete&&mode==="lesson"&&<><button onClick={()=>setHint(!hint)}>{hint?"Hide hint":"Show hint"}</button>
          {hint&&<p className="hint">Look for {state.hint??"the next move"}.</p>}</>}
        <h3>Move sequence</h3><p className="opening-history">{state.history.map((m,i)=><React.Fragment key={i}>{i>0&&" · "}{m.san}</React.Fragment>)}</p>
      </section><section className="card"><h2>Predicted continuations</h2><p className="hint">Predicted continuations from the end of each opening line{human?" at "+human.elo+" ELO":""}.</p>
        {humanStatus&&<p className="hint">{humanStatus}</p>}
        {human?.lines.map((l,i)=><div key={i}><h3>Opening line {i+1}</h3><p className="opening-history">{l.opening}</p>
          {l.lines.map((v,j)=><button className="maia-line" key={j} onClick={()=>void showHuman(l.fen,v.uci)}>Line {j+1} · {v.san.join(" ")}</button>)}</div>)}
      </section></aside></div>
    </>}
  </div>
}
