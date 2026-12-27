import { useAdvanceShortcut } from "./useAdvanceShortcut";
import React, { useEffect, useRef, useState } from "react";
import { Board } from "./Board";
import { PuzzleSuccess } from "./PuzzleSuccess";
import { sound, unlockAudio } from "./study";
import { NotationTutorial } from "./NotationTutorial";
import { post, type BoardInfo } from "./api";

type Kind="square"|"move"|"capture"|"check"|"mate"|"disambiguation"|"castle"|"promotion"|"en_passant"|"sequence";
type Exercise={id:number;kind:Kind;fen:string;prompt:string;status:"active"|"correct"|"wrong";
  rating:number;rating_before:number;rating_change:number|null;time_limit:number|null;elapsed_ms:number;
  repeat_count:number;solves_after:number;max_solves:number;answer:string|null;explanation:string|null;
  sans:string[];ply:number;last_uci:string|null;updates?:{fen:string;uci:string;san:string}[]};
type Inventory={total:number;seen:number;solved:number;mastered:number;available:number};
type Stats={rating:number;completed:number;correct:number;active:Exercise|null;inventory:Inventory};
const names:Record<Kind,string>={square:"Find a square",move:"Read a move",capture:"Read a capture",
  check:"Find a check",mate:"Find a mate",disambiguation:"Identify the right piece",
  castle:"Read castling",promotion:"Read a promotion",en_passant:"Read en passant",sequence:"Read a sequence"};
const instruction:Record<Kind,string>={square:"Click the square named below.",move:"Play the move written below.",
  capture:"Play the capture written below.",check:"Play the checking move written below.",
  mate:"Play the checkmating move written below.",disambiguation:"Use the extra letter or number to choose the right piece.",
  castle:"Play the king’s castling move.",promotion:"Play the pawn move and choose its promotion piece.",
  en_passant:"Play the pawn capture written below.",sequence:"Play the highlighted move in the sequence."};

async function api<T>(path:string,body?:unknown):Promise<T>{
  const r=await fetch("/api/notation/"+path,body===undefined?undefined:{
    method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(body)});
  if(r.status===401)window.dispatchEvent(new Event("gambit-session-expired"));
  const data=await r.json().catch(()=>({}));
  if(!r.ok)throw new Error(typeof data.detail==="string"?data.detail:"Notation training failed");
  return data as T;
}

