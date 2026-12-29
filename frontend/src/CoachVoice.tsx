import React, { useEffect, useState } from "react";

const preference="gambit-coach-voice";
const historyKey="gambit-coach-spoken";
function read(key:string):string|null { try{return localStorage.getItem(key)}catch{return null} }
function write(key:string,value:string){try{localStorage.setItem(key,value)}catch{/* Storage is optional. */}}
function fingerprint(text:string){
  let hash=2166136261;
  for(let i=0;i<text.length;i++)hash=Math.imul(hash^text.charCodeAt(i),16777619);
  return text.length+":"+(hash>>>0).toString(36);
}
function supported(){return typeof window!=="undefined"&&"speechSynthesis" in window&&"SpeechSynthesisUtterance" in window;}
function visibleText(el:Element){
  if(el.closest("[hidden]")||!el.getClientRects().length)return "";
  return (el.textContent??"").replace(/\s+/g," ").trim();
}

// One narrator for all coach views. Completed passages are remembered locally.
function installNarrator(){
  if(!supported())return ()=>{};
  const synth=window.speechSynthesis;
  let seen:string[]=[];
  try{seen=JSON.parse(read(historyKey)??"[]");if(!Array.isArray(seen))seen=[]}catch{seen=[]}
  let timer:ReturnType<typeof setTimeout>|undefined;
  let active:{el:Element;text:string;token:number}|null=null, generation=0;
  function stop(){
    generation++;active=null;synth.cancel();document.body.classList.remove("coach-speaking");
  }
  function scan(){
    if(read(preference)==="off"){if(active)stop();return}
    const elements=Array.from(document.querySelectorAll("[data-coach-speech]"));
    if(active&&(!active.el.isConnected||visibleText(active.el)!==active.text))stop();
    if(active)return;
    for(const el of elements){
      const text=visibleText(el), key=fingerprint(text);
      if(!text||seen.includes(key))continue;
      const token=++generation;
      active={el,text,token};
      const utterance=new SpeechSynthesisUtterance(text);
      utterance.rate=1;
      utterance.onstart=()=>{if(token===generation)document.body.classList.add("coach-speaking")};
      utterance.onend=()=>{
        if(token!==generation)return;
        seen=[...seen.filter(x=>x!==key),key].slice(-500);
        write(historyKey,JSON.stringify(seen));
        active=null;document.body.classList.remove("coach-speaking");schedule();
      };
      utterance.onerror=()=>{
        if(token!==generation)return;
        // Avoid repeated retries when a browser has no available voice.
        active=null;document.body.classList.remove("coach-speaking");
      };
      synth.speak(utterance);
      return;
    }
  }
  function schedule(){clearTimeout(timer);timer=setTimeout(scan,900)}
  const observer=new MutationObserver(schedule);
  observer.observe(document.body,{subtree:true,childList:true,characterData:true,attributes:true,attributeFilter:["hidden"]});
  window.addEventListener("gambit-voice-change",schedule);
  // Some browsers allow speech only after a user gesture.
  window.addEventListener("pointerdown",scan,{once:true});
  window.addEventListener("keydown",scan,{once:true});
  schedule();
  return ()=>{clearTimeout(timer);observer.disconnect();window.removeEventListener("gambit-voice-change",schedule);
    window.removeEventListener("pointerdown",scan);window.removeEventListener("keydown",scan);stop()};
}

export function CoachVoiceControl(){
  const [enabled,setEnabled]=useState(()=>read(preference)!=="off");
  useEffect(()=>installNarrator(),[]);
  function toggle(){
    const next=!enabled;write(preference,next?"on":"off");setEnabled(next);
    if(supported()){
      window.speechSynthesis.cancel();
      // A gesture helps browsers that require user activation for speech.
      if(next)window.speechSynthesis.speak(new SpeechSynthesisUtterance(""));
    }
    window.dispatchEvent(new Event("gambit-voice-change"));
  }
  return <button className="coach-voice-toggle" type="button" aria-pressed={enabled}
    disabled={!supported()} title={supported()?"Read new coach explanations aloud":"Speech is unavailable in this browser"}
    onClick={toggle}>Voice {enabled?"on":"off"}</button>;
}
