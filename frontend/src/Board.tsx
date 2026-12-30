import {interruptCoach} from "./coachNavigation";
import React, { useEffect, useLayoutEffect, useRef, useState } from "react";
import { narrationCue, type NarrationCue } from "./narrationCues";
import type { BoardInfo } from "./api";
import { Piece } from "./Piece";
import { quality } from "./classifications";
import { MoveSymbol } from "./Icon";
const files="abcdefgh";
export function squares(fen:string){
  const out:Record<string,string>={};
  fen.split(" ")[0].split("/").forEach((rank,row)=>{
    let col=0;
    for(const c of rank){if(/\d/.test(c))col+=Number(c);else out[files[col++]+(8-row)]=c}
  });
  return out;
}
function point(sq:string,flipped:boolean){
  const x=files.indexOf(sq[0]),y=8-Number(sq[1]);
  return flipped?[7-x+.5,7-y+.5]:[x+.5,y+.5];
}
type InsightMarker = "pin"|"fork"|"skewer"|"castle"|"double_check"|"discovered"|"file"|"passed"|"break"|"pawns"|"outpost"|"center"|"promotion"|"checkmate"|"check"|"capture"|"development";
export type InsightCue = {previewFen?:string;squares:string[];arrows:{from:string;to:string;label?:string;kind:"move"|"sacrifice"|"checkmate"|"attack"|"defend"|"control"|"trade_even"|"trade_gain"|"trade_reply"|"prevent"|"lost_control"|"hanging"|"threat"}[];
  markers?:{square:string;kind:InsightMarker}[];fen:string};
