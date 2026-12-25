import React, { useEffect, useRef, useState } from "react";
import { post, type BoardInfo, type Game, type Position } from "./api";
import { Board } from "./Board";
import { CoachPanel } from "./CoachPanel";
import { Icon } from "./Icon";
import { libraryRequest } from "./libraryApi";
import { evaluation, reviewRequest, type ReviewDetail, type ReviewRun } from "./reviewApi";
import { moveRows, moveSound, sound, unlockAudio } from "./study";

type Metadata={white:string;black:string;source:string;played_at:string;pgn:string;colour:string|null};
export function ReviewView({gameId,back,target}:{gameId:number;back:()=>void;target?:{analysisId:number;ply:number}|null}){
  const [meta,setMeta]=useState<Metadata|null>(null),[positions,setPositions]=useState<Position[]>([]);
  const [runs,setRuns]=useState<ReviewRun[]>([]),[runId,setRunId]=useState<number|null>(null);
  const [run,setRun]=useState<ReviewDetail|null>(null),[index,setIndex]=useState(0);
  const [info,setInfo]=useState<BoardInfo|null>(null),[error,setError]=useState("");
  const [mode,setMode]=useState("standard"),[flipped,setFlipped]=useState(false);
  const [arrows,setArrows]=useState(true),[muted,setMuted]=useState(false);
  const previous=useRef(""),muteRef=useRef(false);muteRef.current=muted;
  const fen=positions[index]?.fen;
  useEffect(()=>{
    let live=true;setError("");setRun(null);setIndex(0);setPositions([]);setRunId(null);
    async function load(){
      const m=await libraryRequest<Metadata>("games/"+gameId);
      const game=await post<Game>("load",{pgn:m.pgn});
      const versions=await reviewRequest<ReviewRun[]>("games/"+gameId);
      if(!live)return;
      previous.current=game.positions[0].fen;setMeta(m);setFlipped(m.colour==="black");setPositions(game.positions);
      setRuns(versions);
      const chosen=target&&versions.some(v=>v.id===target.analysisId)?target.analysisId:versions[0]?.id??null;
      setRunId(chosen);if(target&&chosen===target.analysisId)setIndex(Math.min(target.ply,game.positions.length-1));
    }
    void load().catch(e=>{if(live)setError(e.message)});
    return ()=>{live=false};
  },[gameId,target]);
  useEffect(()=>{
    if(runId===null)return;
    let live=true,timer:ReturnType<typeof setTimeout>;
    async function poll(){
      try{
        const r=await reviewRequest<ReviewDetail>(String(runId));
        if(!live)return;
        setRun(r);setRuns(old=>old.map(v=>v.id===r.id?r:v));
        if(["pending","running"].includes(r.status))timer=setTimeout(()=>void poll(),1000);
      }catch(e){if(live)setError((e as Error).message)}
    }
    setRun(null);void poll();
    return ()=>{live=false;clearTimeout(timer)};
  },[runId]);
  useEffect(()=>{
    if(!fen)return;
    const c=new AbortController();setInfo(null);
    post<BoardInfo>("position",{fen},c.signal).then(data=>{
      if(previous.current&&previous.current!==fen&&!muteRef.current)
        sound(moveSound(previous.current,fen,data.check,data.checkmate));
      previous.current=fen;setInfo({...data,legal:[]});
    }).catch(e=>{if(e.name!=="AbortError")setError(e.message)});
    return ()=>c.abort();
  },[fen]);
  function go(n:number){setIndex(Math.max(0,Math.min(positions.length-1,n)))}
  useEffect(()=>{
    const key=(e:KeyboardEvent)=>{
      if(["INPUT","SELECT","TEXTAREA"].includes((e.target as HTMLElement).tagName))return;
      if(e.key==="ArrowLeft"||e.key==="ArrowRight"){e.preventDefault();e.stopPropagation();go(index+(e.key==="ArrowLeft"?-1:1))}
    };
    window.addEventListener("keydown",key,true);return ()=>window.removeEventListener("keydown",key,true);
  },[index,positions]);
  async function startReview(){
    setError("");
    try{
      const next=await reviewRequest<ReviewRun>("games/"+gameId,{mode});
      setRuns(old=>[next,...old]);setRunId(next.id);
    }catch(e){setError((e as Error).message)}
  }
  const moves=run?.status==="complete"?run.moves:[];
  const selected=index>0?moves[index-1]:undefined;
  const next=moves[index];
  const score=index>0?selected?.after_score:moves[0]?.before_score;
  const counts:Record<string,number>={};
  moves.forEach(m=>{counts[m.label]=(counts[m.label]??0)+1});
  function jumpLabel(label:string){
    const found=[...moves.slice(index),...moves.slice(0,index)].find(m=>m.label===label);
    if(found)go(found.ply);
  }
  return <div className="review-view">
    <div className="heading"><div><div className="eyebrow">LIBRARY / GAME REVIEW</div>
      <h1>{meta?meta.white+" vs "+meta.black:"Game review"}</h1>
      <p>{meta?meta.source+" · "+meta.played_at.slice(0,10):"Loading game…"}</p></div>
      <button onClick={back}>Back to {target?"coach":"library"}</button></div>
    {error&&<div className="error" role="alert">{error}<button onClick={()=>setError("")}>Dismiss</button></div>}
    <div className="workspace">
      <section className="board-area">
        <div className="row"><span className="pill">Saved game review</span><div className="actions">
          <label className="switch"><input type="checkbox" checked={arrows} onChange={e=>setArrows(e.target.checked)}/>Show lines</label>
          <button className="icon-control" onClick={()=>setFlipped(!flipped)}><Icon name="flip"/> Flip</button>
          <button className="icon-control" aria-label={muted?"Enable sound":"Mute sound"} onClick={()=>{setMuted(!muted);unlockAudio()}}><Icon name={muted?"muted":"sound"}/></button>
        </div></div>
        {fen&&<div className="board-with-eval"><div className="eval-column"><div className="eval-score">
          {score?evaluation(score.cp,score.mate):"—"}</div>
          <div className={"vertical-eval "+(flipped?"flipped":"")}><div className="white-share" style={{height:(score?.white_probability??.5)*100+"%"}}/></div></div>
          <Board fen={fen} info={info} flipped={flipped} selected={null} last={positions[index]?.uci??null}
            onSelect={()=>{}} onMove={()=>{}} free={false} arrows={arrows?(next?.lines??[]).map(l=>l.uci[0]).filter(Boolean):[]}/>
        </div>}
        <div className="row bottom"><div className="actions nav">
          <button disabled={!index} onClick={()=>go(0)}>|‹</button><button disabled={!index} onClick={()=>go(index-1)}>‹</button>
          <button disabled={index>=positions.length-1} onClick={()=>go(index+1)}>›</button>
          <button disabled={index>=positions.length-1} onClick={()=>go(positions.length-1)}>›|</button>
        </div><span className="muted">Ply {index} / {Math.max(0,positions.length-1)}</span></div>
        {!!moves.length&&<section className="card graph-card"><h2>Evaluation graph</h2>
          <EvalGraph moves={moves} index={index} go={go}/></section>}
      </section>
      <aside className="panels">
        <section className="card"><div className="row"><h2>Saved analysis</h2><span className="pill">Stockfish</span></div>
          <div className="controls"><label>Analysis preset<select value={mode} onChange={e=>setMode(e.target.value)}>
            <option value="quick">Quick</option><option value="standard">Standard</option><option value="deep">Deep</option></select></label>
            <button className="primary" disabled={!!run&&["pending","running"].includes(run.status)} onClick={()=>void startReview()}>
              {run&&["pending","running"].includes(run.status)?"Analysing…":"Analyse game"}</button></div>
          {runs.length>0&&<label className="version-select">Saved version<select value={runId??""} onChange={e=>setRunId(Number(e.target.value))}>
            {runs.map(r=><option key={r.id} value={r.id}>Version {r.version} · {r.mode} · {r.status}</option>)}</select></label>}
          {run&&["pending","running"].includes(run.status)&&<p className="empty">Analysed {run.completed} / {run.total} plies</p>}
          {run?.error&&<p className="error">{run.error}</p>}
          {!runs.length&&<p className="empty">Analyse this saved game to generate move labels and a graph.</p>}
          {run?.engine&&<p className="hint">{run.engine} · {run.mode}</p>}
        </section>
        <section className="card"><h2>Move history</h2>
          <div className="move-table review-table"><div className="table-head"><span>Move</span><span>White</span><span>Black</span></div>
            {moveRows(positions).map(row=><div className="table-row" key={row.number}>
              <span className="move-number">{row.number}.</span>
              {(["white","black"] as const).map(c=>{
                const ply=row[c],m=ply?moves[ply-1]:undefined;
                return ply?<button key={c} className={index===ply?"active":""} onClick={()=>go(ply)}>
                  {positions[ply].san} {m&&<small className={"quality q-"+m.label.toLowerCase()}>{m.label}</small>}</button>:<span key={c} className="blank">—</span>;
              })}
            </div>)}
          </div>
        </section>
        {selected&&<section className="card"><div className="row"><h2>{selected.move_number}. {selected.san}</h2>
          <span className={"quality q-"+selected.label.toLowerCase()}>{selected.label}</span></div>
          <p className="hint">Centipawn loss: {selected.cp_loss}{selected.forced?" · Only legal move":""}</p>
          {selected.lines[0]&&<><p>Best continuation from the previous position</p>
            <code>{selected.lines[0].san.slice(0,8).join(" ")}</code></>}
        </section>}
        {selected&&run&&<CoachPanel key={run.id+":"+selected.ply} analysisId={run.id} ply={selected.ply}/>}
        {!!Object.keys(counts).length&&<section className="card"><h2>Move classifications</h2>
          <div className="classification-list">{Object.entries(counts).map(([label,n])=>
            <button key={label} onClick={()=>jumpLabel(label)}>{label} · {n}</button>)}</div></section>}
      </aside>
    </div>
  </div>
}

