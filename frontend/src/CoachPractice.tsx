import React, { useEffect, useState } from "react";
import { Board } from "./Board";
import { coachRequest, tagName } from "./coachApi";

type Exercise={analysis_id:number;ply:number;fen:string;colour:"white"|"black";options:{uci:string;san:string}[]};
type Result={correct:boolean;best:string;line:string[]};
function attemptId(){
  return Array.from(crypto.getRandomValues(new Uint8Array(16)),n=>n.toString(16).padStart(2,"0")).join("");
}
export function CoachPractice({tag,close}:{tag:string;close:()=>void}){
  const [items,setItems]=useState<Exercise[]|null>(null),[index,setIndex]=useState(0);
  const [result,setResult]=useState<Result|null>(null),[error,setError]=useState(""),[busy,setBusy]=useState(false);
  useEffect(()=>{
    let live=true;
    coachRequest<Exercise[]>("practice/"+tag).then(x=>{if(live)setItems(x)}).catch(e=>{if(live)setError(e.message)});
    return ()=>{live=false};
  },[tag]);
  const item=items?.[index];
  async function answer(choice:string){
    if(!item||busy||result)return;
    setBusy(true);setError("");
    try{
      setResult(await coachRequest<Result>("practice/"+tag+"/"+item.analysis_id+"/"+item.ply,
        {choice,attempt:attemptId()}));
    }catch(e){setError((e as Error).message)}finally{setBusy(false)}
  }
  return <section className="card coach-practice">
    <div className="row"><h2>Practice · {tagName(tag)}</h2><button onClick={close}>Close</button></div>
    <p className="hint">Choose the top Stockfish move from the offered candidates.</p>
    {error&&<p className="error">{error}</p>}
    {!items&&!error&&<p>Loading positions…</p>}
    {items&&!item&&<p className="empty">No suitable saved positions for this category.</p>}
    {item&&<>
      <p>{index+1} / {items?.length} · {item.colour} to move</p>
      <div className="practice-board"><Board fen={item.fen} info={null} flipped={item.colour==="black"} selected={null}
        last={null} onSelect={()=>{}} onMove={()=>{}} free={false} arrows={[]}/></div>
      <div className="actions">{item.options.map(o=><button key={o.uci} disabled={busy||!!result}
        onClick={()=>void answer(o.uci)}>{o.san}</button>)}</div>
      {result&&<div role="status"><p>{result.correct?"Correct.":"The engine preferred "+result.best+"."}</p>
        <p className="hint">{result.line.join(" ")}</p>
        <button className="primary" onClick={()=>{setIndex(index+1);setResult(null)}}>Next position</button></div>}
    </>}
  </section>
}
