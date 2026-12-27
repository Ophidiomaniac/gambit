export type HumanMode = "high" | "mine";
export type HumanLine = {san:string[];uci:string[]};
export type HumanResult = {fen:string;elo:number;lines:HumanLine[];error?:string};

export async function streamHumanLines(fen:string,mode:HumanMode,signal:AbortSignal,
  update:(result:HumanResult)=>void) {
  const response=await fetch("/api/chess/board-human-lines",{
    method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({fen,mode}),signal
  });
  if(response.status===401)window.dispatchEvent(new Event("gambit-session-expired"));
  if(!response.ok||!response.body)throw new Error("Unable to start Maia");
  const reader=response.body.getReader(),decoder=new TextDecoder();
  let buffer="";
  try {
    while(true){
      const {done,value}=await reader.read();
      buffer+=decoder.decode(value,{stream:!done});
      const parts=buffer.split("\n");buffer=parts.pop()??"";
      for(const part of parts){
        if(!part.trim())continue;
        const event=JSON.parse(part);
        if(event.type==="error")throw new Error(event.message??"Maia unavailable");
        if(event.type==="update")update({fen,elo:event.elo,lines:event.lines});
      }
      if(done)break;
    }
  } finally {await reader.cancel().catch(()=>{});reader.releaseLock()}
}
