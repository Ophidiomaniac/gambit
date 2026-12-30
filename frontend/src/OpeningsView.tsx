import { CourseCompletionBadge } from "./CourseCompletionBadge";
import { CourseBackLinks } from "./LearningNav";
import { lessonTitle } from "./lessonText";
import { SavedCoachText } from "./SavedCoachText";
import { readCoachStream } from "./coachStream";
import { useTabState } from "./tabState";
import React, { useEffect, useState, useRef } from "react";
import { DifficultyBadge, type Difficulty } from "./DifficultyBadge";
import { Board, type InsightCue } from "./Board";
import { TeacherIcon } from "./TeacherIcon";
import { post, type BoardInfo, type Position } from "./api";
import { StudyChapters, type StudyPosition } from "./StudyChapters";
import { CourseStageList } from "./CourseStageList";
import { VideoPlaylist, type LessonVideo } from "./VideoPlaylist";

type Lesson={difficulty:Difficulty;parent:string|null;id:string;title:string;colour:"white"|"black";idea:string;started:boolean;stage:number;completed:number[];stage_total:number};
type CourseState={study_chapters?:Record<number,number[]>;hidden_stages?:number[];stage:number;stages:string[];completed:number[];unit:number;unit_count:number;done:boolean;attempts:number;correct:number;fen:string;history:{uci:string;san:string}[];coach:string;reading:{title:string;body:string}[];examples:{title:string;fen:string;history:{uci:string;san:string}[];positions:Position[]}[];hint:string|null;pending:boolean;live_coach?:boolean;wrong:boolean;videos:LessonVideo[]};
type HumanLines={elo:number;lines:{opening:string;fen:string;lines:{san:string[];uci:string[]}[]}[]};
const defaultStudyCases:Record<number,number[]>={0:[0],1:[3],2:[1],4:[2,5],7:[4]};
const descriptions=[
  "Understand the position and the plans behind the opening.",
  "Compare this opening with related systems and identify the differences.",
  "Follow the main line with the coach explaining each move.",
  "Play the main line from memory. Hints are available.",
  "Explore two common variations with move-by-move coaching.",
  "Practise the variations with optional hints.",
  "Respond to your opponent's deviations and tactical threats.",
  "Recognise when the opening ends and how to choose a middlegame plan.",
  "Solve unfamiliar positions without hints to test your mastery.",
  "Play the opening against a rating-matched opponent. The coach can explain mistakes and you can undo.",
  "Optional videos from your playlist and other opening guides. Watch in the course or open any video on YouTube."
];
async function request<T>(path:string,body?:unknown):Promise<T>{
  const r=await fetch("/api/openings"+path,body===undefined?undefined:{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(body)});
  if(r.status===401)window.dispatchEvent(new Event("gambit-session-expired"));
  const data=await r.json().catch(()=>({}));
  if(!r.ok)throw new Error(typeof data.detail==="string"?data.detail:"Opening request failed");
  return data as T;
}
export function OpeningsView({initialLessonId,onExit}:{initialLessonId?:string;onExit?:()=>void}={}){
  const [rememberedLesson,setRememberedLesson]=useTabState<string|null>("opening-lesson",null,true);
  const attempted=useRef<string|null>(null);
  const [catalog,setCatalog]=useState<Lesson[]>([]),[lesson,setLesson]=useState<Lesson|null>(null);
  const [state,setState]=useState<CourseState|null>(null),[info,setInfo]=useState<BoardInfo|null>(null);
  const studyCases=state?.study_chapters??defaultStudyCases;
  const [selected,setSelected]=useState<string|null>(null),[busy,setBusy]=useState(false),[error,setError]=useState(""),[hint,setHint]=useState(false);
  const [human,setHuman]=useState<HumanLines|null>(null),[humanStatus,setHumanStatus]=useState("");
  const [preview,setPreview]=useState<Position[]|null>(null),[previewIndex,setPreviewIndex]=useState(0);
  const [exampleIndex,setExampleIndex]=useState(0),[examplePly,setExamplePly]=useState<number|null>(null);
  const [studyCue,setStudyCue]=useState<InsightCue|null>(null);
  const [studyPosition,setStudyPosition]=useState<StudyPosition|null>(null);
  const example=state?.examples[exampleIndex];
  const examplePosition=example?.positions[examplePly??example.positions.length-1];
  const fen=preview?.[previewIndex]?.fen??(state&&studyCases[state.stage]?studyPosition?.fen:undefined)??examplePosition?.fen??state?.fen;
  function refresh(){request<Lesson[]>("").then(setCatalog).catch(e=>setError(e.message))}
  useEffect(()=>{refresh()},[]);
  useEffect(()=>{
    const targetId=initialLessonId??rememberedLesson;
    if(!targetId){attempted.current=null;if(lesson){setLesson(null);setState(null)}return}
    if(lesson?.id===targetId||busy||attempted.current===targetId)return;
    const target=catalog.find(l=>l.id===targetId);
    if(target){attempted.current=targetId;void action(target,"open")}
  },[initialLessonId,rememberedLesson,catalog,lesson,busy]);
  useEffect(()=>{
    setHuman(null);setHumanStatus("");
    if(!lesson)return;
    let live=true;setHumanStatus("Calculating predicted continuations…");
    request<HumanLines>("/"+lesson.id+"/maia").then(data=>{if(live){setHuman(data);setHumanStatus("")}}).catch(()=>{if(live)setHumanStatus("Predicted continuations are currently unavailable.")});
    return ()=>{live=false};
  },[lesson?.id]);
  useEffect(()=>{
    setInfo(null);setSelected(null);
    if(!fen)return;
    const c=new AbortController();
    post<BoardInfo>("position",{fen},c.signal).then(setInfo).catch(e=>{if(e.name!=="AbortError")setError(e.message)});
    return ()=>c.abort();
  },[fen]);
  const coachRequestId=useRef(0);
  async function action(l:Lesson,act:string,stage?:number,move?:string){
    if(busy)return;
    const requestId=++coachRequestId.current;
    attempted.current=l.id;setBusy(true);setError("");setHint(false);setPreview(null);setSelected(null);setExampleIndex(0);setExamplePly(null);
    try{
      const s=await request<CourseState>("/"+l.id+"/session",{action:act,stage,move});
      setLesson(l);setState(s);if(!initialLessonId)setRememberedLesson(l.id);
      if(s.live_coach){
        setState({...s,coach:""});
        void (async()=>{
          try{
            const response=await fetch("/api/openings/"+l.id+"/coach",{method:"POST"});
            if(!response.ok)throw new Error("Coach failed to generate a response.");
            const body=await readCoachStream(response,t=>{if(requestId===coachRequestId.current)setState(old=>old?{...old,coach:t}:old)});
            if(requestId===coachRequestId.current)setState(old=>old?{...old,coach:body,live_coach:false}:old);
          }catch(e){if(requestId===coachRequestId.current)setError((e as Error).message)}
        })();
      }
    }catch(e){setError((e as Error).message)}finally{setBusy(false)}
  }
  function move(from:string,to:string){
    if(!lesson||!state||preview||busy||studyCases[state.stage]||state.done||state.pending||state.reading.length)return;
    const choice=info?.legal.find(m=>m.uci.slice(0,2)===from&&m.uci.slice(2,4)===to);
    if(choice)void action(lesson,"move",state.stage,choice.uci);
  }
  function select(sq:string){
    if(preview||busy||!state||studyCases[state.stage]||state.done||state.pending||state.reading.length)return;
    if(selected&&info?.legal.some(m=>m.uci.slice(0,2)===selected&&m.uci.slice(2,4)===sq)){move(selected,sq);return}
    setSelected(info?.legal.some(m=>m.uci.slice(0,2)===sq)&&selected!==sq?sq:null);
  }
  async function showHuman(f:string,moves:string[]){
    try{const data=await post<{positions:Position[]}>("line",{fen:f,moves});setPreview(data.positions);setPreviewIndex(0)}catch(e){setError((e as Error).message)}
  }
  function close(){setRememberedLesson(null);if(onExit){onExit();return}setLesson(null);setState(null);setPreview(null);setError("");refresh()}
  return <div className="course-view">
    <div className="heading"><div><div className="eyebrow">TRAINING / OPENINGS</div><h1>Opening courses</h1>
      <p>Learn a repertoire with guided moves, practice, challenges and a final opening game.</p></div></div>
    {error&&<p className="error" role="alert">{error}</p>}
    {!lesson||!state?<div className="course-catalog">
      {(["white","black"] as const).map(colour=><section className="card" key={colour}>
        <h2>Play as {colour}</h2><p className="hint">{colour==="white"?"Openings for the first move.":"Defences for the second move."}</p>
        <div className="opening-grid">{catalog.filter(l=>l.colour===colour&&!l.parent).map(l=><article className={"lesson-item"+(l.completed.length===l.stage_total?" course-finished":"")} key={l.id}>
          <CourseCompletionBadge complete={l.completed.length===l.stage_total}/><h3>{l.title}</h3><p className="hint">{l.idea}</p><DifficultyBadge difficulty={l.difficulty}/>
          <div className="course-card-bottom"><span>{l.completed.length}/{l.stage_total} stages</span>
            <button className="primary" disabled={busy} onClick={()=>void action(l,"open",l.completed.length===l.stage_total?0:undefined)}>
              {l.completed.length===l.stage_total?"Revisit":l.started?"Resume":"Start"}</button></div>
        </article>)}</div>
      </section>)}
    </div>:<>
      <div className="course-title"><div><span className="pill">Playing as {lesson.colour}</span><h2>{lesson.title}</h2></div>
        <CourseBackLinks onClose={close} label={onExit?"All gambits":"All openings"}/></div>
      {state.stage===10?<div className="course-layout course-video-layout">
        <section className="card course-video-stage"><div className="course-board-title"><strong>Optional video playlist</strong><span>{state.videos.length} videos</span></div>
          <VideoPlaylist videos={state.videos}/></section>
        <aside className="course-side"><CourseStageList kind="opening" stages={state.stages} current={state.stage} completed={state.completed} hidden={state.hidden_stages}
            busy={busy} onOpen={i=>void action(lesson,"open",i)}/>
          <section className="card course-coach"><div className="course-coach-head"><TeacherIcon/><h3>Coach</h3></div>
            <p className="hint">{descriptions[state.stage]}</p>{state.reading.map((r,i)=><div className="course-reading" data-coach-speech key={i}><h4>{lessonTitle(r.title)}</h4><p>{r.body}</p></div>)}
            {state.reading.length>0&&!state.done&&<button className="primary" disabled={busy} onClick={()=>void action(lesson,"next",state.stage)}>Finish course</button>}
            {state.done&&<p className="course-complete">Course stages completed. You can revisit any stage.</p>}</section></aside>
      </div>:<div className="course-layout">
        <section className="course-board">
          <div className="course-board-title"><strong>{state.stages[state.stage]}</strong>
            {state.unit_count>0&&<span>Position {state.unit+1} of {state.unit_count}</span>}</div>
          <Board fen={fen!} info={info} flipped={lesson.colour==="black"} selected={selected}
            last={preview?preview[previewIndex]?.uci??null:studyCases[state.stage]?studyPosition?.uci??null:examplePosition?examplePosition.uci:state.history.at(-1)?.uci??null}
            onSelect={select} onMove={move} arrows={[]} insightCue={studyCue} free={false}/>
          {preview?<div className="actions course-controls"><button onClick={()=>setPreviewIndex(Math.max(0,previewIndex-1))}>Previous</button>
            <button onClick={()=>setPreviewIndex(Math.min(preview.length-1,previewIndex+1))}>Next</button><button onClick={()=>setPreview(null)}>Return to course</button></div>:
            <div className="actions course-controls">
              {example&&!studyCases[state.stage]&&<>
                {state.examples.length>1&&state.examples.map((e,i)=><button key={e.title} className={i===exampleIndex?"example-active":""} onClick={()=>{setExampleIndex(i);setExamplePly(null)}}>{e.title}</button>)}
                <button disabled={(examplePly??example.positions.length-1)===0} onClick={()=>setExamplePly(Math.max(0,(examplePly??example.positions.length-1)-1))}>Previous</button>
                <button disabled={(examplePly??example.positions.length-1)>=example.positions.length-1} onClick={()=>setExamplePly(Math.min(example.positions.length-1,(examplePly??example.positions.length-1)+1))}>Next</button>
              </>}
              {state.stage===9&&<button disabled={busy} onClick={()=>void action(lesson,"undo",state.stage)}>Undo</button>}
              <button disabled={busy} onClick={()=>void action(lesson,"reset",state.stage)}>Restart stage</button>
              {[2,3,4,5,6].includes(state.stage)&&!state.done&&state.hint&&<button onClick={()=>setHint(!hint)}>{hint?"Hide hint":"Show hint"}</button>}
              {hint&&<span className="hint">Consider {state.hint}.</span>}
            </div>}
        </section>
        <aside className="course-side">
          <CourseStageList kind="opening" stages={state.stages} current={state.stage} completed={state.completed} hidden={state.hidden_stages}
            busy={busy} onOpen={i=>void action(lesson,"open",i)}/>
          <section className="card course-coach"><div className="course-coach-head"><TeacherIcon/><h3>Coach</h3></div>
            <p className="hint">{descriptions[state.stage]}</p>
            {studyCases[state.stage]?<StudyChapters key={state.stage} kind="opening" lessonId={lesson.id}
              chapterIndices={studyCases[state.stage]} onPosition={setStudyPosition} onCue={setStudyCue}
              onNext={()=>void action(lesson,[2,4].includes(state.stage)?"finish_study":"next",state.stage)}/>:<>
              {state.reading.map((r,i)=><div className="course-reading" data-coach-speech key={i}><h4>{lessonTitle(r.title)}</h4><p>{r.body}</p></div>)}
              {state.coach?<SavedCoachText className={state.wrong?"course-feedback wrong":"course-feedback"} text={state.coach} complete={!state.live_coach}/>:
                state.live_coach&&<p className="hint">Coach is preparing an explanation…</p>}</>}
            {state.stage===9&&state.pending&&<button onClick={()=>void action(lesson,"undo",9)}>Undo and retry</button>}
            {state.stage>=2&&state.stage!==7&&state.attempts>0&&<p className="hint">Correct moves: {state.correct} / {state.attempts}</p>}
            {!studyCases[state.stage]&&(state.reading.length>0||state.done)&&state.stage<10&&<button className="primary" disabled={busy} onClick={()=>void action(lesson,"next",state.stage)}>Next stage</button>}
            {state.done&&state.stage===9&&<p className="course-complete">Opening game completed. Revisit any stage when you like.</p>}
          </section>
          <section className="card"><h3>Move sequence</h3><p className="opening-history">{(example?example.history.slice(0,examplePly??example.history.length):state.history).length?(example?example.history.slice(0,examplePly??example.history.length):state.history).map((m,i)=><React.Fragment key={i}>{i>0&&" · "}{m.san}</React.Fragment>):"Starting position"}</p></section>
          {[2,4,5].includes(state.stage)&&<details className="card"><summary>Predicted continuations</summary>
            <p className="hint">{human?"Predictions at "+human.elo+" ELO.":humanStatus}</p>
            {human?.lines.map((l,i)=><div key={i}><h4>Opening line {i+1}</h4><p className="opening-history">{l.opening}</p>
              {l.lines.map((v,j)=><button className="maia-line" key={j} onClick={()=>void showHuman(l.fen,v.uci)}>Line {j+1} · {v.san.join(" ")}</button>)}</div>)}
          </details>}
        </aside>
      </div>}
    </>}
  </div>
}
