import React,{useEffect,useRef,useState} from "react";
import {post} from "./api";
import {BoardLesson,type BoardLessonData} from "./BoardLesson";
import type {InsightCue} from "./Board";

export function SelfBoardInsights({fen,previous,played,onCue,session}:{session:string;fen:string;previous?:string;played?:string;onCue:(cue:InsightCue|null)=>void}){
  const [result,setResult]=useState<BoardLessonData|null>(null),[error,setError]=useState("");
  const callback=useRef(onCue);callback.current=onCue;
  useEffect(()=>{
    const c=new AbortController();setResult(null);setError("");callback.current(null);
    if(previous&&played)void post<BoardLessonData>("board-insights",{fen,previous,played},c.signal)
      .then(r=>{if(!c.signal.aborted)setResult(r)})
      .catch(e=>{if(!c.signal.aborted)setError(e.message)});
    return ()=>{c.abort();callback.current(null)};
  },[fen,previous,played]);
  if(result?.steps.length)return <BoardLesson key={fen} data={result} memoryKey={"self:"+session+":"+fen} onCue={onCue}/>;
  return <section className="card coach-panel"><h2>Board insights</h2>
    <p className={error?"error":"hint"}>{error||"Play a move to see its board explanation."}</p></section>;
}
