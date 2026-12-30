import { CourseCompletionBadge } from "./CourseCompletionBadge";
import { CourseBackLinks } from "./LearningNav";
import { PromotionDialog } from "./PromotionDialog";
import { useTabState } from "./tabState";
import React, { useEffect, useState, useRef } from "react";
import { DifficultyBadge, type Difficulty } from "./DifficultyBadge";
import { Board, type InsightCue } from "./Board";
import { TeacherIcon } from "./TeacherIcon";
import { post, type BoardInfo } from "./api";
import { StudyChapters, type StudyPosition } from "./StudyChapters";
import { CourseStageList } from "./CourseStageList";
import { TablebasePanel } from "./TablebasePanel";

type Course={difficulty:Difficulty;colour:"white"|"black";id:string;title:string;idea:string;started:boolean;stage:number;completed:number[];stage_total?:number};
type State={study_chapters?:Record<number,number[]>;hidden_stages?:number[];stage:number;stages:string[];completed:number[];fen:string;last_uci:string|null;done:boolean;
  unit:number;unit_count:number;attempts:number;correct:number;coach:string;plan:string;hint:string|null};
const groups=[
  {title:"Mating techniques",description:"Coordinate your king and pieces to confine the defender and recognise mating patterns.",
    ids:["queen-mate","rook-mate","ladder-mate","bishop-pair-mate","bishop-knight-mate","two-knights-mate"]},
  {title:"Pawn endings",description:"Use opposition, key squares and accurate tempo counting.",ids:["opposition","pawn-race","triangulation","connected-passers"]},
  {title:"Piece endings",description:"Improve piece activity and coordinate with your king.",ids:["rook-activity","minor-ending","lucena","philidor","rook-passer","opposite-bishops","wrong-bishop","queen-pawn","rook-versus-pawn"]},
];
async function api<T>(path:string,body?:unknown):Promise<T>{
  const r=await fetch("/api/training/endgames"+path,body===undefined?undefined:{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(body)});
  if(r.status===401)window.dispatchEvent(new Event("gambit-session-expired"));
  const data=await r.json().catch(()=>({}));
  if(!r.ok)throw new Error(typeof data.detail==="string"?data.detail:"Endgame request failed");
  return data as T;
}
export function EndgamesView(){
  const [remembered,setRemembered]=useTabState<string|null>("endgame-lesson",null,true);
  const attempted=useRef<string|null>(null);
  const [courses,setCourses]=useState<Course[]>([]),[course,setCourse]=useState<Course|null>(null),[state,setState]=useState<State|null>(null);
  const [info,setInfo]=useState<BoardInfo|null>(null),[selected,setSelected]=useState<string|null>(null),[hint,setHint]=useState(false);
  const [busy,setBusy]=useState(false),[error,setError]=useState(""),[promotion,setPromotion]=useState<string[]>([]);
  const [studyCue,setStudyCue]=useState<InsightCue|null>(null);
  const [studyPosition,setStudyPosition]=useState<StudyPosition|null>(null);
  function refresh(){api<Course[]>("").then(setCourses).catch(e=>setError(e.message))}
  useEffect(()=>{refresh()},[]);
  useEffect(()=>{
    if(!remembered){attempted.current=null;if(course){setCourse(null);setState(null)}return}
    if(course?.id===remembered||busy||attempted.current===remembered)return;
    const target=courses.find(c=>c.id===remembered);
    if(target){attempted.current=remembered;void action(target,"open")}
  },[remembered,courses,course,busy]);
  useEffect(()=>{
    setInfo(null);setSelected(null);
    if(!state?.fen)return;
    const c=new AbortController();post<BoardInfo>("position",{fen:state.fen},c.signal).then(setInfo).catch(e=>{if(e.name!=="AbortError")setError(e.message)});
    return ()=>c.abort();
  },[state?.fen]);
  async function action(c:Course,act:string,stage?:number,move?:string){
    if(busy)return;
    attempted.current=c.id;setBusy(true);setError("");setHint(false);setSelected(null);setPromotion([]);
    try{setState(await api<State>("/"+c.id,{action:act,stage,move}));setCourse(c);setRemembered(c.id)}
    catch(e){setError((e as Error).message)}finally{setBusy(false)}
  }
  function move(from:string,to:string){
    if(!course||!state||state.stage<5||state.done||busy)return;
    const options=info?.legal.filter(m=>m.uci.slice(0,2)===from&&m.uci.slice(2,4)===to)??[];
    if(options.length>1)setPromotion(options.map(m=>m.uci));
    else if(options[0])void action(course,"move",state.stage,options[0].uci);
  }
  function select(sq:string){
    if(!state||state.stage<5||state.done||busy)return;
    if(selected&&info?.legal.some(m=>m.uci.slice(0,2)===selected&&m.uci.slice(2,4)===sq)){move(selected,sq);return}
    setSelected(info?.legal.some(m=>m.uci.slice(0,2)===sq)&&selected!==sq?sq:null);
  }
  return <div><div className="heading"><div><div className="eyebrow">TRAINING / ENDGAMES</div><h1>Endgame courses</h1>
    <p>Study key endgame ideas with guided moves, practice and mastery positions.</p></div></div>
    {error&&<p className="error" role="alert">{error}</p>}
    {!course||!state?<section className="card concept-catalog"><h2>Endgame catalogue</h2>
      <p className="hint">Study positions with kings, pawns and pieces, then practise the technique.</p>
      {[...groups, {title:"Other endings",description:"Additional endgame techniques.",
        ids:courses.filter(c=>!groups.some(g=>g.ids.includes(c.id))).map(c=>c.id)}]
        .filter(g=>g.ids.length>0).map(g=><section className="catalog-group" key={g.title}>
          <h3>{g.title}</h3><p className="hint">{g.description}</p>
          <div className="opening-grid">{courses.filter(c=>g.ids.includes(c.id)).map(c=><article className={"lesson-item"+(c.completed.length===(c.stage_total??9)?" course-finished":"")} key={c.id}>
            <CourseCompletionBadge complete={c.completed.length===(c.stage_total??9)}/><h4>{c.title}</h4><p className="hint">{c.idea}</p><DifficultyBadge difficulty={c.difficulty}/>
            <div className="course-card-bottom"><span>{c.completed.length}/{c.stage_total??9} stages</span>
              <button className="primary" disabled={busy} onClick={()=>void action(c,"open",c.completed.length===(c.stage_total??9)?0:undefined)}>{c.completed.length===(c.stage_total??9)?"Revisit":c.started?"Resume":"Start"}</button></div>
          </article>)}</div>
        </section>)}
    </section>:<>
      <div className="course-title"><h2>{course.title}</h2><CourseBackLinks label="All endgames" onClose={()=>{setRemembered(null);setCourse(null);setState(null);refresh()}}/></div>
      <div className="course-layout"><section className="course-board">
        <div className="course-board-title"><strong>{state.stages[state.stage]}</strong>{state.unit_count>0&&<span>Position {state.unit+1} / {state.unit_count}</span>}</div>
        <Board fen={state.stage<5?studyPosition?.fen??state.fen:state.fen} info={state.stage<5?null:info} flipped={state.stage<5?course.colour==="black":state.fen.split(" ")[1]==="b"} selected={selected} last={state.stage<5?studyPosition?.uci??null:state.last_uci} onSelect={select} onMove={move} arrows={[]} insightCue={studyCue} free={false}/>
        {!!promotion.length&&<PromotionDialog moves={promotion} fen={state.fen} onChoose={m=>void action(course,"move",state.stage,m)} onCancel={()=>setPromotion([])}/>}
        <div className="actions course-controls"><button disabled={busy} onClick={()=>void action(course,"reset",state.stage)}>Restart stage</button>
          {[5,6].includes(state.stage)&&!state.done&&state.hint&&<button onClick={()=>setHint(!hint)}>{hint?"Hide hint":"Show hint"}</button>}
          {hint&&<span className="hint">Consider {state.hint}</span>}</div>
      </section><aside className="course-side">
        <TablebasePanel fen={state.stage<5?studyPosition?.fen??state.fen:state.fen}/>
        <CourseStageList kind="endgame" stages={state.stages} current={state.stage} completed={state.completed} hidden={state.hidden_stages}
          busy={busy} onOpen={i=>void action(course,"open",i)}/>
        <section className="card course-coach"><div className="course-coach-head"><TeacherIcon/><h3>Coach</h3></div>
          {state.stage<5?<StudyChapters key={state.stage} kind="endgame" lessonId={course.id} onPosition={setStudyPosition} onCue={setStudyCue}
            chapterIndices={state.study_chapters?.[state.stage]??[[0],[1],[2],[3,5],[4]][state.stage]} onNext={()=>void action(course,"next",state.stage)}/>:
            <p data-coach-speech className="course-feedback" role="status">{state.coach}</p>}
          {state.stage>=5&&<p className="hint">{state.stage>=7?"Challenge mode has no hints.":"Play the move on the board. The opponent replies automatically."}</p>}
          {state.attempts>0&&<p className="hint">Correct moves {state.correct} / {state.attempts}</p>}
          {state.done&&state.stage>=5&&state.stage<8&&<button className="primary" disabled={busy} onClick={()=>void action(course,"next",state.stage)}>Next stage</button>}
          {state.done&&state.stage===8&&<p className="course-complete">Mastery completed.</p>}
        </section>
      </aside></div>
    </>}
  </div>
}
