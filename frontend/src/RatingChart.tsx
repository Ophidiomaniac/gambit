import React, { useState } from "react";
import type { Progress } from "./progressApi";

const series=[
  {key:"chesscom",name:"Chess.com Rapid",color:"#ef626b"},
  {key:"gambit",name:"Gambit estimate",color:"#32d5c5"},
  {key:"coach_practice",name:"Puzzle rating",color:"#b582f1"}
] as const;
const day=86400000;
const dayValue=(date:string)=>Date.parse(date.slice(0,10)+"T00:00:00Z");
const dateLabel=(n:number)=>new Date(n).toLocaleDateString(undefined,{month:"short",day:"numeric",timeZone:"UTC"});

export function RatingChart({ratings}:{ratings:Progress["ratings"]}){
  const [duration,setDuration]=useState("90"),[hover,setHover]=useState<number|null>(null);
  const today=dayValue(new Date().toISOString());
  const daily=series.map(s=>{
    const days=new Map<number,number>();
    [...ratings[s.key]].sort((a,b)=>Date.parse(a.date)-Date.parse(b.date)).forEach(p=>{
      const d=dayValue(p.date);
      if(Number.isFinite(d)&&d<=today&&(duration==="All"||d>=today-(Number(duration)-1)*day))days.set(d,p.rating);
    });
    return {...s,points:[...days].map(([x,y])=>({x,y}))};
  });
  const dates=[...new Set(daily.flatMap(s=>s.points.map(p=>p.x)))].sort((a,b)=>a-b);
  const values=daily.flatMap(s=>s.points.map(p=>p.y));
  const left=62,right=620,top=16,bottom=190;
  const xmin=duration==="All"?(dates[0]??today):today-(Number(duration)-1)*day;
  const xmax=today;
  const low=Math.floor((Math.min(...values,Infinity)-25)/50)*50;
  const high=Math.ceil((Math.max(...values,-Infinity)+25)/50)*50;
  const ymin=values.length?low:0,ymax=values.length?Math.max(high,low+50):100;
  const x=(v:number)=>xmin===xmax?(left+right)/2:left+(v-xmin)/(xmax-xmin)*(right-left);
  const y=(v:number)=>bottom-(v-ymin)/(ymax-ymin)*(bottom-top);
  const active=hover!==null&&dates.includes(hover)?hover:null;
  function nearest(clientX:number,rect:DOMRect){
    const at=(clientX-rect.left)/rect.width*640;
    return dates.reduce<number|null>((best,d)=>best===null||Math.abs(x(d)-at)<Math.abs(x(best)-at)?d:best,null);
  }
  return <section className="card rating-card"><div className="row"><h2>Rating progress</h2>
    <label className="chart-duration">Duration <select value={duration} onChange={e=>{setDuration(e.target.value);setHover(null)}}>
      {[["7","7 days"],["30","30 days"],["90","90 days"],["365","1 year"],["All","All time"]].map(([v,l])=><option key={v} value={v}>{l}</option>)}
    </select></label></div>
    <div className="rating-legend">{daily.map(s=><span key={s.key}><i style={{background:s.color}}/>{s.name}</span>)}</div>
    {!dates.length?<p className="empty">No ratings recorded in this period.</p>:<>
      <div className="line-chart daily-rating-chart"><svg viewBox="0 0 640 232" role="img" aria-label="Daily ratings by date" tabIndex={0}
        onMouseMove={e=>setHover(nearest(e.clientX,e.currentTarget.getBoundingClientRect()))} onMouseLeave={()=>setHover(null)} onBlur={()=>setHover(null)}
        onKeyDown={e=>{if(e.key==="ArrowLeft"||e.key==="ArrowRight"){e.preventDefault();const i=active===null?dates.length-1:dates.indexOf(active);
          setHover(dates[Math.max(0,Math.min(dates.length-1,i+(e.key==="ArrowLeft"?-1:1)))]);}}}>
        <rect x={left} y={top} width={right-left} height={bottom-top} fill="#283438"/>
        {Array.from({length:5},(_,i)=>{const v=ymin+(ymax-ymin)*i/4;return <g key={i}>
          <line x1={left} x2={right} y1={y(v)} y2={y(v)} stroke="#435156"/><text x={left-8} y={y(v)+4} textAnchor="end">{Math.round(v)}</text></g>})}
        {Array.from({length:xmin===xmax?1:5},(_,i)=>{const d=xmin+(xmax-xmin)*i/4;return <text key={i} x={x(d)} y={bottom+18}
          textAnchor={xmin===xmax?"middle":i===0?"start":i===4?"end":"middle"}>{dateLabel(d)}</text>})}
        <path d={`M ${left} ${top} V ${bottom} H ${right}`} fill="none" stroke="#718087"/>
        {daily.map(s=><g key={s.key}><polyline points={s.points.map(p=>x(p.x)+","+y(p.y)).join(" ")} fill="none" stroke={s.color} strokeWidth="1.5" strokeLinejoin="round"/>
          {s.points.map(p=><circle key={p.x} cx={x(p.x)} cy={y(p.y)} r="2.4" fill={s.color}/>)}</g>)}
        {active!==null&&<line x1={x(active)} x2={x(active)} y1={top} y2={bottom} stroke="#e4d3a0" strokeDasharray="3 3"/>}
        <text x={(left+right)/2} y="228" textAnchor="middle" className="axis-title">Date</text>
        <text transform="translate(15 105) rotate(-90)" textAnchor="middle" className="axis-title">Rating</text>
      </svg></div>
      <div className="chart-readout" aria-live="polite">{active===null?"Hover or use arrow keys to inspect a day.":dateLabel(active)+" · "+
        daily.flatMap(s=>s.points.filter(p=>p.x===active).map(p=>s.name+": "+p.y)).join(" · ")}</div>
    </>}
  </section>
}
