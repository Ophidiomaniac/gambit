import React, { useId, useState } from "react";

type Point={x:number;y:number;label:string};
export function LineChart({points,xLabel,yLabel,formatX,formatY,onPick,split=false,selected}:{
  points:Point[];xLabel:string;yLabel:string;formatX:(n:number)=>string;formatY:(n:number)=>string;
  onPick?:(i:number)=>void;split?:boolean;selected?:number;
}){
  const [hover,setHover]=useState<number|null>(null);
  const id=useId().replaceAll(":","");
  const left=68,right=620,top=18,bottom=192,w=640,h=238;
  if(!points.length)return <p className="empty">No data in this range.</p>;
  const xmin=points[0].x,xmax=points[points.length-1].x;
  let ymin=Math.min(...points.map(p=>p.y)),ymax=Math.max(...points.map(p=>p.y));
  if(split){const cap=Math.max(100,Math.abs(ymin),Math.abs(ymax));ymin=-cap;ymax=cap}
  else {const pad=Math.max(25,(ymax-ymin)*.1);ymin-=pad;ymax+=pad}
  const x=(v:number)=>xmin===xmax?(left+right)/2:left+(v-xmin)/(xmax-xmin)*(right-left);
  const y=(v:number)=>bottom-(v-ymin)/(ymax-ymin)*(bottom-top);
  const coords=points.map(p=>x(p.x)+","+y(p.y)).join(" ");
  const area=split?left+","+y(0)+" "+coords+" "+x(xmax)+","+y(0):"";
  const active=hover??selected;
  const nearest=(clientX:number,rect:DOMRect)=>{
    const sx=(clientX-rect.left)/rect.width*w;
    let best=0;points.forEach((p,i)=>{if(Math.abs(x(p.x)-sx)<Math.abs(x(points[best].x)-sx))best=i});return best;
  };
  return <div className="line-chart">
    <svg viewBox={`0 0 ${w} ${h}`} role="img" aria-label={yLabel+" by "+xLabel}
      tabIndex={0} onMouseMove={e=>setHover(nearest(e.clientX,e.currentTarget.getBoundingClientRect()))}
      onMouseLeave={()=>setHover(null)} onBlur={()=>setHover(null)}
      onClick={e=>onPick?.(nearest(e.clientX,e.currentTarget.getBoundingClientRect()))}
      onKeyDown={e=>{if(e.key==="ArrowLeft"||e.key==="ArrowRight"){e.preventDefault();setHover(Math.max(0,Math.min(points.length-1,(hover??selected??0)+(e.key==="ArrowLeft"?-1:1))))}if(e.key==="Enter"&&active!=null)onPick?.(active)}}>
      <defs><clipPath id={id+"up"}><rect x={left} y={top} width={right-left} height={split?y(0)-top:0}/></clipPath>
        <clipPath id={id+"down"}><rect x={left} y={split?y(0):bottom} width={right-left} height={split?bottom-y(0):0}/></clipPath></defs>
      <rect x={left} y={top} width={right-left} height={bottom-top} fill="#283438"/>
      {split&&<><polygon points={area} fill="#e3e8e5" clipPath={`url(#${id}up)`} opacity=".8"/>
        <polygon points={area} fill="#10171b" clipPath={`url(#${id}down)`} opacity=".95"/></>}
      {Array.from({length:5},(_,i)=>{const v=ymin+(ymax-ymin)*i/4;return <g key={i}>
        <line x1={left} x2={right} y1={y(v)} y2={y(v)} stroke="#435156" strokeWidth="1"/>
        <text x={left-8} y={y(v)+4} textAnchor="end">{formatY(v)}</text></g>})}
      {Array.from({length:xmin===xmax?1:5},(_,i)=>{const v=xmin+(xmax-xmin)*i/4;return <g key={i}>
        <line x1={x(v)} x2={x(v)} y1={bottom} y2={bottom+5} stroke="#718087"/>
        <text x={x(v)} y={bottom+18} textAnchor={xmin===xmax?"middle":i===0?"start":i===4?"end":"middle"}>{formatX(v)}</text></g>})}
      <path d={`M ${left} ${top} V ${bottom} H ${right}`} fill="none" stroke="#718087"/>
      <polyline points={coords} fill="none" stroke="#77d8b2" strokeWidth="2.5" strokeLinejoin="round"/>
      {active!=null&&points[active]&&<line x1={x(points[active].x)} x2={x(points[active].x)} y1={top} y2={bottom} stroke="#f3ca69" strokeDasharray="4 3"/>}
      <text x={(left+right)/2} y="232" textAnchor="middle" className="axis-title">{xLabel}</text>
      <text transform="translate(15 105) rotate(-90)" textAnchor="middle" className="axis-title">{yLabel}</text>
    </svg>
    <div className="chart-readout" aria-live="polite">{active!=null&&points[active]?points[active].label:"Hover or use arrow keys to inspect a point."}</div>
  </div>
}
