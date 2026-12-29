import React, { useId, useState } from "react";
import type { Progress } from "./progressApi";
import { symbols } from "./classifications";
import { MoveSymbol } from "./Icon";

const classes=["Blunder","Miss","Mistake","Inaccuracy","Good","Book","Excellent","Best","Great","Brilliant"];
const colors=["#ed505d","#ef7045","#f49340","#e7ad49","#d5c562","#b7cf73","#8dce80","#60c69d","#42c4b6","#32d5c5"];

// Monotone cubic interpolation keeps the curve smooth without inventing peaks
// above or below the actual category percentages.
function smoothPath(points:{x:number;y:number}[]){
  if(!points.length)return "";
  if(points.length===1)return `M ${points[0].x} ${points[0].y}`;
  const slopes=points.slice(1).map((p,i)=>(p.y-points[i].y)/(p.x-points[i].x));
  const tangent=points.map((_,i)=>{
    if(i===0)return slopes[0];
    if(i===points.length-1)return slopes[slopes.length-1];
    const a=slopes[i-1],b=slopes[i];
    return a*b<=0?0:2*a*b/(a+b);
  });
  let path=`M ${points[0].x} ${points[0].y}`;
  for(let i=0;i<points.length-1;i++){
    const a=points[i],b=points[i+1],dx=(b.x-a.x)/3;
    path+=` C ${a.x+dx} ${a.y+tangent[i]*dx}, ${b.x-dx} ${b.y-tangent[i+1]*dx}, ${b.x} ${b.y}`;
  }
  return path;
}

export function MoveClassChart({counts}:{counts:Progress["retained_labels"]}){
  const [active,setActive]=useState<number|null>(null);
  const id=useId().replaceAll(":","");
  const total=Object.values(counts??{}).reduce((a,b)=>a+b,0);
  const values=classes.map(c=>total?100*(counts?.[c]??0)/total:0);
  const ceiling=Math.max(10,Math.ceil(Math.max(...values)/10)*10);
  const left=62,right=620,top=16,bottom=190;
  const x=(i:number)=>left+(i+1)*(right-left)/(classes.length+1);
  const y=(v:number)=>bottom-v/ceiling*(bottom-top);
  const points=values.map((v,i)=>({x:x(i),y:y(v)}));
  const curve=[{x:left,y:bottom},...points,{x:right,y:bottom}];
  const tipX=active===null?left:Math.max(left,Math.min(right-145,x(active)-72));
  const tipY=active===null?top:Math.max(top+2,Math.min(bottom-43,y(values[active])-49));
  function inspect(clientX:number,svg:SVGSVGElement){
    const matrix=svg.getScreenCTM();if(!matrix)return;
    const p=svg.createSVGPoint();p.x=clientX;p.y=0;
    const sx=p.matrixTransform(matrix.inverse()).x;
    setActive(Math.max(0,Math.min(classes.length-1,Math.round((sx-left)/(right-left)*(classes.length+1)-1))));
  }
  return <section className="card move-class-chart"><div className="row chart-heading"><h2>Move classification distribution</h2></div>
    <p className="hint">Share of all analyzed moves, with Tricky omitted from the curve.</p>
    <div className="profile-chart-plot">{!total?<p className="empty">No analyzed moves yet.</p>:
      <div className="line-chart"><svg viewBox="0 0 640 280" role="img" tabIndex={0}
        aria-label="Move classification percentages from blunder to brilliant. Use arrow keys to inspect."
        onPointerMove={e=>inspect(e.clientX,e.currentTarget)} onPointerDown={e=>inspect(e.clientX,e.currentTarget)}
        onPointerLeave={()=>setActive(null)} onBlur={()=>setActive(null)}
        onKeyDown={e=>{if(e.key==="ArrowLeft"||e.key==="ArrowRight"){e.preventDefault();
          setActive(i=>Math.max(0,Math.min(classes.length-1,(i??0)+(e.key==="ArrowLeft"?-1:1))))}}}>
        <defs><linearGradient id={id+"line"} gradientUnits="userSpaceOnUse" x1={left} x2={right} y1="0" y2="0">
          {colors.map((color,i)=><stop key={color} offset={i/(colors.length-1)*100+"%"} stopColor={color}/>)}
        </linearGradient></defs>
        <rect x={left} y={top} width={right-left} height={bottom-top} fill="#283438"/>
        {Array.from({length:5},(_,i)=>{const v=ceiling*i/4;return <g key={i}>
          <line x1={left} x2={right} y1={y(v)} y2={y(v)} stroke="#435156"/>
          <text x={left-8} y={y(v)+4} textAnchor="end">{Number(v.toFixed(1))}%</text></g>})}
        <path d={`M ${left} ${top} V ${bottom} H ${right}`} stroke="#718087" fill="none"/>
        {classes.map((label,i)=><g key={label}>
          <line x1={x(i)} x2={x(i)} y1={top} y2={bottom} stroke="#435156" strokeOpacity=".65"/>
          <line x1={x(i)} x2={x(i)} y1={bottom} y2={bottom+5} stroke="#718087"/>
          <g transform={`translate(${x(i)} ${bottom+14}) rotate(-38)`}>
            {label==="Good"?<>
              <g transform="translate(-45 -11)" color="#eef3f1"><MoveSymbol label="Good"/></g>
              <text className="class-axis-label" textAnchor="end">{label}</text>
            </>:<text className="class-axis-label" textAnchor="end">{symbols[label]} {label}</text>}
          </g>
        </g>)}
        <path d={smoothPath(curve)} stroke={`url(#${id}line)`} strokeWidth="1.7" strokeLinecap="round" fill="none"/>
        {points.map((p,i)=><circle key={classes[i]} cx={p.x} cy={p.y} r="3.3" fill={colors[Math.round((i+1)/(classes.length+1)*(colors.length-1))]} stroke="#192629" strokeWidth="1"/>)}
        <text transform="translate(13 95) rotate(-90)" textAnchor="middle" className="axis-title">Moves (%)</text>
        <text x={(left+right)/2} y="275" textAnchor="middle" className="axis-title">Classification</text>
        {active!==null&&<g pointerEvents="none">
          <line x1={x(active)} x2={x(active)} y1={top} y2={bottom} stroke="#dce9e3" strokeDasharray="3 3"/>
          <rect x={tipX} y={tipY} width="145" height="42" rx="6" fill="#20312f" stroke="#658279"/>
          <text x={tipX+9} y={tipY+16} className="class-axis-label">{classes[active]}</text>
          <text x={tipX+9} y={tipY+33} className="class-axis-label">{values[active].toFixed(1)}% · {counts?.[classes[active]]??0} moves</text>
        </g>}
      </svg></div>}</div>
    <p className="chart-count">{total.toLocaleString()} analyzed moves</p>
  </section>;
}
