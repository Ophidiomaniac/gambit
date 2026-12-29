import React, { useEffect, useRef, useState } from "react";
import { reviewRequest } from "./reviewApi";

type Notice={id:number;analysis_id:number;opponent:string};

export function ReviewNotifications({openGame}:{openGame:(analysisId:number)=>void}){
  const [notices,setNotices]=useState<Notice[]>([]);
  const cursor=useRef<number|null>(null);
  useEffect(()=>{
    let live=true,timer:ReturnType<typeof setTimeout>;
    async function poll(){
      try{
        const result=await reviewRequest<{cursor:number;events:Notice[]}>(
          "notifications"+(cursor.current===null?"":"?after="+cursor.current));
        if(!live)return;
        cursor.current=result.cursor;
        if(result.events.length)setNotices(old=>[...old,...result.events.filter(n=>!old.some(o=>o.id===n.id))].slice(-6));
      }catch{/* Keep the cursor and retry. */}
      if(live)timer=setTimeout(()=>void poll(),3000);
    }
    void poll();
    return ()=>{live=false;clearTimeout(timer)};
  },[]);
  useEffect(()=>{
    if(!notices.length)return;
    const timer=setTimeout(()=>setNotices(old=>old.slice(1)),10000);
    return ()=>clearTimeout(timer);
  },[notices]);
  return <div className="review-notifications" aria-live="polite">
    {notices.map(n=><div key={n.id} className="review-notice">
      <div><strong>Analysis complete</strong><p>Game against {n.opponent} is analyzed.</p></div>
      <button onClick={()=>{setNotices(old=>old.filter(x=>x.id!==n.id));openGame(n.analysis_id)}}>Review</button>
      <button aria-label="Dismiss notification" onClick={()=>setNotices(old=>old.filter(x=>x.id!==n.id))}>×</button>
    </div>)}
  </div>;
}