export function NotationTraining(){
  const [stats,setStats]=useState<Stats|null>(null),[exercise,setExercise]=useState<Exercise|null>(null);
  const [tutorial,setTutorial]=useState(false),[busy,setBusy]=useState(false),[error,setError]=useState("");
  const [selected,setSelected]=useState<string|null>(null),[info,setInfo]=useState<BoardInfo|null>(null);
  const [promotion,setPromotion]=useState<{from:string;to:string}|null>(null);
  const [clock,setClock]=useState(0),[celebrate,setCelebrate]=useState(false);
  const [preview,setPreview]=useState<{fen:string;uci:string}|null>(null);
  const anchor=useRef({at:0,ms:0});
  function accept(ex:Exercise|null){
    setCelebrate(false);setExercise(ex);setSelected(null);setPromotion(null);
    anchor.current={at:performance.now(),ms:ex?.elapsed_ms??0};setClock(ex?.elapsed_ms??0);
  }
  useEffect(()=>{
    let live=true;
    api<Stats>("stats").then(s=>{if(live){setStats(s);accept(s.active)}})
      .catch(e=>{if(live)setError(e.message)});
    return ()=>{live=false};
  },[]);
  useEffect(()=>{
    if(exercise?.status!=="active")return;
    const id=window.setInterval(()=>setClock(anchor.current.ms+performance.now()-anchor.current.at),100);
    return ()=>window.clearInterval(id);
  },[exercise?.id,exercise?.status,exercise?.fen]);
  useEffect(()=>{
    setInfo(null);
    if(!exercise||exercise.status!=="active"||exercise.kind==="square")return;
    const c=new AbortController();
    post<BoardInfo>("position",{fen:exercise.fen},c.signal).then(setInfo).catch(()=>{});
    return ()=>c.abort();
  },[exercise?.id,exercise?.status,exercise?.fen]);
  async function next(){
    setBusy(true);setError("");
    try{accept(await api<Exercise>("next",{}))}
    catch(e){setError((e as Error).message)}finally{setBusy(false)}
  }
  async function answer(response?:string,give_up=false){
    if(!exercise||exercise.status!=="active"||busy)return;
    if(!give_up&&exercise.kind!=="square"&&
      (info?.fen!==exercise.fen||!info.legal.some(m=>m.uci===response)))return;
    if(!give_up)unlockAudio();
    setBusy(true);setError("");setPromotion(null);setSelected(null);
    try{
      const result=await api<Exercise>(exercise.id+"/answer",{response,give_up});
      const reduced=window.matchMedia("(prefers-reduced-motion: reduce)").matches;
      for(const update of result.updates??[]){
        setPreview(update);
        await new Promise(resolve=>window.setTimeout(resolve,reduced?80:300));
      }
      accept(result);setPreview(null);
      if(result.status==="correct"&&!give_up){setCelebrate(true);sound("win")}
      if(result.status!=="active"){
        setStats(old=>old?{...old,rating:result.rating,completed:old.completed+1,
          correct:old.correct+Number(result.status==="correct"),active:null}:old);
        void api<Stats>("stats").then(setStats).catch(()=>{});
      }
    }catch(e){setError((e as Error).message)}
    finally{setBusy(false)}
  }
  function move(from:string,to:string){
    if(!exercise||exercise.status!=="active"||busy||from===to)return;
    const legal=info?.fen===exercise.fen?info.legal.filter(m=>m.uci.slice(0,2)===from&&m.uci.slice(2,4)===to):[];
    if(!legal.length)return;
    if(legal.some(m=>m.uci.length===5)){setPromotion({from,to});return}
    void answer(legal[0].uci);
  }
  function select(sq:string){
    if(!exercise||exercise.status!=="active"||busy)return;
    if(exercise.kind==="square"){void answer(sq);return}
    if(info?.fen!==exercise.fen)return;
    if(selected===sq){setSelected(null);return}
    if(selected&&info.legal.some(m=>m.uci.slice(0,2)===selected&&m.uci.slice(2,4)===sq)){
      move(selected,sq);return;
    }
    setSelected(info.legal.some(m=>m.uci.slice(0,2)===sq)?sq:null);
  }
  useAdvanceShortcut(exercise?.status==="correct"&&!tutorial&&!busy,()=>void next());
  const active=exercise?.status==="active";
  const limit=exercise?.time_limit??null;
  const seconds=clock/1000;
  return <div className="notation-view">
    <div className="heading"><div><div className="eyebrow">TRAINING / BOARD SKILLS</div>
      <h1>Notation training</h1><p>Learn to read squares and moves, one small exercise at a time.</p></div>
      <button onClick={()=>setTutorial(!tutorial)} aria-expanded={tutorial}>{tutorial?"Close tutorial":"Tutorial"}</button>
    </div>
    {tutorial&&<>{active&&limit!==null&&<p className="hint">Your current timed exercise continues while the tutorial is open.</p>}
      <NotationTutorial/></>}
    {!tutorial&&<>
    {error&&<p className="error" role="alert">{error}</p>}
    <div className="notation-layout">
      <section className="notation-board">
        {exercise?<><div className="puzzle-board-wrap"><Board fen={exercise.kind==="square"?"8/8/8/8/8/8/8/8 w - - 0 1":preview?.fen??exercise.fen} info={preview||exercise.kind==="square"?null:info} flipped={false} selected={selected}
          last={preview?.uci??exercise.last_uci} onSelect={select} onMove={move} arrows={[]} free={false}/>
          {celebrate&&<PuzzleSuccess label="Correct notation"/>}</div>
          {promotion&&<div className="actions">Promote to {["q","r","b","n"].map(p=>
            <button key={p} onClick={()=>void answer(promotion.from+promotion.to+p)}>{p.toUpperCase()}</button>)}
            <button onClick={()=>setPromotion(null)}>Cancel</button></div>}</>:
          <div className="notation-start-board"><span>Ready to train?</span><p>Start with square names and simple moves.</p>
            <button className="primary" disabled={busy||!stats} onClick={()=>void next()}>Start training</button></div>}
      </section>
      <aside className="notation-panel">
        {!exercise&&<section className="card"><h2>Notation rating</h2><div className="notation-rating">{stats?.rating??"—"}</div>
          <p className="hint">{stats?.correct??0} correct · {stats?.completed??0} attempts</p>
          {stats?.inventory&&<div className="notation-inventory">
            <div className="report-track" role="progressbar" aria-label="Distinct positions solved"
              aria-valuemin={0} aria-valuemax={stats.inventory.total||1} aria-valuenow={stats.inventory.solved}>
              <i style={{width:(100*stats.inventory.solved/Math.max(1,stats.inventory.total))+"%"}}/></div>
            <p className="hint">{stats.inventory.solved} / {stats.inventory.total} distinct positions solved</p>
            <p className="hint">Only the first successful solve counts toward progress.</p>
          </div>}
          <p className="hint">Starts at 0. Speed, difficulty and repeat exposure affect small rating changes.</p></section>}
        {exercise&&<section className="card notation-task">
          <span className="pill">{names[exercise.kind]}</span>
          <h2>{instruction[exercise.kind]}</h2>{exercise.kind!=="square"&&<p className="notation-turn">White to move</p>}<div className="notation-prompt">{exercise.kind==="sequence"?
            <div className="notation-sequence" aria-label={"Full sequence: "+exercise.sans.join(" ")}>
              {exercise.sans.map((san,i)=><span key={i} className={i===Math.floor(exercise.ply/2)&&active?"current":i<Math.floor(exercise.ply/2)?"played":""}>{san}</span>)}
            </div>:exercise.prompt}</div>
          {active&&<p className={"notation-clock "+(limit!==null&&seconds>limit?"overtime":"")}>
            {limit===null?"Untimed · "+seconds.toFixed(1)+"s":seconds<=limit?
              (limit-seconds).toFixed(1)+"s remaining":"Over time · "+(seconds-limit).toFixed(1)+"s"}</p>}
          {active&&<><p className="hint">{exercise.kind==="square"?"Click the named square.":
            exercise.kind==="sequence"?"Play your highlighted move. Opponent replies happen automatically.":
            "Click the starting square, then the destination, or drag the piece."}</p>
          <p className="hint">Successful solves of this position · {active?exercise.repeat_count:exercise.solves_after} / {exercise.max_solves}</p></>}
          {!active&&<div className={"notation-result "+(exercise.status==="correct"?"correct":"wrong")} role="status">
            <strong>{exercise.status==="correct"?"Correct":"Not quite"} · {exercise.rating_change!>0?"+":""}{exercise.rating_change}</strong>
            <p>{exercise.explanation}</p></div>}
          <div className="actions">{active?<button disabled={busy} onClick={()=>void answer(undefined,true)}>Give up</button>:
            <button className="primary" disabled={busy} onClick={()=>void next()}>Next exercise</button>}</div>
        </section>}
        {!exercise&&<section className="card"><h2>How difficulty grows</h2>
          <p className="hint">Boards begin empty or nearly empty and gradually gain a few pieces at a time. Simple two-move sequences can appear from rating 0. Checks, mates, captures and disambiguation become more frequent.</p>
          <p className="hint">Below 600, there is no deadline. For untimed sequences, the speed bonus allows more time for each learner move. From 600, the limit starts at 10 seconds per learner move and gradually falls toward 4 seconds. Going over time or answering incorrectly costs rating. Positions can return until you solve them four times. Each successful repeat earns less. A wrong answer ends that attempt without advancing the solve count.</p>
        </section>}
      </aside>
    </div>
    </>}
  </div>;
}
