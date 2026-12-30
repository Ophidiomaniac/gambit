import React, {useEffect, useState} from "react";
import {BoardLesson, type BoardLessonData} from "./BoardLesson";
import type {InsightCue} from "./Board";

// Keep the authored teaching explanation alongside a board-grounded move annotation.
export function MasterclassMoveInsight({fen, uci, onCue}: {
  fen:string; uci:string; onCue:(cue:InsightCue|null)=>void;
}) {
  const [data,setData]=useState<BoardLessonData|null>(null);
  const [failed,setFailed]=useState(false);
  useEffect(()=>{
    const controller=new AbortController();
    setData(null);setFailed(false);
    fetch("/api/course-study/move-insight",{method:"POST",headers:{"Content-Type":"application/json"},
      body:JSON.stringify({fen,uci}),signal:controller.signal})
      .then(async r=>{if(!r.ok)throw new Error("Insight unavailable");return r.json() as Promise<BoardLessonData>})
      .then(setData).catch(e=>{if(e.name!=="AbortError")setFailed(true)});
    return ()=>{controller.abort();onCue(null)};
  },[fen,uci,onCue]);
  if(failed)return <p className="hint">Board annotation unavailable.</p>;
  if(!data)return <p className="hint">Preparing board annotation…</p>;
  return <BoardLesson data={data} embedded locked memoryKey={"masterclass:"+fen+":"+uci} onCue={onCue}/>;
}
