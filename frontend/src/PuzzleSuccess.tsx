import { useEffect, useState } from "react";

export function PuzzleSuccess({label}:{label:string}){
  const [visible,setVisible]=useState(true);
  useEffect(()=>{
    const timer=window.setTimeout(()=>setVisible(false),2400);
    return ()=>window.clearTimeout(timer);
  },[]);
  if(!visible)return null;
  return <div className="puzzle-success" role="status" aria-live="polite">
    <div className="puzzle-success-badge">
      <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M8 3h8v5c0 3-1.7 5.3-4 6-2.3-.7-4-3-4-6V3Zm0 2H4v2c0 3 2 5 5 5m7-7h4v2c0 3-2 5-5 5m-3 2v5m-4 2h8m-6-2h4"/></svg>
      <strong>{label}</strong>
    </div>
  </div>;
}
