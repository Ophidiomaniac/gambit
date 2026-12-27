import React, { useEffect, useState } from "react";
import { Board } from "./Board";
import { TeacherIcon } from "./TeacherIcon";
import { post, type BoardInfo } from "./api";

type Position = {fen:string; san:string|null; uci:string|null};
type State = {stage:number;stages:string[];completed:number[];mode:"read"|"guided"|"practice"|"challenge";
  title:string;question:string;intro:string;fen:string;colour:"white"|"black";line:Position[];alternative:Position[];
  why:string;contrast:string;feedback:string;hint:string|null;done:boolean;answered:boolean;wrong:boolean;attempts:number};

export function ExchangeWorkshop({onClose,backLabel="All midgame lessons"}:{onClose:()=>void;backLabel?:string}) {
  const [state,setState]=useState<State|null>(null),[info,setInfo]=useState<BoardInfo|null>(null);
  const [busy,setBusy]=useState(false),[error,setError]=useState(""),[selected,setSelected]=useState<string|null>(null);
  const [variation,setVariation]=useState<"main"|"alternative">("main"),[ply,setPly]=useState(0);
  const [hint,setHint]=useState(false),[promotion,setPromotion]=useState<string[]>([]);
  async function act(action:"open"|"next"|"reset"|"move",stage?:number,move?:string) {
    setBusy(true);setError("");setSelected(null);setPromotion([]);
    try {
      const r=await fetch("/api/learning/exchange-workshop/session",{method:"POST",headers:{"Content-Type":"application/json"},
        body:JSON.stringify({action,stage,move})});
      if(r.status===401)window.dispatchEvent(new Event("gambit-session-expired"));
      const data=await r.json().catch(()=>({}));
      if(!r.ok)throw new Error(typeof data.detail==="string"?data.detail:"Workshop request failed");
      setState(data);setVariation("main");setPly(0);setHint(false);
    } catch(e) {setError((e as Error).message)} finally {setBusy(false)}
  }
  useEffect(()=>{void act("open")},[]);
  const playable=!!state && (state.mode==="practice"||state.mode==="challenge") && !state.answered;
  const line=state ? (variation==="main"?state.line:state.alternative) : [];
  const position=line[Math.min(ply,Math.max(0,line.length-1))];
  const fen=position?.fen ?? state?.fen;
  useEffect(()=>{
    setInfo(null);
    if(!fen||!playable)return;
    const c=new AbortController();
    post<BoardInfo>("position",{fen},c.signal).then(setInfo).catch(e=>{if(e.name!=="AbortError")setError(e.message)});
    return ()=>c.abort();
  },[fen,playable]);
  function move(from:string,to:string) {
    if(!state||!playable||busy)return;
    const choices=info?.legal.filter(m=>m.uci.slice(0,2)===from&&m.uci.slice(2,4)===to)??[];
    if(choices.length>1)setPromotion(choices.map(m=>m.uci));
    else if(choices[0])void act("move",state.stage,choices[0].uci);
  }
  function select(sq:string) {
    if(!playable||busy)return;
    if(selected&&info?.legal.some(m=>m.uci.slice(0,2)===selected&&m.uci.slice(2,4)===sq)){move(selected,sq);return}
    setSelected(info?.legal.some(m=>m.uci.slice(0,2)===sq)&&selected!==sq?sq:null);
  }
  if(!state)return <section className="card"><button onClick={onClose}>Back to courses</button><p>{error||"Loading workshop…"}</p></section>;
  const canReplay=!playable&&line.length>1;
  return <div className="course-view">
    <div className="course-title"><div><div className="eyebrow">MIDGAME STRATEGIES / MASTERCLASS</div>
      <h2>Exchange decisions masterclass</h2></div><button onClick={onClose}>← {backLabel}</button></div>
    {error&&<p className="error" role="alert">{error}</p>}
    <div className="course-layout">
      <section className="course-board">
        <div className="course-board-title"><strong>{state.title}</strong><span>{state.colour} to move at start</span></div>
        {fen&&<Board fen={fen} info={playable?info:null} flipped={state.colour==="black"} selected={selected}
          last={position?.uci??null} onSelect={select} onMove={move} arrows={[]} free={false}/>}
        {!!promotion.length&&<div className="actions">{promotion.map(m=><button key={m} onClick={()=>void act("move",state.stage,m)}>{m[4].toUpperCase()}</button>)}</div>}
        {canReplay&&<div className="course-controls">
          <div className="actions">{(["main","alternative"] as const).map(v=><button key={v} className={variation===v?"primary":""}
            onClick={()=>{setVariation(v);setPly(0)}}>{v==="main"?"Study line":"Comparison"}</button>)}</div>
          <div className="actions"><button disabled={!ply} onClick={()=>setPly(p=>p-1)}>← Previous</button>
            <span className="hint">{ply?position?.san:"Start"} · {ply}/{line.length-1}</span>
            <button disabled={ply>=line.length-1} onClick={()=>setPly(p=>p+1)}>Next →</button></div>
        </div>}
        {playable&&<div className="actions course-controls">{state.hint&&<button onClick={()=>setHint(!hint)}>{hint?"Hide hint":"Show hint"}</button>}
          {hint&&state.hint&&<span className="hint">{state.hint}</span>}</div>}
      </section>
      <aside className="course-side">
        <section className="card course-stages"><h3>Workshop stages</h3>
          <p className="hint">{state.completed.length} / {state.stages.length} completed</p>
          <div className="step-progress"><div style={{width:100*state.completed.length/state.stages.length+"%"}}/></div>
          {Array.from({length:6},(_,g)=><details key={g} open={Math.floor(state.stage/4)===g}>
            <summary>{state.stages[g*4].split(" · ")[0]}</summary>
            <div className="stage-list">{state.stages.slice(g*4,g*4+4).map((s,j)=>{const i=g*4+j;
              return <button key={i} disabled={busy} className={i===state.stage?"active":""} onClick={()=>void act("open",i)}>
                <span>{state.completed.includes(i)?"✓":i+1}</span>{s.split(" · ")[1]}</button>})}</div>
          </details>)}
        </section>
        <section className="card course-coach"><div className="course-coach-head"><TeacherIcon/><h3>Coach</h3></div>
          <div className="course-reading"><h4>{state.mode==="challenge"?"Challenge":state.mode==="practice"?"Your practice":"Decision to consider"}</h4>
            <p>{state.question}</p></div>
          {state.intro&&<div className="course-reading"><h4>Decision checklist</h4><p>{state.intro}</p></div>}
          {state.why&&<><div className="course-reading"><h4>Why this works</h4><p>{state.why}</p></div>
            <div className="course-reading"><h4>Compare the alternative</h4><p>{state.contrast}</p></div></>}
          {state.feedback&&<p role="status" className={"course-feedback"+(state.wrong?" wrong":"")}>{state.feedback}</p>}
          {state.mode==="challenge"&&!state.answered&&<p className="hint">No hints in this challenge. You can retry.</p>}
          {(state.mode==="practice"||state.mode==="challenge")&&<button disabled={busy} onClick={()=>void act("reset",state.stage)}>Restart position</button>}
          {(state.mode==="read"||state.mode==="guided"||state.done)&&<button className="primary" disabled={busy}
            onClick={()=>void act("next",state.stage)}>{state.stage===state.stages.length-1?"Finish workshop":"Next stage"}</button>}
        </section>
      </aside>
    </div>
  </div>
}
