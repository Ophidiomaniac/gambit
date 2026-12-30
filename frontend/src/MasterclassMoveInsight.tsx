import React, {useEffect, useState} from "react";
import {BoardLesson, type BoardLessonData} from "./BoardLesson";
import type {InsightCue} from "./Board";

// Keep the authored teaching explanation alongside a board-grounded move annotation.
export function MasterclassMoveInsight({fen, uci, onCue}: {
  fen:string; uci:string; onCue:(cue:InsightCue|null)=>void;
}) {
  const [result,setData]=useState<{key:string;data:BoardLessonData}|null>(null);
  const key=JSON.stringify([fen,uci]);
  const data=result?.key===key?result.data:null;
  const [failed,setFailed]=useState(false);
  useEffect(()=>{
    const controller=new AbortController();
    setData(null);setFailed(false);
    fetch("/api/course-study/move-insight",{method:"POST",headers:{"Content-Type":"application/json"},
      body:JSON.stringify({fen,uci}),signal:controller.signal})
      .then(async r=>{if(!r.ok)throw new Error("Insight unavailable");return r.json() as Promise<BoardLessonData>})
      .then(data=>{if(!controller.signal.aborted)setData({key,data})}).catch(e=>{if(e.name!=="AbortError")setFailed(true)});
    return ()=>{controller.abort();onCue(null)};
  },[key,onCue]);
  if(failed)return <p className="hint">Board annotation unavailable.</p>;
  if(!data)return <p className="hint">Preparing board annotation…</p>;
  return <BoardLesson key={key} data={data} embedded locked memoryKey={"masterclass:"+fen+":"+uci} onCue={onCue}/>;
}
