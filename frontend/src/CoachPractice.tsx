import React, { useEffect, useRef, useState } from "react";
import { post, type BoardInfo, type Position } from "./api";
import { Board } from "./Board";
import { coachRequest, tagName } from "./coachApi";
import { Walkthrough } from "./walkthrough";
import { reviewRequest, type ReviewDetail } from "./reviewApi";

type Exercise={analysis_id:number;game_id:number;ply:number;fen:string;colour:"white"|"black";label:string;tags:string[];players:string;last_uci?:string|null};
type Result={correct:boolean;best:string;line:string[];best_uci:string[];punishment:string[];punishment_uci:string[];explanation:string};
function attemptId(){
  return Array.from(crypto.getRandomValues(new Uint8Array(16)),n=>n.toString(16).padStart(2,"0")).join("");
}
export function CoachPractice({tag,close}:{tag?:string;close:()=>void}){
  const [items,setItems]=useState<Exercise[]|null>(null),[index,setIndex]=useState(0);
  const [line,setLine]=useState<Position[]>([]),[cursor,setCursor]=useState(0),[selected,setSelected]=useState<string|null>(null);
  const [info,setInfo]=useState<BoardInfo|null>(null),[result,setResult]=useState<Result|null>(null);
  const [error,setError]=useState(""),[busy,setBusy]=useState(false),[promotion,setPromotion]=useState<string[]>([]);
  const [lesson,setLesson]=useState<ReviewDetail["coaching"][string]|null>(null);
  const attempt=useRef(attemptId());
  useEffect(()=>{
    let live=true;
    coachRequest<Exercise[]>("training"+(tag?"?tag="+encodeURIComponent(tag):"")).then(x=>{if(live)setItems(x)}).catch(e=>{if(live)setError(e.message)});
    return ()=>{live=false};
  },[tag]);
  const item=items?.[index],fen=line[cursor]?.fen??item?.fen;
  useEffect(()=>{
    let live=true;setLesson(null);
    if(item)reviewRequest<ReviewDetail>(String(item.analysis_id)).then(r=>{if(live)setLesson(r.coaching[String(item.ply)]??null)}).catch(()=>{});
    return ()=>{live=false};
  },[item]);
  useEffect(()=>{
    if(!fen)return;
    const c=new AbortController();setInfo(null);setSelected(null);setPromotion([]);
    post<BoardInfo>("position",{fen},c.signal).then(setInfo).catch(e=>{if(e.name!=="AbortError")setError(e.message)});
    return ()=>c.abort();
  },[fen]);
  async function play(uci:string){
    if(!fen||!item||busy)return;
    setBusy(true);setError("");
    try{
      const next=await post<{positions:Position[]}>("line",{fen,moves:[uci]});
      if(!result){
        const answer=await coachRequest<Result>("training/"+item.analysis_id+"/"+item.ply,{uci,attempt:attempt.current});
        setResult(answer);
      }
      const prefix=line.length?line.slice(0,cursor+1):[next.positions[0]];
      setLine([...prefix,next.positions[1]]);setCursor(prefix.length);setSelected(null);setPromotion([]);
    }catch(e){setError((e as Error).message)}finally{setBusy(false)}
  }
  function move(from:string,to:string){
    const choices=info?.legal.filter(m=>m.uci.slice(0,2)===from&&m.uci.slice(2,4)===to)??[];
    if(choices.length>1)setPromotion(choices.map(c=>c.uci));else if(choices.length)void play(choices[0].uci);
  }
  function select(sq:string){
    if(selected&&info?.legal.some(m=>m.uci.slice(0,2)===selected&&m.uci.slice(2,4)===sq)){move(selected,sq);return}
    setSelected(info?.legal.some(m=>m.uci.slice(0,2)===sq)&&selected!==sq?sq:null);
  }
  async function showLine(kind:"best"|"punishment"){
    if(!item||!result)return;
    setBusy(true);setError("");
    try{
      const uci=kind==="best"?result.best_uci:[];
      // Punishment is supplied in SAN for display. Replay its verified UCI below.
      const moves=kind==="best"?uci:result.punishment_uci;
      const data=await post<{positions:Position[]}>("line",{fen:item.fen,moves});
      setLine(data.positions);setCursor(Math.min(1,data.positions.length-1));
    }catch(e){setError((e as Error).message)}finally{setBusy(false)}
  }
  function retry(){setLine([]);setCursor(0);setResult(null);setSelected(null);setError("")}
  function next(){setIndex(index+1);retry();attempt.current=attemptId()}
  return <section className="card coach-practice">
    <div className="row"><h2>Board practice {tag?"· "+tagName(tag):""}</h2><div className="actions">
      <Walkthrough title="Board practice" steps={["Find the strongest move for the side to play.","Move a piece to get feedback. Explore further moves after your first attempt.","Retry the position or continue to the next shuffled game position."]}/>
      <button onClick={close}>Close</button></div></div>
    {error&&<p className="error">{error}</p>}
    {!items&&!error&&<p>Loading positions…</p>}
    {items&&!item&&<p className="empty">{items.length?"Practice complete. Start again from Coach to reshuffle.":"No suitable positions in this category yet."}</p>}
    {item&&<>
      <div className="step-progress"><div style={{width:((index+(result?1:0))/(items?.length||1)*100)+"%"}}/></div>
      <p className="hint">{index+1} / {items?.length} · {item.players} · {item.colour} to move</p>
      <div className="practice-board"><Board fen={fen!} info={info} flipped={item.colour==="black"} selected={selected}
        last={line[cursor]?.uci??item.last_uci??null} onSelect={select} onMove={move} free={false} arrows={[]}/></div>
      {promotion.length>0&&<div className="actions">Promote {promotion.map(m=><button key={m} onClick={()=>void play(m)}>{m[4].toUpperCase()}</button>)}</div>}
      {result&&<div className="practice-feedback" role="status"><strong>{result.correct?"Good choice":"Try again"}</strong>
        <p>{result.explanation}</p><p className="hint">Engine line · {result.line.slice(0,8).join(" ")}</p>
        <div className="actions"><button disabled={busy} onClick={()=>void showLine("best")}>Show best line</button>
          {!!result.punishment_uci.length&&!result.correct&&<button disabled={busy} onClick={()=>void showLine("punishment")}>Show reply</button>}</div>
        {lesson&&<div className="practice-coach"><h3>Coach feedback</h3>{lesson.steps.map(step=><div key={step.title}><strong>{step.title}</strong><p>{step.body}</p></div>)}</div>}
        <p className="hint">You can keep moving pieces to explore this position.</p></div>}
      <div className="actions nav"><button disabled={!cursor} onClick={()=>setCursor(cursor-1)}>‹</button>
        <button disabled={cursor>=line.length-1} onClick={()=>setCursor(cursor+1)}>›</button>
        <button disabled={busy} onClick={retry}>Retry</button>
        <button className="primary" disabled={!result||busy} onClick={next}>Next position</button></div>
    </>}
  </section>
}
