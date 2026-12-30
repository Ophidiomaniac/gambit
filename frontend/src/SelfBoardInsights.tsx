import React,{useEffect,useRef,useState} from "react";
import {post} from "./api";
import {BoardLesson,type BoardLessonData} from "./BoardLesson";
import type {InsightCue} from "./Board";
import {interruptCoach} from "./coachNavigation";

export function SelfBoardInsights({fen,previous,played,onCue,session,initialFen,history,label,reply,alternative,mate}:{session:string;initialFen?:string;history:string;fen:string;previous?:string;played?:string;label?:string;reply?:string;alternative?:string;mate?:number|null;onCue:(cue:InsightCue|null)=>void}){
  const [result,setResult]=useState<{key:string;data:BoardLessonData}|null>(null),[error,setError]=useState("");
  const [revision,setRevision]=useState(0),[loading,setLoading]=useState(false);
  // Never mount the previous position's lesson under the new position's
  // identity while the effect for the new request is still pending.
  const requestKey=JSON.stringify([session,revision,fen,previous,played,initialFen,history,label,reply,alternative,mate]);
  const callback=useRef(onCue);callback.current=onCue;
  function regenerate(){
    if(!previous||!played)return;
    interruptCoach("navigation");callback.current(null);setResult(null);setError("");setLoading(true);
    setRevision(n=>n+1);
  }
  useEffect(()=>{
    const c=new AbortController();setResult(null);setError("");callback.current(null);
    setLoading(!!previous&&!!played);
    if(previous&&played)void post<BoardLessonData>("board-insights",{fen,previous,played,initial_fen:initialFen,history:history?history.split(","):[],
        label,reply:reply?reply.split(","):[],alternative,mate},c.signal)
      .then(r=>{if(!c.signal.aborted)setResult({key:requestKey,data:r})})
      .catch(e=>{if(!c.signal.aborted)setError(e.message)})
      .finally(()=>{if(!c.signal.aborted)setLoading(false)});
    return ()=>{c.abort();callback.current(null)};
  },[requestKey]);
  if(result?.key===requestKey&&result.data.steps.length)return <BoardLesson key={requestKey} data={result.data}
    memoryKey={"self:"+session+":"+revision+":"+fen} onCue={onCue} onRegenerate={regenerate}/>;
  return <section className="card coach-panel"><div className="row"><h2>Board insights</h2>
    <button disabled={!previous||!played||loading} onClick={regenerate}>Generate insight</button></div>
    <p className={error?"error":"hint"}>{error||(loading?"Generating insight…":"Play a move to see its board explanation.")}</p></section>;
}
