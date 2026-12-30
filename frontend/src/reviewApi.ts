import type { BoardLessonData } from "./BoardLesson";
import { readCoachStream } from "./coachStream";
export type ReviewScore={cp:number|null;mate:number|null;numeric:number;white_probability:number};
export type ReviewLine=ReviewScore & {san:string[];uci:string[];depth:number|null};
export type ReviewedMove={ply:number;fen_before:string;fen_after:string;san:string;uci:string;colour:"white"|"black";
  move_number:number;before_score:ReviewScore;after_score:ReviewScore;lines:ReviewLine[];after_lines?:ReviewLine[]|null;label:string;cp_loss:number;forced:boolean;traits:string[]};
export type ReviewRun={id:number;game_id:number;version:number;status:string;mode:string;engine:string|null;
  completed:number;total:number;coach_progress?:{completed:number;total:number};error:string|null;created_at:string;finished_at:string|null;settings:Record<string,unknown>};
import type { Annotation } from "./ContinuationLines";
export type StudyLine={id:number;root_ply:number;kind:string;moves:string[];title:string;annotations?:Annotation[]|null};
export type CoachStep={title:string;body:string;line_id:number|null;human_rating?:number;human_pending?:boolean;
  section?:string;page?:number;pages?:number;lines?:string[];line_ready?:boolean};
export type ReviewDetail=ReviewRun & {board_observations?:Record<string,BoardLessonData>;board_insights_outdated?:boolean;coach_pending_plies?:number[];accuracy?:{white:number|null;black:number|null};phase_accuracy?:Record<"white"|"black",Record<"opening"|"middlegame"|"endgame",number|null>>;moves:ReviewedMove[];branches:StudyLine[];coaching:Record<string,{steps:CoachStep[];model:string}>};
export async function reviewRequest<T>(path:string,body?:unknown):Promise<T>{
  const response=await fetch("/api/reviews/"+path,body===undefined?undefined:{
    method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(body)
  });
  if(response.status===401)window.dispatchEvent(new Event("gambit-session-expired"));
  const data=await response.json().catch(()=>({}));
  if(!response.ok)throw new Error(typeof data.detail==="string"?data.detail:"Review request failed");
  return data as T;
}
export async function reviewStreamRequest(path:string,body:unknown,onText:(text:string)=>void):Promise<string>{
  const response=await fetch("/api/reviews/"+path,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(body)});
  if(response.status===401)window.dispatchEvent(new Event("gambit-session-expired"));
  if(!response.ok)throw new Error((await response.text())||"Coach request failed");
  return readCoachStream(response,onText);
}
export function evaluation(cp:number|null,mate:number|null){
  return mate!==null?(mate>0?"+":"-")+"M"+Math.abs(mate):cp===null?"-":(cp>0?"+":"")+(cp/100).toFixed(2);
}
