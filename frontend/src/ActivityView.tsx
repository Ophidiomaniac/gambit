import React, { useEffect, useState } from "react";
import { libraryRequest } from "./libraryApi";

type Days=Record<string,Record<string,number>>;
function dayKey(d:Date){return d.toISOString().slice(0,10)}
export function ActivityView({active}:{active:boolean}){
  const [days,setDays]=useState<Days>({}),[error,setError]=useState("");
  useEffect(()=>{
    if(active)libraryRequest<{days:Days}>("activity").then(r=>setDays(r.days)).catch(e=>setError(e.message));
  },[active]);
  const today=new Date(),end=new Date(Date.UTC(today.getUTCFullYear(),today.getUTCMonth(),today.getUTCDate()));
  const first=new Date(end);first.setUTCDate(first.getUTCDate()-364);first.setUTCDate(first.getUTCDate()-first.getUTCDay());
  const cells:Date[]=[];
  for(let d=new Date(first);d<=end;d.setUTCDate(d.getUTCDate()+1))cells.push(new Date(d));
  const total=Object.values(days).reduce((sum,k)=>sum+Object.values(k).reduce((a,b)=>a+b,0),0);
  return <div><div className="heading"><div><div className="eyebrow">TRAINING / ACTIVITY</div><h1>Activity</h1>
    <p>Your recent Gambit activity, grouped by UTC day.</p></div></div>
    <section className="card"><h2>Last 365 days</h2><p className="muted">{total} recorded events and imported games</p>
      {error&&<p className="error">{error}</p>}
      <div className="heatmap-wrap"><div className="heatmap">{cells.map(d=>{
        const key=dayKey(d),n=Object.values(days[key]??{}).reduce((a,b)=>a+b,0);
        return <div key={key} className={"heat-cell level-"+(n===0?0:n<3?1:n<8?2:n<20?3:4)}
          title={key+" · "+n+" activities"}/>;
      })}</div></div>
      <p className="hint">Less <span className="heat-legend">{[0,1,2,3,4].map(n=><i key={n} className={"heat-cell level-"+n}/>)}</span> More</p>
    </section>
  </div>
}
