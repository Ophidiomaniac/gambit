import type { Analysis, EngineLine } from "./api";

type Event = {type:string; depth?:number; engine?:string; lines?:EngineLine[]; message?:string};

export async function streamAnalysis(fen:string, signal:AbortSignal, update:(a:Analysis)=>void){
  const response=await fetch("/api/chess/analyse-stream",{
    method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({fen}),signal
  });
  if(response.status===401)window.dispatchEvent(new Event("gambit-session-expired"));
  if(!response.ok||!response.body)throw new Error("Unable to start Stockfish");
  const reader=response.body.getReader(),decoder=new TextDecoder();
  let buffer="";
  try{
    while(true){
      const {done,value}=await reader.read();
      buffer+=decoder.decode(value,{stream:!done});
      const parts=buffer.split("\n");buffer=parts.pop()??"";
      for(const part of parts){
        if(!part.trim())continue;
        const event=JSON.parse(part) as Event;
        if(event.type==="busy")throw new Error("Stockfish is busy");
        if(event.type==="error")throw new Error(event.message??"Engine failed");
        if(event.type==="update")update({engine:event.engine??null,lines:event.lines??[]});
      }
      if(done)break;
    }
  }finally{await reader.cancel().catch(()=>{});reader.releaseLock()}
}