const insightColors={checkmate:"#ffc548",move:"#f09a3e",sacrifice:"#16b8b8",attack:"#ed5058",defend:"#4698f1",control:"#ffffff",trade_even:"#e6c648",trade_gain:"#4cce72",trade_reply:"#ec65a5",prevent:"#f09a3e",lost_control:"#89949e",hanging:"#4698f1",threat:"#ff705b"};
export type ArrowTheme = "stockfish" | "high" | "mine";
const arrowColors:Record<ArrowTheme,string[]> = {
  stockfish:["#167a50","#27965f","#4fae75"],
  high:["#7843bc","#9360cf","#ae83dc"],
  mine:["#008d92","#18a3a6","#52babb"]
};
function Arrow({move,flipped,rank,warning=false,narration=false,theme="stockfish",color,corner=false,dashed=false}:{move:string;flipped:boolean;rank:number;warning?:boolean;narration?:boolean;theme?:ArrowTheme;color?:string;corner?:boolean;dashed?:boolean}){
  let [x,y]=point(move.slice(0,2),flipped),[tx,ty]=point(move.slice(2,4),flipped);
  const len=Math.hypot(tx-x,ty-y); if(!len)return null;
  const dx=(tx-x)/len,dy=(ty-y)/len,nx=-dy,ny=dx;
  const inset=corner ? .30 : .10;
  if(corner){x+=dx*.32;y+=dy*.32;}
  const ex=tx-dx*inset,ey=ty-dy*inset;
  const head=corner?Math.min(.27,Math.hypot(ex-x,ey-y)*.48):.35;
  const width=corner?Math.min(.15,head*.62):.21,shaft=.09;
  const bx=ex-dx*head,by=ey-dy*head;
  const pts=[[x+nx*shaft,y+ny*shaft],[bx+nx*shaft,by+ny*shaft],[bx+nx*width,by+ny*width],[ex,ey],[bx-nx*width,by-ny*width],[bx-nx*shaft,by-ny*shaft],[x-nx*shaft,y-ny*shaft]];
  const fill=color??(narration?"#f09a3e":warning?"#e45252":arrowColors[theme][rank]);
  if(dashed)return <g opacity=".85">
    <line x1={x} y1={y} x2={bx} y2={by} stroke={fill} strokeWidth=".15" strokeDasharray=".19 .12"/>
    <polygon points={[[bx+nx*width,by+ny*width],[ex,ey],[bx-nx*width,by-ny*width]].map(p=>p.join(",")).join(" ")} fill={fill}/>
  </g>;
  return <polygon points={pts.map(p=>p.join(",")).join(" ")} fill={fill} opacity={narration ? .62 : warning ? .48 : [.78,.57,.40][rank]}/>;
}
function ExchangeLabel({from,to,label,flipped}:{from:string;to:string;label:string;flipped:boolean}){
  const [x,y]=point(from,flipped),[tx,ty]=point(to,flipped);
  const len=Math.hypot(tx-x,ty-y)||1;
  const cx=x+(tx-x)*.52-(ty-y)/len*.19,cy=y+(ty-y)*.52+(tx-x)/len*.19;
  return <g transform={`translate(${cx} ${cy})`}>
    <circle r=".16" fill="#243638" stroke="#e3f3ec" strokeWidth=".025"/>
    <text textAnchor="middle" dominantBaseline="central" fontSize=".20" fontWeight="700" fill="#fff">{label}</text>
  </g>;
}
function ArrowCross({from,to,flipped}:{from:string;to:string;flipped:boolean}){
  const [x,y]=point(from,flipped),[tx,ty]=point(to,flipped);
  const cx=(x+tx)/2,cy=(y+ty)/2,r=.13;
  return <g stroke="#ed5058" strokeWidth=".075" strokeLinecap="round">
    <line x1={cx-r} y1={cy-r} x2={cx+r} y2={cy+r}/>
    <line x1={cx-r} y1={cy+r} x2={cx+r} y2={cy-r}/>
  </g>;
}
function TacticMarker({square,kind,flipped}:{square:string;kind:InsightMarker;flipped:boolean}){
  const [x,y]=point(square,flipped);
  const paths={
    pin:"M8 3h8l-1 6 3 3v2H6v-2l3-3z M12 14v7",
    fork:"M12 21V11 M12 15L5 8V3 M12 15l7-7V3 M12 11V3",
    skewer:"M4 12h15 M15 8l4 4-4 4 M7 7v10 M11 8v8",
    castle:"M5 21V8h14v13 M4 8V3h4v3h3V3h3v3h3V3h3v5 M9 21v-6h6v6",
    double_check:"M5 5l6 7-6 7 M13 5l6 7-6 7",
    discovered:"M3 18l14-14 M11 4h6v6 M5 7l4 4",
    file:"M7 3v18 M12 3v18 M17 3v18",
    passed:"M12 21V4 M6 10l6-6 6 6",
    break:"M4 18l7-7 M11 11V5 M11 11h6 M15 19l5-5",
    pawns:"M8 4v16 M16 4v16 M5 8h6 M13 8h6",
    outpost:"M12 3l3 6 6 3-6 3-3 6-3-6-6-3 6-3z",
    center:"M5 5h14v14H5z M12 8v8 M8 12h8",
    promotion:"M4 18l2-9 5 4 3-8 4 8 3-4-2 9z M5 21h14",
    checkmate:"M4 18l2-9 5 4 3-8 4 8 3-4-2 9z M5 21h14",
    check:"M5 12l5 5L20 6",
    capture:"M4 12h15 M14 7l5 5-5 5 M5 6v12",
    development:"M5 19L19 5 M12 5h7v7"
  };
  return <g transform={`translate(${x-.32} ${y-.32})`}>
    <circle r=".18" fill="#29213e"/>
    <g transform="translate(-.13 -.13) scale(.01083)" fill="none" stroke="#e7d6ff" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round">
      <path d={paths[kind]}/>
    </g>
  </g>;
}
export function Board({fen,info,flipped,selected,last,onSelect,onMove,arrows,free,badge,warningArrow,wrongSquare,hintSquare,focusSquare,moveDuration=190,arrowTheme="stockfish",badgeAtEdge=false,insightCue}:{
  fen:string;info:BoardInfo|null;flipped:boolean;selected:string|null;last:string|null;
  onSelect:(sq:string)=>void;onMove:(from:string,to:string)=>void;arrows:string[];free:boolean;warningArrow?:string|null;badge?:{square:string;label:string}|null;
  wrongSquare?:string|null;hintSquare?:string|null;focusSquare?:string|null;moveDuration?:number;arrowTheme?:ArrowTheme;badgeAtEdge?:boolean;insightCue?:InsightCue|null;
}){
  const displayFen=insightCue?.fen===fen?(insightCue.previewFen??fen):fen;
  const pieces=squares(displayFen),ref=useRef<HTMLDivElement>(null),previous=useRef(displayFen),previousBase=useRef(fen);
  const [cue,setCue]=useState<NarrationCue|null>(null);
  const cueTimer=useRef<ReturnType<typeof setTimeout>|undefined>(undefined);
  useEffect(()=>{
    function receive(event:Event){
      if(insightCue!==undefined)return;
      const detail=(event as CustomEvent<{element:Element;text:string}>).detail;
      if(!detail?.element||!ref.current)return;
      let parent:Element|null=detail.element;
      while(parent&&!parent.querySelector(".board"))parent=parent.parentElement;
      if(!parent||!parent.contains(ref.current))return;
      const next=narrationCue(detail.text,info,last,fen);
      clearTimeout(cueTimer.current);setCue(next);
      cueTimer.current=setTimeout(()=>setCue(null),2000);
    }
    window.addEventListener("gambit-coach-board-cue",receive);
    return ()=>{window.removeEventListener("gambit-coach-board-cue",receive);clearTimeout(cueTimer.current)};
  },[fen,info,last,insightCue]);
  useEffect(()=>{setCue(null);clearTimeout(cueTimer.current)},[fen]);
  const visibleInsight=insightCue?.fen===fen?insightCue:null;
  const ranks=flipped?[1,2,3,4,5,6,7,8]:[8,7,6,5,4,3,2,1];
  const columns=flipped?[...files].reverse():[...files];
  useLayoutEffect(()=>{
    if(previousBase.current!==fen)interruptCoach("position");
    previousBase.current=fen;
    const before=squares(previous.current);previous.current=displayFen;
    if(!ref.current||window.matchMedia("(prefers-reduced-motion: reduce)").matches)return;
    const gone=Object.keys(before).filter(s=>pieces[s]!==before[s]);
    const added=Object.keys(pieces).filter(s=>before[s]!==pieces[s]);
    for(const to of added){
      const from=gone.find(s=>before[s]===pieces[to]&&s!==to);
      const el=ref.current.querySelector<HTMLElement>(`[data-square="${to}"] .piece-wrap`);
      if(!from||!el)continue;
      const [fx,fy]=point(from,flipped),[tx,ty]=point(to,flipped),size=el.getBoundingClientRect().width;
      el.animate([{transform:`translate(${(fx-tx)*size}px,${(fy-ty)*size}px)`},{transform:"translate(0,0)"}],
        {duration:moveDuration,easing:"cubic-bezier(.2,.75,.25,1)"});
    }
  },[displayFen,fen]);
  const targets=new Set(info?.legal.filter(m=>m.uci.slice(0,2)===selected).map(m=>m.uci.slice(2,4)));
  const canDrag=(sq:string)=>!!pieces[sq]&&(free||!!info?.legal.some(m=>m.uci.slice(0,2)===sq));
  return <div className={"board"+(badgeAtEdge?" badges-at-edge":"")} ref={ref} aria-label="Chessboard">
    {ranks.flatMap((rank,row)=>columns.map((file,col)=>{
      const sq=file+rank,piece=pieces[sq],dark=(files.indexOf(file)+rank)%2===1;
      const checked=!!info?.check && piece===(info.turn==="white"?"K":"k");
      return <button key={sq} data-square={sq}
        className={["square",dark?"dark":"light",selected===sq||hintSquare===sq?"selected":"",focusSquare===sq?"focus-piece":"",(visibleInsight?.squares.includes(sq)||cue?.squares.includes(sq))?"narration-square":"",checked?"in-check":"",last&&(last.slice(0,2)===sq||last.slice(2,4)===sq)?"last":""].join(" ")}
        aria-label={sq+(piece?" "+(piece===piece.toUpperCase()?"white ":"black ")+piece.toUpperCase():"")}
        onClick={()=>onSelect(sq)}
        onDragOver={e=>{if(free||targets.has(sq)){e.preventDefault();e.dataTransfer.dropEffect="move"}}}
        onDrop={e=>{e.preventDefault();const from=e.dataTransfer.getData("text/plain");if(/^[a-h][1-8]$/.test(from))onMove(from,sq)}}>
        {col===0&&<span className="rank-label">{rank}</span>}
        {row===7&&<span className="file-label">{file}</span>}
        {piece&&<span className="piece-wrap" draggable={canDrag(sq)}
          onDragStart={e=>{if(!canDrag(sq)){e.preventDefault();return}e.dataTransfer.setData("text/plain",sq);e.dataTransfer.effectAllowed="move";if(!free&&selected!==sq)onSelect(sq)}}>
          <Piece piece={piece}/></span>}
        {badge?.square===sq&&<span title={badge.label} role="img" aria-label={badge.label} className={"board-badge "+quality(badge.label)}><MoveSymbol label={badge.label}/></span>}
        {wrongSquare===sq&&<span className="board-badge q-blunder" role="img" aria-label="Incorrect move">×</span>}
        {targets.has(sq)&&<span className={piece?"capture":"target"}/>}
      </button>
    }))}
    {(!!arrows.length||!!warningArrow||!!cue?.arrow||!!visibleInsight?.arrows.length||!!visibleInsight?.markers?.length)&&<svg className="arrows" viewBox="0 0 8 8" aria-hidden="true">
      {visibleInsight?.arrows.map((a,i)=><React.Fragment key={i}>
        <Arrow move={a.from+a.to} flipped={flipped} rank={0} color={insightColors[a.kind]} corner dashed={a.kind==="threat"}/>
        {(a.kind==="prevent"||a.kind==="lost_control"||a.kind==="hanging")&&<ArrowCross from={a.from} to={a.to} flipped={flipped}/>}
      </React.Fragment>)}
      {visibleInsight?.arrows.map((a,i)=>a.label&&<ExchangeLabel key={i} from={a.from} to={a.to} label={a.label} flipped={flipped}/>)}
      {visibleInsight?.markers?.map((m,i)=><TacticMarker key={i} {...m} flipped={flipped}/>)}
      {cue?.arrow&&<Arrow move={cue.arrow} flipped={flipped} rank={0} narration/>}
      {warningArrow&&<Arrow move={warningArrow} flipped={flipped} rank={0} warning/>}
      {arrows.slice(0,3).map((m,i)=><Arrow key={i} move={m} rank={i} flipped={flipped} theme={arrowTheme}/>)}
    </svg>}
  </div>;
}
