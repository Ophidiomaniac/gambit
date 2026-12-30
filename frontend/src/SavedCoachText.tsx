import { useEffect, useLayoutEffect, useRef, useState } from "react";

function voiceUnavailable(){
  try{return !("speechSynthesis" in window)||localStorage.getItem("gambit-coach-voice")==="off"}catch{return true}
}
function textKey(text:string){
  let hash=2166136261;
  for(let i=0;i<text.length;i++)hash=Math.imul(hash^text.charCodeAt(i),16777619);
  return text.length+":"+(hash>>>0).toString(36);
}
function seen(key: string) {
  try { return localStorage.getItem(key) === "1" || sessionStorage.getItem(key) === "1"; } catch { return false; }
}

// Reveal at a steady pace independently of browser speech boundary events.
export function SavedCoachText({id,text,className,complete=true}: {
  id?: string; text: string; className?: string; complete?: boolean;
}) {
  const source=text.replace(/\s+/g," ").trim();
  const storageKey=id ? "gambit-coach-seen:"+id : complete&&source ? "gambit-coach-seen:text:"+textKey(source) : "";
  const element=useRef<HTMLParagraphElement>(null);
  const alreadySeen=useRef(!!storageKey&&seen(storageKey));
  const [skipped,setSkipped]=useState(alreadySeen.current);
  const shown=useRef(alreadySeen.current?source:"");
  const clock=useRef({last:0,credit:0});
  const viewport=useRef<HTMLSpanElement>(null);
  const pen=useRef<HTMLSpanElement>(null);
  const [visible,setVisible]=useState(shown.current);
  const [overflow,setOverflow]=useState(false);
  const [spokenText,setSpokenText]=useState("");
  const [voiceOff,setVoiceOff]=useState(voiceUnavailable);
  const atBottom=useRef(false);
  useEffect(()=>{
    // Remember opening immediately, even if the learner leaves mid-sentence.
    if(storageKey&&source){try{localStorage.setItem(storageKey,"1")}catch{/* optional */}}
  },[storageKey,source]);
  useEffect(()=>{
    function interrupt(event:Event){
      const d=(event as CustomEvent<{targets:Element[]}>).detail;
      if(!element.current||!d?.targets.some(el=>el===element.current))return;
      alreadySeen.current=true;shown.current=source;setVisible(source);setSkipped(true);
      setSpokenText(source);
    }
    window.addEventListener("gambit-coach-interrupt",interrupt);
    return ()=>window.removeEventListener("gambit-coach-interrupt",interrupt);
  },[source]);
  useEffect(()=>{
    function completed(event:Event){
      const detail=(event as CustomEvent<{element:Element;text:string;interrupted?:boolean}>).detail;
      if(detail.element!==element.current||!source.startsWith(detail.text))return;
      setSpokenText(detail.text);
      if(detail.interrupted){alreadySeen.current=true;shown.current=source;setVisible(source);setSkipped(true);}
    }
    const updateVoice=()=>setVoiceOff(voiceUnavailable());
    window.addEventListener("gambit-coach-narration-complete",completed);
    window.addEventListener("gambit-voice-change",updateVoice);
    return ()=>{
      window.removeEventListener("gambit-coach-narration-complete",completed);
      window.removeEventListener("gambit-voice-change",updateVoice);
    };
  },[source]);
  useEffect(()=>{
    if(!source){
      shown.current="";clock.current={last:0,credit:0};setVisible("");return;
    }
    if(alreadySeen.current||window.matchMedia("(prefers-reduced-motion: reduce)").matches){
      shown.current=source;setVisible(source);return;
    }
    if(!source.startsWith(shown.current)){
      shown.current="";clock.current={last:0,credit:0};setVisible("");
    }
    let frame=0;
    function draw(now:number){
      if(alreadySeen.current)return;
      const timer=clock.current;
      if(!timer.last)timer.last=now;
      timer.credit+=Math.max(0,Math.min(50,now-timer.last))/84;
      timer.last=now;
      const count=Math.min(source.length,shown.current.length+Math.floor(timer.credit));
      timer.credit-=Math.floor(timer.credit);
      if(count>shown.current.length){
        shown.current=source.slice(0,count);setVisible(shown.current);
      }
      if(shown.current.length<source.length)frame=requestAnimationFrame(draw);
      else{
        // Do not accumulate time while waiting for the next streamed token.
        timer.last=0;
        if(storageKey&&complete){try{localStorage.setItem(storageKey,"1")}catch{/* optional */}}
      }
    }
    frame=requestAnimationFrame(draw);
    return ()=>cancelAnimationFrame(frame);
  },[source,storageKey,complete]);
  const finished=complete&&visible.length>=source.length;
  useLayoutEffect(()=>{
    const box=viewport.current;
    if(!box)return;
    function position(){
      if(!box)return;
      if(finished)return;
      const marker=pen.current;
      if(!marker||!box.clientWidth)return;
      const distance=marker.getBoundingClientRect().left-box.getBoundingClientRect().left+box.scrollLeft;
      box.scrollLeft=Math.max(0,Math.floor(distance/box.clientWidth)*box.clientWidth);
      box.scrollTop=0;
    }
    position();
    const observer=new ResizeObserver(position);
    observer.observe(box);
    return ()=>observer.disconnect();
  },[visible,finished]);
  useLayoutEffect(()=>{
    const box=viewport.current;
    if(!box||!finished){setOverflow(false);return;}
    function measure(){if(box)setOverflow(box.scrollHeight>box.clientHeight+1);}
    measure();
    const observer=new ResizeObserver(measure);
    observer.observe(box);
    const page=box.querySelector(".coach-writing-page");
    if(page)observer.observe(page);
    return ()=>observer.disconnect();
  },[finished,source]);
  const narrationDone=voiceOff||spokenText===source||alreadySeen.current;
  useLayoutEffect(()=>{
    const box=viewport.current;
    if(!box||!finished){atBottom.current=false;return;}
    box.scrollLeft=0;
    if(!narrationDone){
      box.scrollTop=box.scrollHeight;
      atBottom.current=true;
      return;
    }
    if(!atBottom.current){box.scrollTop=0;return;}
    const frame=requestAnimationFrame(()=>{
      box.scrollTo({top:0,behavior:window.matchMedia("(prefers-reduced-motion: reduce)").matches?"auto":"smooth"});
      atBottom.current=false;
    });
    return ()=>cancelAnimationFrame(frame);
  },[finished,narrationDone]);
  return <p ref={element} className={(className??"")+" coach-writing-board"} data-coach-speech
    data-coach-source={source} data-coach-skip={skipped?"true":undefined} data-coach-live={complete?undefined:"true"}>
    <span ref={viewport} className={"coach-writing-window"+(finished?" finished":"")}
      tabIndex={finished?0:undefined} role={finished?"region":undefined} aria-label={finished?"Coach text":undefined}>
      <span className="coach-writing-page">{visible}{!finished&&<span ref={pen} className="coach-writing-pen" aria-hidden="true"/>}</span>
    </span>
    {finished&&overflow&&<span className="coach-scroll-hint" aria-hidden="true">scroll</span>}
    <span className="coach-pointer-overlay" aria-hidden="true"/>
  </p>;
}
