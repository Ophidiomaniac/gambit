import { PromotionDialog } from "./PromotionDialog";
import { useAdvanceShortcut } from "./useAdvanceShortcut";
import { useTabState } from "./tabState";
import React, { useEffect, useState } from "react";
import { Board } from "./Board";
import { PuzzleSuccess } from "./PuzzleSuccess";
import { sound, unlockAudio } from "./study";
import { ThemePicker } from "./ThemePicker";
import { post, type BoardInfo, type Position } from "./api";

type Stats={sources:Record<string,number>;rating:number;calibration_done:number;calibration_total:number;attempts:number;solved:number;
  correct:number;themes:Record<string,{attempts:number;solved:number;correct:number}>;available_themes:string[];available:number};
type PuzzlePosition={fen:string;last_uci:string|null};
type Puzzle={id:number;fen:string;last_uci:string|null;status:"active"|"solved"|"failed";ply:number;
  solver_colour:"w"|"b";wrong_move:boolean;before_reply?:PuzzlePosition|null;history:PuzzlePosition[];goal:string;
  solver_moves:number;source:string;source_id:string|null;game_url:string|null;rating:number;rating_change:number|null;calibration:boolean;hint_used:boolean;accurate:boolean|null;themes:string[];solution:string[];start_fen:string|null;puzzle_rating:number};

