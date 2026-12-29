import React, { useState } from "react";
import { indiaDay } from "./indiaTime";
import type { Progress } from "./progressApi";

const series=[
  {key:"chesscom",name:"Chess.com Rapid",color:"#ef626b"},
  {key:"gambit",name:"Gambit estimate",color:"#32d5c5"},
  {key:"general_puzzle",name:"Puzzle skill",color:"#b582f1"},
  {key:"notation",name:"Notation skill",color:"#e5a75a"}
] as const;
const day=86400000;
const dayValue=(date:string)=>Date.parse(indiaDay(date)+"T00:00:00Z");
const dateLabel=(n:number)=>new Date(n).toLocaleDateString(undefined,{month:"short",day:"numeric",timeZone:"UTC"});

export function RatingChart({ratings,duration,setDuration}:{ratings:Progress["ratings"];duration:string;setDuration:(v:string)=>void}){
  const [hover,setHover]=useState<number|null>(null),[cursorX,setCursorX]=useState<number|null>(null);
  const today=dayValue(new Date().toISOString());
  const daily=series.map(s=>{
    const days=new Map<number,number>();
    [...(ratings[s.key]??[])].sort((a,b)=>Date.parse(a.date)-Date.parse(b.date)).forEach(p=>{
      const d=dayValue(p.date);
      if(Number.isFinite(d)&&d<=today&&(duration==="All"||d>=today-(Number(duration)-1)*day))days.set(d,p.rating);
    });
    return {...s,points:[...days].map(([x,y])=>({x,y}))};
  });
  const dates=[...new Set(daily.flatMap(s=>s.points.map(p=>p.x)))].sort((a,b)=>a-b);
  const values=daily.flatMap(s=>s.points.map(p=>p.y));
  const left=62,right=620,top=16,bottom=190;
  const xmin=duration==="All"?(dates[0]??today):today-(Number(duration)-1)*day;
  const xmax=today+3*day;
  const low=Math.floor((Math.min(...values,Infinity)-25)/50)*50;
  const high=Math.ceil((Math.max(...values,-Infinity)+25)/50)*50;
  const ymin=values.length?low:0,ymax=values.length?Math.max(high,low+50):100;
  const x=(v:number)=>xmin===xmax?(left+right)/2:left+(v-xmin)/(xmax-xmin)*(right-left);
  const y=(v:number)=>bottom-(v-ymin)/(ymax-ymin)*(bottom-top);
  const active=hover!==null&&dates.includes(hover)?hover:null;
  const activePoints=active===null?[]:daily.flatMap(s=>s.points.filter(p=>p.x===active).map(p=>({name:s.name,color:s.color,value:p.y,py:y(p.y)})));
  const tipWidth=164,tipHeight=25+activePoints.length*17;
  const tipX=active===null?left:Math.max(left,Math.min(right-tipWidth,x(active)+(x(active)>right-tipWidth-12?-tipWidth-10:10)));
  const tipY=Math.max(top+3,Math.min(bottom-tipHeight-3,Math.min(...activePoints.map(p=>p.py))-tipHeight-8));
  function inspect(clientX:number,clientY:number,svg:SVGSVGElement){
    const point=svg.createSVGPoint();point.x=clientX;point.y=clientY;
    const matrix=svg.getScreenCTM();if(!matrix)return;
    const at=Math.max(left,Math.min(right,point.matrixTransform(matrix.inverse()).x));
    setCursorX(at);
    setHover(dates.reduce<number|null>((best,d)=>best===null||Math.abs(x(d)-at)<Math.abs(x(best)-at)?d:best,null));
  }
  return <section className="card rating-card"><div className="row"><h2>Rating progress</h2>
    <label className="chart-duration">Duration <select value={duration} onChange={e=>{setDuration(e.target.value);setHover(null);setCursorX(null)}}>
      {[["7","7 days"],["30","30 days"],["90","90 days"],["365","1 year"],["All","All time"]].map(([v,l])=><option key={v} value={v}>{l}</option>)}
    </select></label></div>
    <p className="hint">Compare the last recorded rating on each day across Rapid, Gambit, general puzzles and notation.</p>

    <div className="profile-chart-plot">{!dates.length?<p className="empty">No ratings recorded in this period.</p>:<>
      <div className="line-chart daily-rating-chart"><svg viewBox="0 0 640 280" role="img" aria-label="Daily ratings by date" tabIndex={0}
        onPointerMove={e=>inspect(e.clientX,e.clientY,e.currentTarget)} onPointerLeave={()=>{setHover(null);setCursorX(null)}} onBlur={()=>{setHover(null);setCursorX(null)}}
        onKeyDown={e=>{if(e.key==="ArrowLeft"||e.key==="ArrowRight"){e.preventDefault();const i=active===null?dates.length-1:dates.indexOf(active);
          const d=dates[Math.max(0,Math.min(dates.length-1,i+(e.key==="ArrowLeft"?-1:1)))];setHover(d);setCursorX(x(d));}}}>
        <rect x={left} y={top} width={right-left} height={bottom-top} fill="#283438"/>
        {Array.from({length:5},(_,i)=>{const v=ymin+(ymax-ymin)*i/4;return <g key={i}>
          <line x1={left} x2={right} y1={y(v)} y2={y(v)} stroke="#435156"/><text x={left-8} y={y(v)+4} textAnchor="end">{Math.round(v)}</text></g>})}
        {Array.from({length:xmin===xmax?1:5},(_,i)=>{const d=xmin+(xmax-xmin)*i/4;return <text key={i} x={x(d)} y={bottom+18}
          textAnchor={xmin===xmax?"middle":i===0?"start":i===4?"end":"middle"}>{dateLabel(d)}</text>})}
        <path d={`M ${left} ${top} V ${bottom} H ${right}`} fill="none" stroke="#718087"/>
        {daily.map(s=><g key={s.key}><polyline points={s.points.map(p=>x(p.x)+","+y(p.y)).join(" ")} fill="none" stroke={s.color} strokeWidth="1.5" strokeLinejoin="round"/>
          {s.points.map(p=><circle key={p.x} cx={x(p.x)} cy={y(p.y)} r="2.4" fill={s.color}/>)}</g>)}
        {cursorX!==null&&<line x1={cursorX} x2={cursorX} y1={top} y2={bottom} stroke="#e4d3a0" strokeDasharray="3 3"/>}
        <text x={(left+right)/2} y="275" textAnchor="middle" className="axis-title">Date</text>
        <text transform="translate(15 105) rotate(-90)" textAnchor="middle" className="axis-title">Rating</text>
        {active!==null&&<g className="rating-svg-tooltip" pointerEvents="none" aria-live="polite">
          <rect x={tipX} y={tipY} width={tipWidth} height={tipHeight} rx="7" fill="#20312f" stroke="#658279"/>
          <text x={tipX+10} y={tipY+16} className="tooltip-date">{dateLabel(active)}</text>
          {activePoints.map((p,i)=><g key={p.name}><circle cx={tipX+12} cy={tipY+29+i*17} r="3" fill={p.color}/><text x={tipX+20} y={tipY+33+i*17}>{p.name}: {p.value}</text></g>)}
        </g>}
      </svg></div>
    </>}</div>
    <div className="rating-legend">{daily.map(s=><span key={s.key}><i style={{background:s.color}}/>{s.name}</span>)}</div>
  </section>
}
