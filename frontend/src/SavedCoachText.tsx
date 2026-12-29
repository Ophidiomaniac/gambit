import { useEffect, useRef, useState } from "react";

function seen(key: string) {
  try { return sessionStorage.getItem(key) === "1"; } catch { return false; }
}

// Speech boundaries drive the reveal when available. The timer also works
// with voices and browsers that do not expose word boundaries.
export function SavedCoachText({id,text,className,complete=true}: {
  id?: string; text: string; className?: string; complete?: boolean;
}) {
  const storageKey=id ? "gambit-coach-seen:"+id : "";
  const source=text.replace(/\s+/g," ").trim();
  const element=useRef<HTMLParagraphElement>(null);
  const shown=useRef(seen(storageKey)&&storageKey?source:"");
  const speechDriven=useRef(false);
  const [visible,setVisible]=useState(shown.current);
  useEffect(()=>{
    function progress(event:Event){
      const detail=(event as CustomEvent<{element:Element;index:number;finished?:boolean}>).detail;
      if(detail.element!==element.current)return;
      speechDriven.current=!detail.finished;
      const next=source.slice(0,detail.index);
      if(next.length>shown.current.length){shown.current=next;setVisible(next);}
    }
    window.addEventListener("gambit-coach-speech-progress",progress);
    return ()=>window.removeEventListener("gambit-coach-speech-progress",progress);
  },[source]);
  useEffect(()=>{
    if(!source){shown.current="";setVisible("");return;}
    if((storageKey&&seen(storageKey))||window.matchMedia("(prefers-reduced-motion: reduce)").matches){
      shown.current=source;setVisible(source);return;
    }
    if(!source.startsWith(shown.current)){shown.current="";setVisible("");speechDriven.current=false;}
    let frame=0,last=performance.now(),credit=0;
    function draw(now:number){
      credit+=Math.min(100,now-last)/70;
      last=now;
      if(!speechDriven.current){
        const count=Math.min(source.length,shown.current.length+Math.floor(credit));
        credit-=Math.floor(credit);
        if(count>shown.current.length){shown.current=source.slice(0,count);setVisible(shown.current);}
      } else credit=0;
      if(shown.current.length<source.length)frame=requestAnimationFrame(draw);
      else if(storageKey&&complete){try{sessionStorage.setItem(storageKey,"1")}catch{/* optional */}}
    }
    frame=requestAnimationFrame(draw);
    return ()=>cancelAnimationFrame(frame);
  },[source,storageKey,complete]);
  return <p ref={element} className={className} data-coach-speech
    data-coach-source={source} data-coach-live={complete?undefined:"true"}>{visible}</p>;
}
