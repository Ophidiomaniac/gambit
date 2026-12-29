import React, { useEffect, useRef, useState } from "react";
import { reviewRequest } from "./reviewApi";
import { readCoachStream } from "./coachStream";

type Line={title:string;moves:string[]};
type Message={role:"user"|"assistant";content:string;ply:number;label:string;lines?:Line[]};
type Session={ply:number;messages:Message[]};
type Resolved={ply:number;label:string;lines:Line[]};
export function ReviewChat({runId,selectedPly,onLine}:{runId:number;selectedPly:number;
  onLine:(ply:number,line:Line)=>void}){
  const key="gambit-review-chat:"+runId;
  const [open,setOpen]=useState(false),[input,setInput]=useState(""),[busy,setBusy]=useState(false);
  const [error,setError]=useState("");
  const [session,setSession]=useState<Session|null>(()=>{
    try{const value=JSON.parse(sessionStorage.getItem(key)??"null");return value&&Array.isArray(value.messages)?value:null}catch{return null}
  });
  const controller=useRef<AbortController|null>(null);
  const bottom=useRef<HTMLDivElement>(null);
  useEffect(()=>()=>controller.current?.abort(),[]);
  useEffect(()=>{try{if(session)sessionStorage.setItem(key,JSON.stringify(session));else sessionStorage.removeItem(key)}catch{/* optional */}},[key,session]);
  useEffect(()=>{if(open)bottom.current?.scrollIntoView({block:"nearest"})},[open,session,busy]);
  async function send(){
    const question=input.trim();if(!question||busy)return;
    setBusy(true);setError("");
    try{
      const target=await reviewRequest<Resolved>(runId+"/chat/resolve",{selected_ply:selectedPly,question});
      const history=session?.ply===target.ply?session.messages:[];
      const user:Message={role:"user",content:question,ply:target.ply,label:target.label};
      const answer:Message={role:"assistant",content:"",ply:target.ply,label:target.label,lines:target.lines};
      setSession({ply:target.ply,messages:[...history,user,answer]});setInput("");
      const c=new AbortController();controller.current=c;
      const response=await fetch("/api/reviews/"+runId+"/chat",{method:"POST",signal:c.signal,
        headers:{"Content-Type":"application/json"},body:JSON.stringify({selected_ply:target.ply,question,
          history:history.map(m=>({role:m.role,content:m.content})).slice(-12)})});
      if(response.status===401)window.dispatchEvent(new Event("gambit-session-expired"));
      if(!response.ok)throw new Error("Coach chat could not start.");
      const text=await readCoachStream(response,content=>setSession(old=>old&&({...old,messages:old.messages.map((m,i)=>
        i===old.messages.length-1?{...m,content}:m)})));
      if(!text.trim())throw new Error("Coach returned an empty response.");
    }catch(e){
      setError(e instanceof Error?e.message:"Coach chat failed");
      setSession(old=>old&&({...old,messages:old.messages.filter((m,i)=>
        !(i===old.messages.length-1&&m.role==="assistant"&&!m.content))}));
    }finally{setBusy(false);controller.current=null}
  }
  return <div className="review-chat">
    {open&&<section className="review-chat-window" aria-label="Coach chat">
      <header><strong>Coach chat</strong><button onClick={()=>setOpen(false)} aria-label="Close coach chat">×</button></header>
      <p className="hint">Ask about the selected move or name a move, such as “Why 12...Nf6?” Changing focus clears this chat.</p>
      <div className="review-chat-messages">{session?.messages.map((m,i)=><article key={i} className={"chat-message "+m.role}>
        <small>{m.role==="user"?"You":"Coach"} · {m.label}</small><p>{m.content||"Thinking…"}</p>
        {m.role==="assistant"&&!!m.content&&m.lines?.length&&<details><summary>Show line on board</summary>
          {m.lines.map((line,j)=><button key={j} onClick={()=>onLine(m.ply,line)}>{line.title}</button>)}</details>}
      </article>)}<div ref={bottom}/></div>
      {error&&<p className="error" role="alert">{error}</p>}
      <form onSubmit={e=>{e.preventDefault();void send()}}><textarea value={input} maxLength={1200}
        placeholder="Ask about a move…" onChange={e=>setInput(e.target.value)} disabled={busy}
        onKeyDown={e=>{if(e.key==="Enter"&&!e.shiftKey){e.preventDefault();void send()}}}/>
        <button className="primary" disabled={busy||!input.trim()}>{busy?"Thinking…":"Send"}</button></form>
    </section>}
    <button className="review-chat-launch" onClick={()=>setOpen(v=>!v)} aria-expanded={open}>
      <svg viewBox="0 0 24 24" width="19" height="19" fill="none" stroke="currentColor" strokeWidth="1.8" aria-hidden="true"><path d="M4 4h16v12H9l-5 4z"/></svg>
      Coach chat</button>
  </div>;
}
