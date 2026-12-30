import React,{useEffect,useRef,useState} from "react";
import {TeacherIcon} from "./TeacherIcon";
import type {InsightCue} from "./Board";

export type LessonFrame={fen:string;san:string|null;uci:string|null};
type Part={text:string;squares:string[];arrows:InsightCue["arrows"]};
export type LessonStep={type:"move"|"breather"|"reference"|"end";text:string;
  frames:LessonFrame[];line?:LessonFrame[];undo?:LessonFrame[][];parts:Part[]};
export type BoardLessonData={steps:LessonStep[];use_llm:boolean;human_available?:boolean};

export function BoardLesson({data,onFrame,onCue,locked=false,onReturn,previewReset=0}:{data:BoardLessonData;locked?:boolean;onReturn?:()=>void;previewReset?:number;
  onFrame:(frames:LessonFrame[])=>void;onCue:(cue:InsightCue|null)=>void}){
  const [index,setIndex]=useState(0),[part,setPart]=useState(0),[showing,setShowing]=useState(false);
  const frameCallback=useRef(onFrame),cueCallback=useRef(onCue);
  frameCallback.current=onFrame;cueCallback.current=onCue;
  const board=useRef<HTMLDivElement>(null),narrating=useRef(false);
  const [visible,setVisible]=useState(0);
  const [speechRange,setSpeechRange]=useState<{start:number;end:number}|null>(null);
  const step=data.steps[index];
  const stepKey=index+":"+step?.type+":"+step?.text+":"+step?.frames.at(-1)?.fen;
  useEffect(()=>{
    if(!step)return;
    setSpeechRange(null);
    if(window.matchMedia("(prefers-reduced-motion: reduce)").matches){setVisible(step.text.length);return;}
    setVisible(0);
    let id=0,start=0;
    const parts=step.parts.length?step.parts.map(p=>p.text):[step.text];
    function draw(now:number){
      if(narrating.current)return;
      if(!start)start=now;
      let elapsed=now-start,count=0,active=0;
      for(let i=0;i<parts.length;i++){
        const duration=parts[i].length*84;
        if(elapsed<duration){count+=Math.floor(elapsed/84);active=i;break;}
        count+=parts[i].length;active=i;elapsed-=duration;
        if(i<parts.length-1){
          if(elapsed<1400)break;
          elapsed-=1400;count++;
        }
      }
      setVisible(v=>Math.max(v,Math.min(step.text.length,count)));
      if(!narrating.current)setPart(active);
      if(count<step.text.length)id=requestAnimationFrame(draw);
    }
    id=requestAnimationFrame(draw);
    return ()=>cancelAnimationFrame(id);
  },[stepKey]);
  useEffect(()=>{
    if(!step)return;
    setPart(0);setShowing(false);narrating.current=false;
    let timer:ReturnType<typeof setTimeout>|undefined, cancelled=false;
    const undo=step.undo??[];
    function advance(i:number){
      if(cancelled)return;
      if(i<undo.length){frameCallback.current(undo[i]);timer=setTimeout(()=>advance(i+1),1000)}
      else frameCallback.current(step.frames);
    }
    advance(0);
    return ()=>{cancelled=true;clearTimeout(timer);cueCallback.current(null)};
  },[stepKey]);
  useEffect(()=>{setShowing(false)},[previewReset]);
  useEffect(()=>{
    if(!speechRange)return;
    if(window.matchMedia("(prefers-reduced-motion: reduce)").matches){
      setVisible(v=>Math.max(v,speechRange.end));return;
    }
    let id=0,startTime=0;
    function reveal(now:number){
      if(!startTime)startTime=now;
      const n=Math.min(speechRange!.end,speechRange!.start+Math.floor((now-startTime)/84));
      setVisible(v=>Math.max(v,n));
      if(n<speechRange!.end)id=requestAnimationFrame(reveal);
    }
    id=requestAnimationFrame(reveal);
    return ()=>cancelAnimationFrame(id);
  },[speechRange]);
  useEffect(()=>{
    function selectSpokenPart(index:number){
      let offset=0,chosen=0;
      (step?.parts??[]).forEach((p,i)=>{if(index>=offset)chosen=i;offset+=p.text.length+1});
      setPart(chosen);
    }
    function start(e:Event){
      const d=(e as CustomEvent<{element:Element;index:number;end:number}>).detail;
      if(!d||!board.current?.contains(d.element))return;
      narrating.current=true;
      setVisible(v=>Math.max(v,Math.min(step.text.length,d.index)));
      setSpeechRange({start:d.index,end:Math.min(step.text.length,d.end)});
      selectSpokenPart(d.index);
    }
    function progress(e:Event){
      const d=(e as CustomEvent<{element:Element;index:number;finished:boolean}>).detail;
      if(!d||!board.current?.contains(d.element))return;
      setVisible(v=>Math.max(v,Math.min(step.text.length,d.index)));
    }
    window.addEventListener("gambit-coach-speech-start",start);
    window.addEventListener("gambit-coach-speech-progress",progress);
    return ()=>{
      window.removeEventListener("gambit-coach-speech-start",start);
      window.removeEventListener("gambit-coach-speech-progress",progress);
    };
  },[stepKey]);
  useEffect(()=>{
    const p=step?.parts[part],f=step?.frames.at(-1);
    cueCallback.current(!showing&&p&&f?{fen:f.fen,squares:p.squares,arrows:p.arrows}:null);
  },[step,part,showing]);
  function go(n:number){if(showing||locked)return;setPart(0);setIndex(Math.max(0,Math.min(n,data.steps.length-1)))}
  if(!step)return null;
  return <section className="card coach-panel board-lesson">
    <h2><TeacherIcon/> Coach</h2>
    <div ref={board}><p key={index+":"+step.text} className="lesson-content coach-writing-board board-lesson-chalk"
      data-coach-speech data-coach-source={step.text}
      data-coach-segments={JSON.stringify(step.parts.length?step.parts.map(p=>p.text):[step.text])}>
      <span className="coach-writing-window finished"><span className="coach-writing-page">
        {step.parts.length?step.parts.map((p,i)=>{
          const offset=step.parts.slice(0,i).reduce((n,x)=>n+x.text.length+1,0);
          const text=p.text.slice(0,Math.max(0,visible-offset));
          return text?<React.Fragment key={i}><span onMouseEnter={()=>{if(!narrating.current)setPart(i)}} onClick={()=>{if(!narrating.current)setPart(i)}}>{text}</span>{" "}</React.Fragment>:null;
        }):step.text.slice(0,visible)}
      </span></span>
      <span className="coach-pointer-overlay" aria-hidden="true"/>
    </p></div>
    <div className="coach-navigation">
      {locked&&onReturn?<button data-review-shortcut="return" onClick={onReturn}>Return to board</button>:
        showing?<button data-review-shortcut="return" onClick={()=>{setShowing(false);onFrame(step.frames)}}>Return to board</button>:
        !locked&&step.line&&step.line.length>step.frames.length&&<button data-review-shortcut="line"
          onClick={()=>{setShowing(true);onFrame(step.line!);onCue(null)}}>Show line on board</button>}
      <button data-review-shortcut="previous" disabled={locked||showing||!index} onClick={()=>go(index-1)}>Previous</button>
      <small>{index+1} / {data.steps.length}</small>
      <button data-review-shortcut="next" className="primary" disabled={locked||showing||index>=data.steps.length-1} onClick={()=>go(index+1)}>Next</button>
    </div>
  </section>
}