async function api<T>(path:string,body?:unknown):Promise<T>{
  const r=await fetch("/api/training/"+path,body===undefined?undefined:{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(body)});
  if(r.status===401)window.dispatchEvent(new Event("gambit-session-expired"));
  const data=await r.json().catch(()=>({}));
  if(!r.ok)throw new Error(typeof data.detail==="string"?data.detail:"Training request failed");
  return data as T;
}
export function GeneralPuzzles(){
  const [attemptId,setAttemptId]=useTabState<number|null>("puzzle-attempt",null);
  const [celebrate,setCelebrate]=useState(false);
  const [stats,setStats]=useState<Stats|null>(null),[puzzle,setPuzzle]=useState<Puzzle|null>(null);
  const [info,setInfo]=useState<BoardInfo|null>(null),[selected,setSelected]=useState<string|null>(null);
  const [hintSquare,setHintSquare]=useState<string|null>(null),[hintBusy,setHintBusy]=useState(false);
  const [busy,setBusy]=useState(false),[error,setError]=useState(""),[promotion,setPromotion]=useState<string[]>([]);
  const [preview,setPreview]=useState<Position[]|null>(null),[cursor,setCursor]=useState(0);
  const [historyCursor,setHistoryCursor]=useState<number|null>(null);
  const [replyPosition,setReplyPosition]=useState<PuzzlePosition|null>(null);
  const [theme,setTheme]=useTabState<string>("puzzle-theme",""),[themeChoice,setThemeChoice]=useState("");
  const historyIndex=historyCursor??Math.max(0,(puzzle?.history.length??1)-1);
  const viewedHistory=historyCursor===null?null:puzzle?.history[historyCursor];
  const fen=preview?.[cursor]?.fen??viewedHistory?.fen??replyPosition?.fen??puzzle?.fen;
  const canPlay=puzzle?.status==="active"&&!puzzle.wrong_move&&!busy&&!hintBusy&&!preview&&historyCursor===null;
  function refresh(){api<Stats>("puzzles").then(setStats).catch(e=>setError(e.message))}
  async function next(selectedTheme=theme){
    setCelebrate(false);setBusy(true);setError("");setPreview(null);setCursor(0);setHistoryCursor(null);setSelected(null);setHintSquare(null);setPromotion([]);
    try{const p=await api<Puzzle>("puzzles/next",{theme:selectedTheme||null});setPuzzle(p);setAttemptId(p.id);setTheme(selectedTheme);refresh()}catch(e){setError((e as Error).message)}finally{setBusy(false)}
  }
  useEffect(()=>{
    let live=true;
    if(attemptId){
      api<Puzzle>("puzzles/"+attemptId).then(p=>{if(live){setPuzzle(p);refresh()}})
        .catch(()=>{if(live){setAttemptId(null);void next()}});
    }else void next();
    return ()=>{live=false};
  },[]);
  useEffect(()=>{
    setInfo(null);setSelected(null);setPromotion([]);
    if(!fen)return;
    const c=new AbortController();
    post<BoardInfo>("position",{fen},c.signal).then(setInfo).catch(e=>{if(e.name!=="AbortError")setError(e.message)});
    return ()=>c.abort();
  },[fen]);
  async function answer(action:{move:string}|{give_up:true}|{retry:true}){
    if(!puzzle||busy||hintBusy||puzzle.status!=="active")return;
    if("move" in action)unlockAudio();
    setBusy(true);setError("");setSelected(null);setPromotion([]);
    try{
      const p=await api<Puzzle>("puzzles/"+puzzle.id,action);
      if(p.before_reply){
        setReplyPosition(p.before_reply);
        const reduceMotion=window.matchMedia("(prefers-reduced-motion: reduce)").matches;
        await new Promise(resolve=>window.setTimeout(resolve,reduceMotion?180:340));
        setReplyPosition(null);
      }
      if(p.ply!==puzzle.ply||p.status!=="active")setHintSquare(null);
      if("move" in action&&p.status==="solved"){setCelebrate(true);sound("win")}
      setPuzzle(p);setHistoryCursor(null);
      if("give_up" in action&&p.start_fen){const line=await post<{positions:Position[]}>("line",{fen:p.start_fen,moves:p.solution});setPreview(line.positions);setCursor(0)}
      if(p.status!=="active")refresh()}
    catch(e){setError((e as Error).message)}finally{setBusy(false)}
  }
  function move(from:string,to:string){
    if(!canPlay)return;
    const choices=info?.legal.filter(m=>m.uci.slice(0,2)===from&&m.uci.slice(2,4)===to)??[];
    if(choices.length>1)setPromotion(choices.map(m=>m.uci));else if(choices[0])void answer({move:choices[0].uci});
  }
  function select(sq:string){
    if(!canPlay)return;
    if(selected&&info?.legal.some(m=>m.uci.slice(0,2)===selected&&m.uci.slice(2,4)===sq)){move(selected,sq);return}
    setSelected(info?.legal.some(m=>m.uci.slice(0,2)===sq)&&selected!==sq?sq:null);
  }
  async function solution(){
    if(!puzzle?.start_fen)return;
    try{const r=await post<{positions:Position[]}>("line",{fen:puzzle.start_fen,moves:puzzle.solution});setPreview(r.positions);setCursor(0);setHistoryCursor(null)}
    catch(e){setError((e as Error).message)}
  }
  async function hint(){
    if(!puzzle||!canPlay||puzzle.hint_used)return;
    setHintBusy(true);setError("");
    try{const h=await api<{square:string}>("puzzles/"+puzzle.id+"/hint",{});setHintSquare(h.square);setPuzzle({...puzzle,hint_used:true})}
    catch(e){setError((e as Error).message)}finally{setHintBusy(false)}
  }
  useAdvanceShortcut(puzzle?.status==="solved"&&!busy,()=>void next());
  return <div><div className="heading"><div><div className="eyebrow">TRAINING / PUZZLES</div><h1>General puzzles</h1>
    <p>Find the tactical sequence and build a separate puzzle rating.</p></div></div>
    {error&&<p className="error" role="alert">{error}</p>}
    {stats&&<section className="card puzzle-summary"><div><span className="hint">Your puzzle rating</span><strong>{stats.rating}</strong></div>
      <div><span className="hint">Calibration</span><strong>{stats.calibration_done} / {stats.calibration_total}</strong></div>
      <div><span className="hint">Solved</span><strong>{stats.solved} / {stats.attempts}</strong></div>
      <div><span className="hint">Unaided accuracy</span><strong>{stats.attempts?Math.round(100*stats.correct/stats.attempts)+"%":"-"}</strong></div>
      <span className="hint">Bank · {Object.entries(stats.sources).map(([name,n])=>name+" "+n).join(" · ")}</span>
      <p className="hint">{stats.calibration_done<stats.calibration_total?"The first 10 results use larger rating adjustments.":"Puzzles now match your current rating."}</p>
    </section>}
    {puzzle&&<div className="course-layout puzzle-layout"><section className="course-board">
      <div className="course-board-title"><strong>{puzzle.status==="active"?"Find the sequence":puzzle.status==="solved"?"Solved":"Review position"}</strong>
        <span>Puzzle difficulty {puzzle.puzzle_rating}{preview?" · Solution replay":historyCursor!==null?" · Reviewing a previous position":""}</span></div>
      <div className="puzzle-progress" role="progressbar" aria-label="Correct puzzle moves" aria-valuemin={0} aria-valuemax={puzzle.solver_moves}
        aria-valuenow={puzzle.status==="solved"?puzzle.solver_moves:Math.min(Math.floor(puzzle.ply/2),puzzle.solver_moves)}>
        <span>Progress</span><div>{Array.from({length:puzzle.solver_moves},(_,i)=>{
          const complete=puzzle.status==="solved"||i<Math.floor(puzzle.ply/2);
          return <i key={i} className={complete?"complete"+(i===Math.min(Math.floor(puzzle.ply/2),puzzle.solver_moves)-1||puzzle.status==="solved"&&i===puzzle.solver_moves-1?" current":""):""} aria-label={`Move ${i+1}${complete?" complete":" not yet complete"}`}/>;
        })}</div></div>
      <div className="puzzle-board-wrap"><Board fen={fen!} info={canPlay?info:null} flipped={puzzle.solver_colour==="b"} selected={canPlay?selected:null}
        hintSquare={canPlay?hintSquare:null} wrongSquare={puzzle.wrong_move&&historyCursor===null?puzzle.last_uci?.slice(2,4):null} moveDuration={260}
        last={preview?preview[cursor]?.uci??null:viewedHistory?.last_uci??replyPosition?.last_uci??puzzle.last_uci} onSelect={select} onMove={move} arrows={[]} free={false}/>
        {celebrate&&<PuzzleSuccess label="Puzzle solved"/>}</div>
        {!!promotion.length&&<PromotionDialog moves={promotion} fen={fen??""} onChoose={m=>void answer({move:m})} onCancel={()=>setPromotion([])}/>}
      <div className="actions course-controls">{preview?<><button disabled={!cursor} onClick={()=>setCursor(cursor-1)}>Previous</button>
        <button disabled={cursor>=preview.length-1} onClick={()=>setCursor(cursor+1)}>Next</button><button onClick={()=>setPreview(null)}>Return</button></>:
        puzzle.status==="active"?<>{puzzle.history.length>1&&<><button disabled={historyIndex<=0} onClick={()=>setHistoryCursor(Math.max(0,historyIndex-1))}>← Previous</button>
          <button disabled={historyIndex>=puzzle.history.length-1} onClick={()=>setHistoryCursor(historyIndex+1>=puzzle.history.length-1?null:historyIndex+1)}>Next →</button></>}
          {puzzle.wrong_move&&historyCursor===null&&<button className="primary" disabled={busy} onClick={()=>void answer({retry:true})}>Undo and retry</button>}
          <button disabled={!canPlay||puzzle.hint_used} onClick={()=>void hint()}>{puzzle.hint_used?"Hint used":"Hint · reveal piece"}</button>
          <button disabled={busy||hintBusy||historyCursor!==null} onClick={()=>void answer({give_up:true})}>Reveal full solution</button></>:
        <button onClick={()=>void solution()}>Replay solution</button>}</div>
      {!preview&&puzzle.status==="active"&&<p className="hint puzzle-help-note">Retry as often as you like. An unaided solve after a mistake is worth 0. A hint, a mistake after a hint, and revealing the solution carry progressively larger penalties scaled to the puzzle's difficulty relative to your rating.</p>}
    </section><aside className="course-side"><section className="card course-coach"><h2>Training feedback</h2>
      <p data-coach-speech className="course-feedback" role="status">{puzzle.wrong_move?"That move misses the solution. Undo it when you're ready to try again.":
        replyPosition?"Opponent is replying…":puzzle.status==="active"?puzzle.goal:
        puzzle.status==="solved"?(puzzle.accurate?"Sequence solved without help.":"Sequence solved after a retry or hint. It counts as solved, with no unaided accuracy credit."): "Solution revealed. Replay the full line to see the idea."}</p>
      {puzzle.status!=="active"&&<>
        {puzzle.rating_change!=null&&<p className="hint">Your rating · <strong>{puzzle.rating}</strong> ({puzzle.rating_change>0?"+":""}{puzzle.rating_change})</p>}
        {preview&&<p className="solution-line"><strong>Solution</strong> · {preview.slice(1).map(p=>p.san).filter(Boolean).join(" ")}</p>}
        <p className="hint">Source · {puzzle.source==="lichess"?"Lichess":"Gambit generated"}{puzzle.source_id?" · "+puzzle.source_id:""}</p>
        {puzzle.game_url&&<a className="puzzle-source-link" href={puzzle.game_url} target="_blank" rel="noreferrer">View source game on Lichess</a>}
        <div className="theme-pills">{puzzle.themes.map(t=><span className="pill" key={t}>{t}</span>)}</div>
        <button className="primary" disabled={busy} onClick={()=>void next()}>Next puzzle</button></>}
    </section></aside></div>}
    {stats&&<section className="card puzzle-themes"><h2>Performance by theme</h2>
      <p className="hint">Each puzzle has one core theme. Accuracy counts solves without mistakes or hints. Retried solves still count as solved.</p>
      <div className="theme-picker">
        <ThemePicker themes={stats.available_themes} value={themeChoice} onChange={setThemeChoice} disabled={busy}/>
        <button className="primary theme-play-button" disabled={busy} onClick={()=>void next(themeChoice)}>Play</button>
        {theme&&<span className="hint">Current filter · {theme}</span>}</div>
      {Object.keys(stats.themes).length?<table className="move-stats-table theme-performance"><thead><tr><th>Theme</th><th>Solved</th><th>Attempts</th><th>Accuracy</th><th>Practice</th></tr></thead>
        <tbody>{Object.entries(stats.themes).sort((a,b)=>b[1].attempts-a[1].attempts).map(([t,v])=><tr key={t}><th>{t}</th>
          <td data-label="Solved">{v.solved}</td><td data-label="Attempts">{v.attempts}</td><td data-label="Accuracy"><div className="theme-rate"><i style={{width:100*v.correct/v.attempts+"%"}}/></div>{Math.round(100*v.correct/v.attempts)}%</td>
          <td className="theme-play"><button disabled={busy||!stats.available_themes.includes(t)} onClick={()=>{setThemeChoice(t);void next(t);window.scrollTo({top:0,behavior:"smooth"})}}>Play</button></td></tr>)}</tbody></table>:
        <p className="empty">Complete a puzzle to see your theme statistics.</p>}
    </section>}
  </div>
}
