import React, {useEffect,useRef,useState} from "react";
import {post} from "./api";
import type {InsightCue} from "./Board";
import type {BoardInsight} from "./BoardCoach";

type Result={played:BoardInsight[]};
type Candidate={uci:string;san:string};
export function SelfBoardInsights({fen,previous,played,candidates,onCue,onPlay}:{
  fen:string;previous?:string;played?:string;candidates:Candidate[];
  onCue:(cue:InsightCue|null)=>void;onPlay:(uci:string)=>void
}){
  const [result,setResult]=useState<Result|null>(null),[error,setError]=useState("");
  const [step,setStep]=useState(0),[selected,setSelected]=useState(-1);
  const callback=useRef(onCue);callback.current=onCue;
  useEffect(()=>{
    const c=new AbortController();setResult(null);setError("");setStep(0);setSelected(-1);callback.current(null);
    void post<Result>("board-insights",{fen,previous,played},c.signal)
      .then(r=>{if(!c.signal.aborted)setResult(r)})
      .catch(e=>{if(!c.signal.aborted)setError(e.message)});
    return ()=>{c.abort();callback.current(null)};
  },[fen,previous,played]);
  const suggestion=selected>=0?candidates[selected]:undefined;
  const insight=suggestion?null:result?.played[step];
  const suggestionUci=suggestion?.uci;
  useEffect(()=>{
    if(suggestionUci){
      const u=suggestionUci;
      callback.current({fen,squares:[u.slice(0,2),u.slice(2,4)],arrows:[{from:u.slice(0,2),to:u.slice(2,4),kind:"move"}]});
    }else callback.current(insight??null);
    return ()=>callback.current(null);
  },[fen,suggestionUci,insight]);
  return <section className="card self-board-insights">
    <h2>Board insights</h2>
    <p className="hint">Calculated from the position and legal moves. No language model is used.</p>
    {error&&<p role="alert" className="error">{error}</p>}
    {result&&<>
      <div className="coach-option-tabs">
        {!!result.played.length&&<button className={selected===-1?"primary":""} onClick={()=>{setSelected(-1);setStep(0)}}>Played move</button>}
        {candidates.slice(0,3).map((s,i)=><button key={s.uci} className={selected===i?"primary":""}
          onClick={()=>{setSelected(i);setStep(0)}}>Option {i+1} · {s.san}</button>)}
      </div>
      {suggestion?<><p>{suggestion.san} is an engine candidate. Play it to inspect its effects on the board.</p>
        <button onClick={()=>onPlay(suggestion.uci)}>Play {suggestion.san}</button></>:
        insight?<><p className="lesson-content">{insight.text}</p>
          <div className="actions"><button disabled={!step} onClick={()=>setStep(s=>s-1)}>Previous</button>
            <small>{step+1} / {result.played.length}</small>
            <button disabled={step>=result.played.length-1} onClick={()=>setStep(s=>s+1)}>Next</button></div></>:
          <p className="hint">Choose a suggested move to inspect it.</p>}
    </>}
  </section>;
}
