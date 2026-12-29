export type RatingPoint={date:string;rating:number};
export type RecentGame={game_id:number;analysis_id:number;white:string;black:string;finished_at:string;colour:"white"|"black"|null;outcome:"win"|"loss"|"draw"|null;your_rating:number;opponent_rating:number;rating_estimated:boolean};
export type OpeningResult={name:string;games:number;wins:number;draws:number;losses:number};
export type NotationProgress={total:number;seen:number;solved:number;mastered:number;available:number};
export type Progress={notation_progress:NotationProgress;analyzed_games:number;incomplete_theme_games:number;
  overall_accuracy:number;opening_report:{white:OpeningResult[];black:OpeningResult[]};game_results:{date:string;outcome:string|null;source:string;opponent_rating?:number|null}[];phases:Record<string,{moves:number;errors:number;correct:number}>;openings:Record<string,{games:number;wins:number;losses:number;draws:number}>;ratings:Record<"chesscom"|"gambit"|"coach_practice"|"general_puzzle"|"notation",RatingPoint[]>;
  move_class_history:{date:string;labels:Record<string,number>}[];
  retained_labels:Record<string,number>;retained_traits:Record<string,number>;retained_moves:number;
  owner_labels:Record<string,number>;player_labels:Record<string,Record<string,number>>;
  recent_games:RecentGame[];practice:{attempts:number;correct:number};rating_note:string;
    training_progress:{game_puzzles:{total:number;solved:number;remaining:number};general_puzzle_bank:{total:number;solved:number};
      lesson_totals:Record<string,number>;lesson_stages:Record<string,{done:number;total:number}>;general_puzzles:number;opening_lessons:number;endgame_lessons:number;
      fundamentals_lessons:number;gambits_lessons:number;traps_lessons:number;midgame_lessons:number;calculation_lessons:number;defense_lessons:number;structures_lessons:number}};
export async function progressRequest():Promise<Progress>{
  const r=await fetch("/api/coach/progress");
  if(r.status===401)window.dispatchEvent(new Event("gambit-session-expired"));
  if(!r.ok)throw new Error("Unable to load progress");
  return r.json();
}
