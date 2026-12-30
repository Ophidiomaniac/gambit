import {coachProsody, type CoachMood, type SpeechContext} from "./coachProsody";
import React, { useEffect, useState } from "react";
import {installCoachNavigation} from "./coachNavigation";

const preference="gambit-coach-voice";
const historyKey="gambit-coach-spoken";
function read(key:string):string|null { try{return localStorage.getItem(key)}catch{return null} }
function write(key:string,value:string){try{localStorage.setItem(key,value)}catch{/* Storage is optional. */}}
function fingerprint(text:string,element?:Element){
  const identity=element?.getAttribute("data-coach-identity");
  if(identity)text=identity+"|"+text;
  let hash=2166136261;
  for(let i=0;i<text.length;i++)hash=Math.imul(hash^text.charCodeAt(i),16777619);
  return text.length+":"+(hash>>>0).toString(36);
}
function supported(){return typeof window!=="undefined"&&"speechSynthesis" in window&&"SpeechSynthesisUtterance" in window;}
function visibleText(el:Element){
  if(el.closest("[hidden]")||!el.getClientRects().length)return "";
  function readNode(node:Node):string{
    if(node.nodeType===Node.TEXT_NODE)return node.textContent??"";
    if(!(node instanceof Element))return "";
    const text=Array.from(node.childNodes).map(readNode).join("");
    if(/^H[1-6]$/.test(node.tagName))return text.trim()+(/[.!?]$/.test(text.trim())?" ":". ");
    return /^(P|DIV|BR|LI)$/.test(node.tagName)?text+" ":text;
  }
  return (el.getAttribute("data-coach-source")??readNode(el)).replace(/\s+/g," ").trim();
}

const voiceKey="gambit-coach-voice-uri";
const teacherKey="gambit-coach-teacher";
const moodKey="gambit-coach-mood";
const expressionKey="gambit-coach-expression";
function readMood():CoachMood{
  const mood=read(moodKey);
  return mood==="calm"||mood==="animated"?mood:"natural";
}
function readExpression(){
  const value=read(expressionKey);
  return value===null?45:Math.max(0,Math.min(100,Number(value)||0));
}
function speechContext(el:Element,offset:number):SpeechContext{
  const context:SpeechContext={moveClass:el.getAttribute("data-coach-class")??undefined};
  try{
    const segments=JSON.parse(el.getAttribute("data-coach-segments")??"[]") as string[];
    const contexts=JSON.parse(el.getAttribute("data-coach-prosody")??"[]") as SpeechContext[];
    let end=0;
    for(let i=0;i<segments.length;i++){
      end+=segments[i].length+1;
      if(offset<end){
        const part=contexts[i]??{};
        return {...part,moveClass:i===0?context.moveClass:undefined,position:i};
      }
    }
  }catch{/* Plain coach text can omit segment metadata. */}
  return context;
}

