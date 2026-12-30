import React,{useEffect,useMemo,useRef,useState} from "react";
import {TeacherIcon} from "./TeacherIcon";
import {useChalkScroll} from "./useChalkScroll";
import type {InsightCue} from "./Board";
import {exchangeFrames} from "./exchangeReplay";
import {resolveMateStep,type MatePlan} from "./matePlans";

export type LessonFrame={fen:string;san:string|null;uci:string|null};
const UNDO_DURATION_MS=2000;
const undoDelay=(count:number)=>UNDO_DURATION_MS/Math.max(1,count);
type Part={text:string;tone?:string;squares:string[];arrows:InsightCue["arrows"];markers?:InsightCue["markers"];mate_plan?:MatePlan};
export type LessonStep={silent?:boolean;type:"move"|"breather"|"reference"|"end";text:string;heading?:string;line_step?:number;line_total?:number;
  frames:LessonFrame[];line?:LessonFrame[];undo?:LessonFrame[][];parts:Part[]};
export type BoardLessonData={steps:LessonStep[];use_llm:boolean;human_available?:boolean};

function seen(key:string){
  try{return localStorage.getItem(key)==="1"||sessionStorage.getItem(key)==="1"}catch{return false}
}
function remember(key:string){try{localStorage.setItem(key,"1")}catch{/* optional */}}

// Keep self-analysis narration markers separate from reviews and lessons.
export function clearSelfBoardLessonMemory(){
  for(const storage of ["localStorage","sessionStorage"] as const){
    try{
      const store=window[storage];
      const keys=Array.from({length:store.length},(_,i)=>store.key(i));
      keys.forEach(key=>{
        if(key&&(key.startsWith("gambit-board-read:self:")||
          key.startsWith("gambit-coach-countdown:self:")))store.removeItem(key);
      });
    }catch{/* optional */}
  }
}
function hash(text:string){
  let n=2166136261;
  for(let i=0;i<text.length;i++)n=Math.imul(n^text.charCodeAt(i),16777619);
  return (n>>>0).toString(36);
}



function DoneBadge(){
  const ref=useRef<HTMLSpanElement>(null);
  useEffect(()=>{
    const motion=window.matchMedia("(prefers-reduced-motion: reduce)");
    const letters=Array.from(ref.current?.querySelectorAll("g")??[]);
    let animation:Animation|undefined,stopped=false,last:SVGGElement|undefined;
    function jump(){
      if(stopped||motion.matches||!letters.length)return;
      const choices=letters.filter(l=>l!==last);
      const letter=choices[Math.floor(Math.random()*choices.length)]??letters[0];
      last=letter;
      if(typeof letter.animate!=="function")return;
      animation=letter.animate([
        {transform:"translateY(0)"},
        {transform:"translateY(-5px)"},
        {transform:"translateY(0)"}
      ],{duration:340,easing:"ease-in-out"});
      animation.onfinish=jump;
    }
    jump();
    return ()=>{stopped=true;animation?.cancel()};
  },[]);
  return <span ref={ref} className="coach-done-badge" role="status" aria-label="Done!">
    <svg viewBox="0 0 58 26" aria-hidden="true">
      {Array.from("Done!").map((letter,i)=>{
        const x=[8,19,29,39,49][i],dx=x-28;
        const y=15+0.012*dx*dx;
        const angle=Math.atan(0.024*dx)*180/Math.PI;
        return <g key={i}><text x={x} y={y} textAnchor="middle"
          transform={`rotate(${angle} ${x} ${y})`}>{letter}</text></g>;
      })}
    </svg>
  </span>;
}

