import { insightColors, markerPaths, type InsightMarker } from "./coachSymbols";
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
export type InsightCue = {previewFen?:string;squares:string[];arrows:{from:string;to:string;label?:string;kind:"move"|"sacrifice"|"checkmate"|"attack"|"defend"|"control"|"trade_even"|"trade_gain"|"trade_reply"|"prevent"|"lost_control"|"hanging"|"threat"}[];
  markers?:{square:string;kind:InsightMarker}[];fen:string};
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

  return <g transform={`translate(${x-.32} ${y-.32})`}>
    <circle r=".18" fill="#29213e"/>
    <g transform="translate(-.13 -.13) scale(.01083)" fill="none" stroke="#e7d6ff" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round">
      <path d={markerPaths[kind]}/>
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
  const [studyNarration,setStudyNarration]=useState<Pick<InsightCue,"squares"|"arrows">|null>(null);
  const cueTimer=useRef<ReturnType<typeof setTimeout>|undefined>(undefined);
  useEffect(()=>{
    function receive(event:Event){
      if(insightCue!==undefined)return;
      const detail=(event as CustomEvent<{element:Element;text:string}>).detail;
      if(!detail?.element||!ref.current||detail.element.hasAttribute("data-coach-cues"))return;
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
  useEffect(()=>{
    function progress(event:Event){
      const d=(event as CustomEvent<{element:Element;index:number;finished?:boolean}>).detail;
      const root=ref.current;
      if(!d?.element||!root)return;
      let parent:Element|null=d.element;
      while(parent&&!parent.querySelector(".board"))parent=parent.parentElement;
      if(!parent?.contains(root))return;
      if(d.finished){setStudyNarration(null);return}
      const raw=d.element.getAttribute("data-coach-cues");
      if(!raw){setStudyNarration(null);return}
      try{
        const cues=JSON.parse(raw) as (Pick<InsightCue,"squares"|"arrows">&{start:number;end:number})[];
        const match=cues.find(c=>c.start<=d.index&&d.index<c.end);
        setStudyNarration(match??null);
      }catch{setStudyNarration(null)}
    }
    function stop(){setStudyNarration(null)}
    function narrationState(event:Event){
      const d=(event as CustomEvent<{element:Element;speaking:boolean}>).detail;
      if(!d||d.speaking)return;
      let parent:Element|null=d.element;
      while(parent&&!parent.querySelector(".board"))parent=parent.parentElement;
      if(parent&&ref.current&&parent.contains(ref.current))setStudyNarration(null);
    }
    window.addEventListener("gambit-coach-narration-state",narrationState);
    window.addEventListener("gambit-coach-speech-progress",progress);
    window.addEventListener("gambit-coach-interrupt",stop);
    return ()=>{window.removeEventListener("gambit-coach-speech-progress",progress);
      window.removeEventListener("gambit-coach-narration-state",narrationState);
      window.removeEventListener("gambit-coach-interrupt",stop)};
  },[]);
  useEffect(()=>{setCue(null);setStudyNarration(null);clearTimeout(cueTimer.current)},[fen]);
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
        className={["square",dark?"dark":"light",selected===sq||hintSquare===sq?"selected":"",focusSquare===sq?"focus-piece":"",(visibleInsight?.squares.includes(sq)||studyNarration?.squares.includes(sq)||cue?.squares.includes(sq))?"narration-square":"",checked?"in-check":"",last&&(last.slice(0,2)===sq||last.slice(2,4)===sq)?"last":""].join(" ")}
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
    {(!!arrows.length||!!warningArrow||!!cue?.arrow||!!visibleInsight?.arrows.length||!!visibleInsight?.markers?.length||!!studyNarration?.arrows.length)&&<svg className="arrows" viewBox="0 0 8 8" aria-hidden="true">
      {visibleInsight?.arrows.map((a,i)=><React.Fragment key={i}>
        <Arrow move={a.from+a.to} flipped={flipped} rank={0} color={insightColors[a.kind]} corner dashed={a.kind==="threat"}/>
        {(a.kind==="prevent"||a.kind==="lost_control"||a.kind==="hanging")&&<ArrowCross from={a.from} to={a.to} flipped={flipped}/>}
      </React.Fragment>)}
      {visibleInsight?.arrows.map((a,i)=>a.label&&<ExchangeLabel key={i} from={a.from} to={a.to} label={a.label} flipped={flipped}/>)}
      {visibleInsight?.markers?.map((m,i)=><TacticMarker key={i} {...m} flipped={flipped}/>)}
      {studyNarration?.arrows.map((a,i)=><Arrow key={"study:"+i} move={a.from+a.to} flipped={flipped} rank={0} color={insightColors[a.kind]} corner/>)}
      {cue?.arrow&&<Arrow move={cue.arrow} flipped={flipped} rank={0} narration/>}
      {warningArrow&&<Arrow move={warningArrow} flipped={flipped} rank={0} warning/>}
      {arrows.slice(0,3).map((m,i)=><Arrow key={i} move={m} rank={i} flipped={flipped} theme={arrowTheme}/>)}
    </svg>}
  </div>;
}