function EvalGraph({moves,index,go}:{moves:ReviewDetail["moves"];index:number;go:(n:number)=>void}){
  const values=[moves[0].before_score,...moves.map(m=>m.after_score)];
  const y=(n:number)=>60-52*Math.tanh(n/300);
  const x=(i:number)=>i*600/Math.max(1,values.length-1);
  const points=values.map((s,i)=>[x(i),y(s.numeric)]);
  const line=points.map(p=>p.join(",")).join(" ");
  return <div className="eval-graph">
    <svg viewBox="0 0 600 120" preserveAspectRatio="none" aria-label="White-perspective evaluation graph"
      onClick={e=>{const r=e.currentTarget.getBoundingClientRect();go(Math.round((e.clientX-r.left)/r.width*moves.length))}}>
      <rect width="600" height="120" fill="#263236"/>
      <polygon points={"0,120 "+line+" 600,120"} fill="#39484b"/>
      <polygon points={"0,60 "+line+" 600,60"} fill="#cddcc8" opacity=".75"/>
      <line x1="0" x2="600" y1="60" y2="60" stroke="#718680" strokeDasharray="4 4"/>
      <polyline points={line} fill="none" stroke="#72d7ae" strokeWidth="2" vectorEffect="non-scaling-stroke"/>
      <line x1={x(index)} x2={x(index)} y1="0" y2="120" stroke="#f3ca69" strokeWidth="2"/>
    </svg>
    <input aria-label="Navigate evaluation graph" type="range" min="0" max={moves.length} value={index}
      onChange={e=>go(Number(e.target.value))}/>
  </div>
}