const files:Record<string,string>={a:"A",b:"B",c:"C",d:"D",e:"E",f:"F",g:"G",h:"H"};
const ranks=["","one","two","three","four","five","six","seven","eight"];
const pieces:Record<string,string>={K:"king",Q:"queen",R:"rook",B:"bishop",N:"knight"};
function square(s:string){return files[s[0]]+" "+ranks[Number(s[1])]}
export function speechText(text:string){
  return text
    .replace(/\b(?:O|0)-(?:O|0)-(?:O|0)\b/g,"long castle")
    .replace(/\b(?:O|0)-(?:O|0)\b/g,"short castle")
    .replace(/\b([KQRBN])([a-h1-8]{0,2})(x?)([a-h][1-8])(?:=([QRBN]))?([+#])?(?![\w])/g,
      (_,piece:string,origin:string,capture:string,to:string,promotion:string,check:string)=>{
        const from=origin?(" from "+[...origin].map(c=>files[c]||ranks[Number(c)]).join(" ")):"";
        return pieces[piece]+from+(capture?" takes on ":" to ")+square(to)
          +(promotion?" promotes to "+pieces[promotion]:"")+(check==="#"?", checkmate":check==="+"?", check":"");
      })
    .replace(/\b([a-h])x([a-h][1-8])(?:=([QRBN]))?([+#])?(?![\w])/g,
      (_,from:string,to:string,promotion:string,check:string)=>files[from]+" takes on "+square(to)
        +(promotion?" and promotes to "+pieces[promotion]:"")+(check==="#"?", checkmate":check==="+"?", check":""))
    .replace(/\b([a-h][1-8])(?:=([QRBN]))?([+#])?(?![\w])/g,
      (_,to:string,promotion:string,check:string)=>square(to)
        +(promotion?" and promotes to "+pieces[promotion]:"")+(check==="#"?", checkmate":check==="+"?", check":""));
}
function englishVoices(){
  if(!supported())return [];
  return window.speechSynthesis.getVoices().filter(v=>/^en(?:-|_)/i.test(v.lang));
}
function voiceRank(v:SpeechSynthesisVoice){
  const natural=/natural|neural|premium|enhanced|google|siri/i.test(v.name)?10:0;
  const accent=/^en[-_]IN$/i.test(v.lang)?3:/^en[-_]GB$/i.test(v.lang)?2:1;
  return natural+accent;
}
function chooseVoice(){
  const voices=englishVoices();
  return voices.find(v=>v.voiceURI===read(voiceKey))??voices.sort((a,b)=>voiceRank(b)-voiceRank(a))[0];
}

// Narrate complete sentences as they arrive. Appended text never interrupts
// the current utterance; leaving a coach passage cancels its remaining speech.
function installNarrator(){
  if(!supported())return ()=>{};
  const synth=window.speechSynthesis;
  let seen:string[]=[];
  try{seen=JSON.parse(read(historyKey)??"[]");if(!Array.isArray(seen))seen=[]}catch{seen=[]}
  let timer:ReturnType<typeof setTimeout>|undefined;
  let active:{el:Element;text:string;offset:number;changed:number;speaking:boolean;token:number;utterance?:SpeechSynthesisUtterance}|null=null;
  let generation=0;
  let lastSpoken:{el:Element;text:string}|null=null;
  const interrupted=new WeakMap<Element,string>();
  const unavailable=new WeakMap<Element,string>();
  let queued=new Map<Element,string>();
  function rememberText(text:string,el?:Element){
    if(!text)return;
    const key=fingerprint(text,el);
    seen=[...seen.filter(x=>x!==key),key].slice(-500);
    write(historyKey,JSON.stringify(seen));
  }
  function narrationComplete(el:Element,text:string,spoken=false,interrupted=false){
    window.dispatchEvent(new CustomEvent("gambit-coach-narration-complete",{detail:{element:el,text,spoken,interrupted}}));
    window.dispatchEvent(new CustomEvent("gambit-coach-narration-state",{detail:{element:el,speaking:false}}));
  }
  function repeat(event:Event){
    const scope=(event as CustomEvent<{scope:Element}>).detail?.scope;
    if(!scope)return;
    const candidate=Array.from(scope.querySelectorAll("[data-coach-speech]")).find(el=>!!visibleText(el));
    const target=active&&scope.contains(active.el)?{el:active.el,text:active.text}:
      lastSpoken&&scope.contains(lastSpoken.el)?lastSpoken:
      candidate?{el:candidate,text:visibleText(candidate)}:null;
    if(!target?.el.isConnected)return;
    stop();
    interrupted.delete(target.el);unavailable.delete(target.el);
    seen=seen.filter(k=>k!==fingerprint(target.text,target.el));
    write(historyKey,JSON.stringify(seen));
    active={el:target.el,text:target.text,offset:0,changed:Date.now(),speaking:false,token:++generation};
    schedule();
  }
  function markInterrupted(el:Element,text:string){
    if(!text)return;
    interrupted.set(el,text);
    rememberText(text,el);
    el.removeAttribute("data-narrating");
    narrationComplete(el,text,false,true);
  }
  function stop(remember=true){
    // Invalidate callbacks before cancel(), which may synchronously fire events.
    generation++;
    clearTimeout(timer);timer=undefined;
    const old=active;active=null;
    synth.cancel();
    if(old){
      old.el.removeAttribute("data-narrating");
      if(remember)markInterrupted(old.el,old.text);
    }
    document.body.classList.remove("coach-speaking");
  }
  function interrupt(event:Event){
    const detail=(event as CustomEvent<{targets:Element[]}>).detail;
    stop();
    // Discard passages already queued on the old position as well.
    if((event as CustomEvent<{reason?:string}>).detail?.reason==="position"){
      for(const [el,text] of queued){
        if(el.isConnected&&text&&visibleText(el).startsWith(text))markInterrupted(el,visibleText(el));
      }
    }
    queued.clear();
    for(const el of detail?.targets??[]){
      const text=visibleText(el);
      if(text)markInterrupted(el,text);
    }
  }
  function schedule(){
    // Throttle rather than debounce. Continuous token updates must not
    // postpone narration until the stream has finished.
    if(timer===undefined)timer=setTimeout(()=>{timer=undefined;scan()},100);
  }
  function scan(){
    queued=new Map(Array.from(document.querySelectorAll("[data-coach-speech]")).map(el=>[el,visibleText(el)] as const).filter(([,text])=>!!text));
    if(read(preference)==="off"){if(active)stop();return}
    if(active){
      const current=visibleText(active.el);
      if(!active.el.isConnected||!current.startsWith(active.text)){
        // React may replace a passage while its new position is loading.
        // This is not a user interruption and must not mark it as read.
        stop(false)
      }
      else if(current!==active.text){active.text=current;active.changed=Date.now()}
    }
    if(!active){
      for(const el of Array.from(document.querySelectorAll("[data-coach-speech]"))){
        if(el.hasAttribute("data-coach-skip"))continue;
        const text=visibleText(el);
        const prior=interrupted.get(el);
        if(prior&&text.startsWith(prior)){
          rememberText(text);continue;
        }
        if(prior)interrupted.delete(el);
        if(!text||unavailable.get(el)===text||/^Coach is (preparing|reviewing)/i.test(text))continue;
        if(seen.includes(fingerprint(text,el))){narrationComplete(el,text);continue;}
        active={el,text,offset:0,changed:Date.now(),speaking:false,token:++generation};break;
      }
    }
    if(!active)return;
    const state=active;
    if(state.speaking)return;
    if(state.el.hasAttribute("data-coach-replaying")){schedule();return;}
    const rest=state.text.slice(state.offset);
    // Keep clauses together. In particular, never end a chunk on a
    // conjunction such as "or" or "and".
    const boundary=/(?:[!?]|(?<!\d)\.)(?:["'’”)]*)\s+/.exec(rest);
    const settled=Date.now()-state.changed>=800;
    const sentenceEnd=boundary?boundary.index+boundary[0].length:0;
    let length=sentenceEnd&&sentenceEnd<=240?sentenceEnd:0;
    // Board lessons supply exact sentence boundaries. Chess notation such as
    // f6. ends in a digit, so punctuation heuristics cannot split it safely.
    const segments=state.el.getAttribute("data-coach-segments");
    if(segments){
      try{
        const parts=JSON.parse(segments) as string[];
        let end=0;
        for(const part of parts){
          end+=part.length+1;
          if(end>state.offset){length=Math.min(rest.length,end-state.offset);break;}
        }
      }catch{/* fall back to ordinary sentence splitting */}
    }
    if(!length&&rest.length>=110){
      const commas=[...rest.slice(0,220).matchAll(/,\s+(?=\S)/g)];
      const comma=commas.filter(m=>(m.index??0)>=35).at(-1);
      if(comma)length=(comma.index??0)+comma[0].length;
    }
    if(!length&&rest.length>=280){
      let split=rest.lastIndexOf(" ",250);
      while(split>35&&/\b(?:or|and|to|the|a|with|of|for|but)$/i.test(rest.slice(0,split))){
        split=rest.lastIndexOf(" ",split-1);
      }
      if(split>35)length=split+1;
    }
    if(!length&&settled&&!state.el.hasAttribute("data-coach-live"))length=rest.length;
    if(length&&rest.slice(0,length).trim()){
      const end=state.offset+length;
      const raw=rest.slice(0,length);
      const spoken=speechText(raw.trim());
      const utterance=new SpeechSynthesisUtterance(spoken);
      function progress(index:number,finished=false){
        window.dispatchEvent(new CustomEvent("gambit-coach-speech-progress",{detail:{
          element:state.el,index:state.offset+Math.min(raw.length,Math.round(raw.length*index/Math.max(1,spoken.length))),finished
        }}));
      }
      const cueTimers:ReturnType<typeof setTimeout>[]=[];
      function clearCueTimers(){for(const timer of cueTimers)clearTimeout(timer);cueTimers.length=0}
      utterance.onboundary=e=>{if(state.token!==generation)return;clearCueTimers();progress(e.charIndex)};
      const voice=chooseVoice();if(voice){utterance.voice=voice;utterance.lang=voice.lang}
      else utterance.lang="en-IN";
      const prosody=coachProsody(raw,readMood(),readExpression(),speechContext(state.el,state.offset));
      utterance.rate=prosody.rate;utterance.pitch=prosody.pitch;utterance.volume=prosody.volume;
      state.speaking=true;
      state.utterance=utterance; // Keep the browser utterance alive until it ends.
      let started=0;
      function speechFailed(){
        clearCueTimers();
        if(state.token!==generation)return;
        unavailable.set(state.el,state.text);
        state.el.removeAttribute("data-narrating");
        document.body.classList.remove("coach-speaking");
        active=null;
        window.dispatchEvent(new CustomEvent("gambit-coach-speech-unavailable",{detail:{element:state.el}}));
        window.dispatchEvent(new CustomEvent("gambit-coach-narration-state",{detail:{element:state.el,speaking:false}}));
        schedule();
      }
      utterance.onstart=()=>{if(state.token===generation){
        started=performance.now();
        window.dispatchEvent(new CustomEvent("gambit-coach-speech-start",{detail:{element:state.el,index:state.offset,end:state.offset+raw.length}}));
        progress(0);
        // Some browser voices omit word-boundary events. Estimate only the
        // authored cue transitions until real speech boundaries arrive.
        const cueData=state.el.getAttribute("data-coach-cues");
        if(cueData){
          try{
            const cues=JSON.parse(cueData) as {start:number;end:number}[];
            const points=[...new Set(cues.flatMap(c=>[c.start,c.end]))].filter(n=>n>state.offset&&n<end);
            for(const point of points){
              const delay=(point-state.offset)/Math.max(1,raw.length)*spoken.length/(14*prosody.rate)*1000;
              cueTimers.push(setTimeout(()=>{
                if(state.token===generation)window.dispatchEvent(new CustomEvent("gambit-coach-speech-progress",
                  {detail:{element:state.el,index:point,finished:false}}));
              },delay));
            }
          }catch{/* optional annotations */}
        }
        state.el.setAttribute("data-narrating","");document.body.classList.add("coach-speaking");
        lastSpoken={el:state.el,text:state.text};
        window.dispatchEvent(new CustomEvent("gambit-coach-narration-state",{detail:{element:state.el,speaking:true}}));
        window.dispatchEvent(new CustomEvent("gambit-coach-board-cue",{detail:{element:state.el,text:raw}}));
      }};
      utterance.onend=()=>{
        clearCueTimers();
        if(state.token!==generation)return;
        // Some engines end immediately when speech was never actually played.
        if(!started||(spoken.length>20&&performance.now()-started<150)){speechFailed();return;}
        state.utterance=undefined;
        window.dispatchEvent(new CustomEvent("gambit-coach-speech-progress",{detail:{element:state.el,index:end,finished:true}}));
        state.offset=end;state.speaking=false;state.el.removeAttribute("data-narrating");
        document.body.classList.remove("coach-speaking");
        const heading=state.el.querySelector("h1,h2,h3,h4,h5,h6")?.textContent?.trim();
        const afterHeading=!!heading&&raw.trim().replace(/[.!?]$/,"")===heading.replace(/[.!?]$/,"");
        const boardLesson=!!state.el.closest(".board-lesson");
        const pause=boardLesson?100:afterHeading?300:/\b(?:plays?|played|moves?|moved|captures?|repl(?:y|ies))\b/i.test(raw)?300:0;
        clearTimeout(timer);timer=setTimeout(()=>{timer=undefined;scan()},pause);
      };
      utterance.onerror=speechFailed;
      try{synth.speak(utterance);}catch{speechFailed();}
      return;
    }
    if(settled&&!state.el.hasAttribute("data-coach-live")&&state.offset>=state.text.length){
      const key=fingerprint(state.text,state.el);
      seen=[...seen.filter(x=>x!==key),key].slice(-500);
      write(historyKey,JSON.stringify(seen));narrationComplete(state.el,state.text,true);active=null;schedule();return;
    }
    schedule();
  }
  const observer=new MutationObserver(schedule);
  observer.observe(document.body,{subtree:true,childList:true,characterData:true,attributes:true,attributeFilter:["hidden","data-coach-source","data-coach-live"]});
  window.addEventListener("gambit-voice-change",schedule);
  window.addEventListener("gambit-coach-repeat",repeat);
  window.addEventListener("gambit-coach-interrupt",interrupt);
  window.addEventListener("pointerdown",scan,{once:true});
  window.addEventListener("keydown",scan,{once:true});
  synth.addEventListener("voiceschanged",schedule);
  schedule();
  return ()=>{clearTimeout(timer);observer.disconnect();window.removeEventListener("gambit-voice-change",schedule);window.removeEventListener("gambit-coach-repeat",repeat);
    window.removeEventListener("gambit-coach-interrupt",interrupt);
    window.removeEventListener("pointerdown",scan);window.removeEventListener("keydown",scan);
    synth.removeEventListener("voiceschanged",schedule);stop(false)};
}

// Occasional gestures are independent of audio and never run off screen.
function installTeacherGestures(){
  if(window.matchMedia("(prefers-reduced-motion: reduce)").matches)return ()=>{};
  let next:ReturnType<typeof setTimeout>|undefined, end:ReturnType<typeof setTimeout>|undefined;
  let gesturing:Element|null=null;
  function schedule(){next=setTimeout(tap,2000+Math.random()*3000)}
  function tap(){
    const visible=Array.from(document.querySelectorAll("[data-coach-speech]")).filter(el=>{
      const r=el.getBoundingClientRect();
      return r.width>0&&r.height>0&&r.bottom>0&&r.top<window.innerHeight&&!el.closest("[hidden]");
    });
    gesturing=visible.find(el=>el.hasAttribute("data-narrating"))??visible[0]??null;
    if(gesturing){
      const count=1+Math.floor(Math.random()*3);
      gesturing.setAttribute("data-tapping",String(count));
      end=setTimeout(()=>{gesturing?.removeAttribute("data-tapping");gesturing=null},count*320+30);
    }
    schedule();
  }
  schedule();
  return ()=>{clearTimeout(next);clearTimeout(end);gesturing?.removeAttribute("data-tapping")};
}

export function CoachVoiceControl(){
  useEffect(()=>installTeacherGestures(),[]);
  const [enabled,setEnabled]=useState(()=>read(preference)!=="off");
  const [voices,setVoices]=useState<SpeechSynthesisVoice[]>(()=>englishVoices());
  const [voiceUri,setVoiceUri]=useState(()=>read(voiceKey)??"");
  const [mood,setMood]=useState<CoachMood>(readMood);
  const [expression,setExpression]=useState(readExpression);
  const [teacher,setTeacher]=useState(()=>read(teacherKey)==="male"?"male":"female");
  useEffect(()=>{document.body.dataset.coachTeacher=teacher;return ()=>{delete document.body.dataset.coachTeacher}},[teacher]);
  useEffect(()=>{
    const removeNavigation=installCoachNavigation();
    const stop=installNarrator();
    if(!supported())return ()=>{stop();removeNavigation()};
    const update=()=>setVoices(englishVoices());
    window.speechSynthesis.addEventListener("voiceschanged",update);update();
    return ()=>{window.speechSynthesis.removeEventListener("voiceschanged",update);stop();removeNavigation()};
  },[]);
  function toggle(){
    const next=!enabled;write(preference,next?"on":"off");setEnabled(next);
    if(supported()){
      window.dispatchEvent(new CustomEvent("gambit-coach-interrupt",{detail:{reason:"position",targets:[]}}));
      if(next)window.speechSynthesis.speak(new SpeechSynthesisUtterance(""));
    }
    window.dispatchEvent(new Event("gambit-voice-change"));
  }
  return <div className="coach-voice-control">
    <button className="coach-voice-toggle" type="button" aria-pressed={enabled}
      disabled={!supported()} title={supported()?"Read new coach explanations aloud":"Speech is unavailable in this browser"}
      onClick={toggle}>Voice {enabled?"on":"off"}</button>
    {supported()&&<details className="coach-voice-options"><summary aria-label="Choose coach voice" title="Choose coach voice">⋯</summary>
      <div className="coach-voice-menu"><label>Coach voice<select value={voiceUri} onChange={e=>{
        const value=e.target.value;write(voiceKey,value);setVoiceUri(value);
      }}><option value="">Automatic</option>{voices.map(v=><option key={v.voiceURI} value={v.voiceURI}>{v.name} · {v.lang}</option>)}</select></label>
      <label>Teacher appearance<select value={teacher} onChange={e=>{
        const value=e.target.value==="male"?"male":"female";write(teacherKey,value);setTeacher(value);
      }}><option value="female">Female teacher</option><option value="male">Male teacher</option></select></label>
      <label>Speaking mood<select value={mood} onChange={e=>{
        const value=e.target.value as CoachMood;write(moodKey,value);setMood(value);
      }}><option value="natural">Natural</option><option value="calm">Calm</option><option value="animated">Enthusiastic</option></select></label>
      <label>Expression · {expression}%<input type="range" min="0" max="100" value={expression} onChange={e=>{
        const value=Number(e.target.value);write(expressionKey,String(value));setExpression(value);
      }}/></label></div>
    </details>}
  </div>;
}
