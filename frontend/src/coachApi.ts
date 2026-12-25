export type CoachMessage={id:number;role:"user"|"assistant";content:string;model:string|null;created_at:string};
export type Evidence={move:string;label:string;tags:string[];clues:Record<string,unknown>;
  lines:{san:string[];uci:string[]}[];reply:{san:string[];uci:string[]}|null;
  played_is_top_engine_move?:boolean;best_move_facts?:{san:string;piece:string;from:string;to:string};
  played_move_facts?:{san:string;piece:string;from:string;to:string};
};
export type CoachSession={evidence:Evidence;messages:CoachMessage[];saved:boolean};
export type Lesson={id:number;analysis_id:number;game_id:number;ply:number;tags:string[];content:string;due_at:string;repetitions:number};

export async function coachRequest<T>(path:string,body?:unknown):Promise<T>{
  const response=await fetch("/api/coach/"+path,body===undefined?undefined:{
    method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(body)
  });
  if(response.status===401)window.dispatchEvent(new Event("gambit-session-expired"));
  const data=await response.json().catch(()=>({}));
  if(!response.ok)throw new Error(typeof data.detail==="string"?data.detail:"Coach request failed");
  return data as T;
}
export async function coachStreamRequest(path:string,body:unknown,onText:(text:string)=>void):Promise<string>{
  const response=await fetch("/api/coach/"+path,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(body)});
  if(response.status===401)window.dispatchEvent(new Event("gambit-session-expired"));
  if(!response.ok)throw new Error((await response.text())||"Coach request failed");
  if(!response.body)throw new Error("This browser could not open the coach stream.");
  const reader=response.body.getReader(),decoder=new TextDecoder();let text="";
  try{for(;;){const {done,value}=await reader.read();if(done)break;text+=decoder.decode(value,{stream:true});onText(text)}}
  finally{reader.releaseLock()}
  return text;
}
export function tagName(tag:string){
  return ({move_accuracy:"Move accuracy",major_evaluation_drop:"Large evaluation drop",
    undefended_piece:"Undefended piece",missed_fork_candidate:"Possible missed fork",
    opening:"Opening",middlegame:"Middlegame",endgame:"Endgame",forced:"Forced move"} as Record<string,string>)[tag]??tag;
}