export function BoardLesson({data,onFrame,onPreview,onCue,locked=false,onReturn,previewReset=0,memoryKey="board",title="Coach",autoAdvance=false,atActual=true,onRegenerate,moveClass,embedded=false,onFinished,narrationCues,narrationIdentity}:{
  data:BoardLessonData;locked?:boolean;onReturn?:()=>void;onRegenerate?:()=>void;previewReset?:number;
  memoryKey?:string;title?:string;autoAdvance?:boolean;atActual?:boolean;moveClass?:string;embedded?:boolean;onFinished?:()=>void;narrationCues?:unknown[];narrationIdentity?:string;onFrame?:(frames:LessonFrame[])=>void;
  onPreview?:(frames:LessonFrame[])=>void;onCue:(cue:InsightCue|null)=>void
}){
  const [index,setIndex]=useState(0),[part,setPart]=useState(0),[showing,setShowing]=useState(false);
  const [hover,setHover]=useState<number|null>(null),[finished,setFinished]=useState(false);
  const [visible,setVisible]=useState(0),[speechUnavailable,setSpeechUnavailable]=useState<string|null>(null);
  const [replay,setReplay]=useState<{key:string;part:number;fen:string;arrow?:InsightCue["arrows"][number]}|null>(null);
  const [narratedKey,setNarratedKey]=useState<string|null>(null),[frameReadyKey,setFrameReadyKey]=useState<string|null>(null);
  // A review move owns its narration session. Changing the recorded move
  // remounts this component, so revisiting it narrates again.
  const [session]=useState(()=>typeof crypto.randomUUID==="function"?crypto.randomUUID():Date.now()+"-"+Math.random());
  const visited=useRef(new Set<string>());
  const [countdown,setCountdown]=useState<number|null>(null);
  const autoStopped=useRef(false);
  const visits=useRef<{key:string;first:boolean}>({key:"",first:false});
  const root=useRef<HTMLDivElement>(null),chalk=useRef<HTMLSpanElement>(null),speaking=useRef(false),completed=useRef(false);
  useChalkScroll(chalk,visible,finished);
  const callbacks=useRef({onFrame,onCue});callbacks.current={onFrame,onCue};
  // Exchange labels belong to the board arrows, never the chalk text or speech.
  const step=useMemo(()=>{
    const current=data.steps[index];
    if(!current)return current;
    const withoutLabels=(text:string)=>text.replace(/\([a-z]\)\s*/g,"");
    return resolveMateStep({...current,text:withoutLabels(current.text),
      parts:current.parts.map(p=>({...p,text:withoutLabels(p.text)}))},memoryKey);
  },[data,index,memoryKey]);
  const scope=memoryKey.startsWith("self:")?"self:":"";
  const key="gambit-board-read:"+scope+hash((narrationIdentity?"":"board-narration-v2|")+memoryKey+"|"+index+"|"+(step?.text??"")+"|"+(step?.frames.at(-1)?.fen??""));
  // Mark a step on entry, even if the user leaves before narration finishes.
  if(visits.current.key!==key){
    visits.current={key,first:autoAdvance?!visited.current.has(key):!seen("gambit-coach-countdown:"+scope+key)};
  }
  useEffect(()=>{
    if(!autoAdvance)remember("gambit-coach-countdown:"+scope+key);
  },[key]);
  useEffect(()=>{
    if(!step)return;
    const done=!!step.silent||(autoAdvance?visited.current.has(key):seen(key));
    // Opening a step consumes its automatic narration for this move session.
    if(autoAdvance)visited.current.add(key);
    speaking.current=false;completed.current=done;setShowing(false);setHover(null);setPart(0);
    setFinished(done);setNarratedKey(done?key:null);setVisible(done?step.text.length:0);
    let timer:ReturnType<typeof setTimeout>|undefined, interval:ReturnType<typeof setInterval>|undefined;
    if(!done){
      let voiceOff=false;
      try{voiceOff=localStorage.getItem("gambit-coach-voice")==="off"}catch{/* optional */}
      const waitForSpeech=!voiceOff&&
        "speechSynthesis" in window&&"SpeechSynthesisUtterance" in window;
      // A board passage can be queued behind another passage. Do not let the
      // visual fallback finish and suppress its speech while it is waiting.
      if(waitForSpeech&&speechUnavailable!==key)return;
      // Speech drives the reveal when available. This also covers muted or
      // unsupported speech engines without leaving the board blank.
      timer=setTimeout(()=>{
        if(speaking.current||completed.current)return;
        let count=0,idx=0,waitUntil=0;
        const parts=step.parts.length?step.parts.map(p=>p.text):[step.text];
        interval=setInterval(()=>{
          if(speaking.current||completed.current){clearInterval(interval);return;}
          if(root.current?.querySelector("[data-coach-replaying]")||performance.now()<waitUntil)return;
          count=Math.min(step.text.length,count+1);setVisible(count);
          if(idx<parts.length-1&&count>=parts.slice(0,idx+1).reduce((a,p)=>a+p.length+1,0)){
            idx++;setPart(idx);waitUntil=performance.now()+100;
          }
          if(count>=step.text.length){
            clearInterval(interval);completed.current=true;setFinished(true);setNarratedKey(key);if(!autoAdvance)remember(key);
          }
        },55);
      },1200);
    }
    return ()=>{clearTimeout(timer);clearInterval(interval)};
  },[key,speechUnavailable]);
  useEffect(()=>{if(finished)onFinished?.()},[finished,onFinished]);
  const frameAllowed=step?.type!=="breather"||narratedKey===key;
  useEffect(()=>{
    if(!step||!frameAllowed)return;
    let timer:ReturnType<typeof setTimeout>|undefined,cancelled=false;
    const undo=step.undo??[];
    function advance(i:number){
      if(cancelled)return;
      if(i<undo.length){timer=setTimeout(()=>{
        callbacks.current.onFrame?.(undo[i]);advance(i+1);
      },undoDelay(undo.length));}
      else {
        callbacks.current.onFrame?.(step.frames);
        if(step.type==="breather")setFrameReadyKey(key);
      }
    }
    advance(0);
    return ()=>{cancelled=true;clearTimeout(timer);callbacks.current.onCue(null)};
  },[key,frameAllowed]);
  useEffect(()=>{setShowing(false);setIndex(0)},[previewReset]);
  useEffect(()=>{
    if(!step)return;
    function choose(offset:number){
      let n=0,chosen=0;
      step.parts.forEach((p,i)=>{if(offset>=n)chosen=i;n+=p.text.length+1});
      setPart(chosen);
    }
    // Some speech engines never emit boundary events. Reveal continuously
    // while an utterance is speaking, using boundaries to catch up when available.
    let animation=0,revealed=0,limit=0,started=0,from=0;
    function stopAnimation(){cancelAnimationFrame(animation);animation=0;}
    function reveal(offset:number){
      revealed=Math.max(revealed,Math.min(step.text.length,offset));
      setVisible(revealed);choose(Math.max(0,revealed-1));
    }
    function tick(now:number){
      const next=Math.min(Math.max(from,limit-1),from+Math.floor((now-started)/60));
      if(next>revealed)reveal(next);
      if(next<limit-1)animation=requestAnimationFrame(tick);
    }
    function start(e:Event){
      const d=(e as CustomEvent<{element:Element;index:number;end:number}>).detail;
      if(!d||!root.current?.contains(d.element))return;
      stopAnimation();
      speaking.current=true;completed.current=false;setFinished(false);setNarratedKey(null);setHover(null);
      from=d.index;limit=d.end;revealed=d.index;started=performance.now();
      setVisible(d.index);choose(d.index);
      animation=requestAnimationFrame(tick);
    }
    function progress(e:Event){
      const d=(e as CustomEvent<{element:Element;index:number;finished:boolean}>).detail;
      if(!d||!root.current?.contains(d.element))return;
      if(d.finished)stopAnimation();
      reveal(d.index);
    }
    function complete(e:Event){
      const d=(e as CustomEvent<{element:Element;interrupted?:boolean}>).detail;
      if(!d||!root.current?.contains(d.element))return;
      stopAnimation();
      speaking.current=false;completed.current=true;setVisible(step.text.length);setFinished(true);
      if(!d.interrupted)setNarratedKey(key);
      else {visits.current.first=false;autoStopped.current=true;}
      if(!autoAdvance)remember(key);
    }
    function interrupt(e:Event){
      const d=(e as CustomEvent<{targets:Element[]}>).detail;
      if(!d?.targets.some(el=>root.current?.contains(el)))return;
      stopAnimation();
      speaking.current=false;completed.current=true;
      setVisible(step.text.length);setFinished(true);setHover(null);if(!autoAdvance)remember(key);
    }
    function unavailable(e:Event){
      const d=(e as CustomEvent<{element:Element}>).detail;
      if(d&&root.current?.contains(d.element)){
        stopAnimation();speaking.current=false;setSpeechUnavailable(key);
      }
    }
    window.addEventListener("gambit-coach-speech-unavailable",unavailable);
    window.addEventListener("gambit-coach-interrupt",interrupt);
    window.addEventListener("gambit-coach-speech-start",start);
    window.addEventListener("gambit-coach-speech-progress",progress);
    window.addEventListener("gambit-coach-narration-complete",complete);
    return ()=>{
      stopAnimation();
      window.removeEventListener("gambit-coach-speech-unavailable",unavailable);
      window.removeEventListener("gambit-coach-interrupt",interrupt);
      window.removeEventListener("gambit-coach-speech-start",start);
      window.removeEventListener("gambit-coach-speech-progress",progress);
      window.removeEventListener("gambit-coach-narration-complete",complete);
    };
  },[key]);
  // A short mating variation is an illustrative legal PV. Animate the
  // verified positions while the matching explanation is spoken.
  useEffect(()=>{
    const plan=step?.parts[part]?.mate_plan;
    if(!plan||showing||!visits.current.first)return;
    const frames=plan.frames;
    let timer:ReturnType<typeof setTimeout>|undefined,cancelled=false;
    const show=(i:number)=>{
      if(cancelled)return;
      if(i>=frames.length){rewind(frames.length-2);return}
      const f=frames[i];
      setReplay({key,part,fen:f.fen,arrow:{from:f.uci.slice(0,2),to:f.uci.slice(2,4),kind:f.kind}});
      timer=setTimeout(()=>show(i+1),1100);
    };
    const rewind=(i:number)=>{
      if(cancelled)return;
      timer=setTimeout(()=>{
        if(cancelled)return;
        if(i<0){setReplay(null);return}
        const f=frames[i];
        setReplay({key,part,fen:f.fen});
        rewind(i-1);
      },undoDelay(frames.length));
    };
    show(0);
    return ()=>{cancelled=true;clearTimeout(timer);setReplay(null)};
  },[key,part,showing]);
  // During a numbered exchange, preview each legal capture in order. Keep
  // the recorded game untouched, then rewind before the next spoken part.
  useEffect(()=>{
    if(!step||finished||showing)return;
    const p=step.parts[part],base=step.frames.at(-1);
    const speech=root.current?.querySelector<HTMLElement>("[data-coach-speech]");
    if(!p||p.mate_plan||!base||!speech)return;
    const frames=exchangeFrames(base.fen,p.arrows,base.uci??undefined,p.text);
    if(!frames.length)return;
    speech.setAttribute("data-coach-replaying","");
    let timer:ReturnType<typeof setTimeout>|undefined,cancelled=false;
    function forward(i:number){
      if(cancelled)return;
      if(i<frames.length){
        setReplay({key,part,fen:frames[i].fen,arrow:frames[i].arrow});
        timer=setTimeout(()=>forward(i+1),2500);
      }else rewind(frames.length-2);
    }
    function rewind(i:number){
      if(cancelled)return;
      timer=setTimeout(()=>{
        if(cancelled)return;
        if(i>=0){
          setReplay({key,part,fen:frames[i].fen});
          rewind(i-1);
        }else{
          setReplay(null);
          speech!.removeAttribute("data-coach-replaying");
          window.dispatchEvent(new Event("gambit-voice-change"));
        }
      },undoDelay(frames.length));
    }
    forward(0);
    return ()=>{
      cancelled=true;clearTimeout(timer);
      speech.removeAttribute("data-coach-replaying");
      setReplay(null);
      window.dispatchEvent(new Event("gambit-voice-change"));
    };
  },[key,part,finished,showing]);
  useEffect(()=>{
    const active=replay?.key===key?replay.part:hover!==null?hover:finished?null:part;
    const p=active===null?null:step?.parts[active],f=step?.frames.at(-1);
    const preview=replay&&replay.key===key&&replay.part===active?replay:null;
    callbacks.current.onCue(!showing&&p&&f?{fen:f.fen,
      previewFen:preview?.fen,squares:preview?[]:p.squares,
      arrows:preview?(preview.arrow?[preview.arrow]:[]):p.arrows,
      markers:preview?undefined:p.markers}:null);
    return ()=>callbacks.current.onCue(null);
  },[step,part,hover,finished,showing,replay,key]);
  useEffect(()=>{
    setCountdown(null);
    if(!autoAdvance||!finished||replay||(step?.type==="breather"&&frameReadyKey!==key)||showing||locked||index>=data.steps.length-1||
       autoStopped.current||!visits.current.first)return;
    const board=root.current;
    if(board?.matches(":hover")){autoStopped.current=true;return;}
    const duration=step?.type==="breather"?2000:3000;
    const deadline=Date.now()+duration;
    setCountdown(duration/1000);
    function cancel(){
      autoStopped.current=true;setCountdown(null);
      clearInterval(tick);clearTimeout(advance);
    }
    function hoverBoard(){cancel();}
    const tick=setInterval(()=>setCountdown(Math.max(1,Math.ceil((deadline-Date.now())/1000))),100);
    const advance=setTimeout(()=>{
      clearInterval(tick);setCountdown(null);setIndex(i=>Math.min(i+1,data.steps.length-1));
    },duration);
    document.addEventListener("pointerdown",cancel,true);
    document.addEventListener("click",cancel,true);
    board?.addEventListener("pointerenter",hoverBoard);
    return ()=>{
      clearInterval(tick);clearTimeout(advance);
      document.removeEventListener("pointerdown",cancel,true);
      document.removeEventListener("click",cancel,true);
      board?.removeEventListener("pointerenter",hoverBoard);
    };
  },[autoAdvance,finished,showing,locked,index,key,frameReadyKey,step?.type,data.steps.length,replay]);
  function go(n:number){
    if(showing||locked)return;
    setIndex(Math.max(0,Math.min(n,data.steps.length-1)));
  }
  if(!step)return null;
  return <section className="card coach-panel board-lesson">
    {!embedded&&<div className="row"><h2><TeacherIcon/> {title}
      {autoAdvance&&step.heading&&<span className="coach-step-heading">{step.heading}
        {step.line_step&&step.line_total? <small className="coach-line-count">{step.line_step} / {step.line_total}</small>:null}</span>}</h2>
      {onRegenerate&&<button onClick={onRegenerate}>Generate insight</button>}</div>}
    <div ref={root}><p key={key} className="lesson-content coach-writing-board board-lesson-chalk"
      data-coach-speech data-coach-identity={narrationIdentity??(autoAdvance?("review:"+session+":"+key):key)} data-coach-source={step.text} data-coach-skip={finished||step.silent?"true":undefined}
      data-coach-cues={narrationCues?JSON.stringify(narrationCues):undefined}
      data-coach-class={index===0?moveClass:undefined}
      data-coach-prosody={JSON.stringify(step.parts.map(p=>({tone:p.tone,markers:p.markers?.map(m=>m.kind)})))}
      data-coach-segments={JSON.stringify(step.parts.length?step.parts.map(p=>p.text):[step.text])}>
      <span ref={chalk} className={"coach-writing-window"+(finished?" finished":"")}><span className="coach-writing-page">
        {step.parts.length?step.parts.map((p,i)=>{
          const offset=step.parts.slice(0,i).reduce((n,x)=>n+x.text.length+1,0);
          const text=p.text.slice(0,Math.max(0,visible-offset));
          return text?<React.Fragment key={i}><span className={finished?"insight-text "+(hover===i?"insight-hover":""):""}
            onMouseEnter={()=>{if(finished&&!showing)setHover(i)}} onMouseLeave={()=>setHover(null)}
            onFocus={()=>{if(finished&&!showing)setHover(i)}} onBlur={()=>setHover(null)}
            tabIndex={finished&&!showing?0:undefined}>{text}</span>{" "}</React.Fragment>:null;
        }):step.text.slice(0,visible)}
      </span></span><span className="coach-pointer-overlay" aria-hidden="true"/>
      {finished&&narratedKey===key&&!step.silent&&<DoneBadge/>}
    </p></div>
    <div className="coach-navigation">
      {(autoAdvance||locked)&&onReturn&&<button data-review-shortcut="return" disabled={autoAdvance&&atActual}
        onClick={()=>{setIndex(0);setShowing(false);setHover(null);onCue(null);onReturn()}}>Return to actual game</button>}
      {!autoAdvance&&!locked&&(showing?
        <button data-review-shortcut="return" onClick={()=>{setShowing(false);onFrame?.(step.frames)}}>Return to board</button>:
        step.line&&step.line.length>step.frames.length&&<button data-review-shortcut="line"
          onClick={()=>{setShowing(true);setHover(null);onCue(null);(onPreview??onFrame)?.(step.line!)}}>Show line on board</button>)}
      {!locked&&data.steps.length>1&&<div className="coach-step-navigation">
        <button data-review-shortcut="previous" disabled={showing||!index} onClick={()=>go(index-1)}>Previous</button>
        <small>{index+1} / {data.steps.length}</small>
        <button data-review-shortcut="next" className={"primary coach-next"+(countdown!==null?" counting":"")}
          disabled={showing||index>=data.steps.length-1} onClick={()=>go(index+1)}>
          {countdown!==null&&<span className="coach-countdown-fill" aria-hidden="true"/>}<span className="coach-next-label">Next</span>
        </button>
      </div>}
    </div>
  </section>
}
