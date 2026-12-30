import { CourseCompletionBadge } from "./CourseCompletionBadge";
import { CourseBackLinks } from "./LearningNav";
import { lessonTitle } from "./lessonText";
import { PromotionDialog } from "./PromotionDialog";
import { ExchangeWorkshop } from "./ExchangeWorkshop";
import { useTabState } from "./tabState";
import React, { useEffect, useState, useRef } from "react";
import { DifficultyBadge, type Difficulty } from "./DifficultyBadge";
import { Board, type InsightCue } from "./Board";
import { TeacherIcon } from "./TeacherIcon";
import { post, type BoardInfo } from "./api";
import { StudyChapters, type StudyPosition } from "./StudyChapters";
import { CourseStageList } from "./CourseStageList";

export type ConceptCategory = "gambits" | "traps" | "midgame" | "calculation" | "defense" | "structures";
export const conceptPaths = {
  gambits: { title: "Gambits", description: "Study each gambit from both perspectives: how to play it and how to meet it." },
  traps: { title: "Traps", description: "Spot tactical patterns, calculate the follow-up and learn how to avoid them." },
  midgame: { title: "Midgame strategies", description: "Build plans around pawn breaks, piece activity, exchanges and king safety." },
  calculation: { title: "Calculation and visualization", description: "Calculate forcing lines, track exchanges and visualize the resulting position." },
  defense: { title: "Defensive technique", description: "Recognise threats, trade attackers and keep your king safe." },
  structures: { title: "Pawn structures", description: "Understand pawn chains, isolated and hanging pawns, and passed-pawn plans." },
};
type Lesson = { stage_total?: number; track?: "play" | "counter"; difficulty: Difficulty; id: string; title: string; idea: string; started: boolean; stage: number; completed: number[] };
type CourseState = { study_chapters?:Record<number,number[]>; hidden_stages?:number[]; stage: number; stages: string[]; completed: number[]; fen: string; last_uci: string | null;
  colour: "white" | "black"; done: boolean; cursor: number; line_length: number; attempts: number; correct: number;
  coach: string; reading: { title: string; body: string }[]; hint: string | null; wrong: boolean; unit: number; unit_count: number };
type Action = "open" | "reset" | "next" | "move" | "forward" | "back" | "finish_study";
const masterclasses = new Set(["exchange-workshop", "strong-moves-masterclass", "self-analysis-masterclass"]);

async function request<T>(path: string, body?: unknown): Promise<T> {
  const r = await fetch("/api/learning" + path, body === undefined ? undefined :
    { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  if (r.status === 401) window.dispatchEvent(new Event("gambit-session-expired"));
  const data = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(typeof data.detail === "string" ? data.detail : "Learning request failed");
  return data as T;
}

export function ConceptCoursesView({ category, openingGambits = [], onOpenGambit }: {
  category: ConceptCategory; openingGambits?: (Lesson & {parent:string})[]; onOpenGambit?: (id:string) => void
}) {
  const [remembered,setRemembered]=useTabState<string|null>("concept-lesson:"+category,null,true);
  const attempted=useRef<string|null>(null);
  const [catalog, setCatalog] = useState<Lesson[]>([]), [lesson, setLesson] = useState<Lesson | null>(null);
  const [state, setState] = useState<CourseState | null>(null), [info, setInfo] = useState<BoardInfo | null>(null);
  const [selected, setSelected] = useState<string | null>(null), [promotion, setPromotion] = useState<string[]>([]);
  const [gambitTrack, setGambitTrack] = useState<"play" | "counter">("play");
  const [busy, setBusy] = useState(false), [error, setError] = useState(""), [hint, setHint] = useState(false);
  const [studyCue,setStudyCue]=useState<InsightCue|null>(null);
  const [studyPosition, setStudyPosition] = useState<StudyPosition | null>(null);
  const path = conceptPaths[category];
  function refresh() { request<Lesson[]>("?category=" + category).then(setCatalog).catch(e => setError(e.message)); }
  useEffect(() => { refresh(); }, [category]);
  useEffect(()=>{
    if(!remembered){attempted.current=null;if(lesson){setLesson(null);setState(null)}return}
    if(lesson?.id===remembered||busy||attempted.current===remembered)return;
    const target=catalog.find(l=>l.id===remembered);
    if(target){attempted.current=remembered;void action(target,"open")}
  },[remembered,catalog,lesson,busy]);
  useEffect(() => {
    setInfo(null); setSelected(null);
    if (!state?.fen) return;
    const c = new AbortController();
    post<BoardInfo>("position", { fen: state.fen }, c.signal).then(setInfo)
      .catch(e => { if (e.name !== "AbortError") setError(e.message); });
    return () => c.abort();
  }, [state?.fen]);
  async function action(l: Lesson, act: Action, stage?: number, move?: string) {
    if (busy) return;
    if(masterclasses.has(l.id)){attempted.current=l.id;setLesson(l);setRemembered(l.id);setState(null);return}
    attempted.current=l.id;setBusy(true); setError(""); setHint(false); setSelected(null); setPromotion([]);
    try { setState(await request<CourseState>("/" + l.id + "/session", { action: act, stage, move })); setLesson(l);setRemembered(l.id); }
    catch (e) { setError((e as Error).message); } finally { setBusy(false); }
  }
  const playable = !!state && (state.stage === 6 || state.stage === 7) && !state.done && !busy;
  function move(from: string, to: string) {
    if (!lesson || !state || !playable) return;
    const options = info?.legal.filter(m => m.uci.slice(0, 2) === from && m.uci.slice(2, 4) === to) ?? [];
    if (options.length > 1) setPromotion(options.map(m => m.uci));
    else if (options[0]) void action(lesson, "move", state.stage, options[0].uci);
  }
  function select(sq: string) {
    if (!playable) return;
    if (selected && info?.legal.some(m => m.uci.slice(0, 2) === selected && m.uci.slice(2, 4) === sq)) { move(selected, sq); return; }
    setSelected(info?.legal.some(m => m.uci.slice(0, 2) === sq) && selected !== sq ? sq : null);
  }
  function close() { setRemembered(null);setLesson(null); setState(null); setError(""); refresh(); }
  if(lesson?.id==="exchange-workshop") return <ExchangeWorkshop onClose={close}/>;
  if(lesson?.id==="self-analysis-masterclass") return <ExchangeWorkshop onClose={close}
    lessonId={lesson.id} title={lesson.title} eyebrow="CALCULATION AND VISUALIZATION / MASTERCLASS"
    backLabel="All calculation lessons" reflectionMode/>;
  if(lesson?.id==="strong-moves-masterclass") return <ExchangeWorkshop onClose={close}
    lessonId={lesson.id} title={lesson.title} eyebrow="CALCULATION AND VISUALIZATION / MASTERCLASS"
    backLabel="All calculation lessons"/>;
  return <div className="course-view">
    <div className="heading"><div><div className="eyebrow">TRAINING / LEARNINGS</div><h1>{path.title}</h1>
      <p>{path.description}</p></div></div>
    {error && <p className="error" role="alert">{error}</p>}
    {!lesson || !state ? <section className="card concept-catalog"><h2>{path.title} catalogue</h2>
      <p className="hint">{path.description}</p>{category==="gambits"&&<div className="gambit-track-tabs" role="group" aria-label="Gambit study perspective">
        <button type="button" aria-pressed={gambitTrack==="play"} className={gambitTrack==="play"?"active":""} onClick={()=>setGambitTrack("play")}>Playing gambits</button>
        <button type="button" aria-pressed={gambitTrack==="counter"} className={gambitTrack==="counter"?"active":""} onClick={()=>setGambitTrack("counter")}>Countering gambits</button>
      </div>}<div className="opening-grid">{[
        ...catalog.filter(l=>category!=="gambits"||(l.track??"play")===gambitTrack).map(l=>({...l, opening:false, parent:""})),
        ...(category==="gambits"&&gambitTrack==="play"?openingGambits.map(l=>({...l, opening:true})):[])
      ].sort((a,b)=>Number(masterclasses.has(b.id))-Number(masterclasses.has(a.id))||a.difficulty.level-b.difficulty.level||a.difficulty.order-b.difficulty.order).map(l =>
        <article className={"lesson-item"+(masterclasses.has(l.id)?" pinned-lesson":"")+(l.completed.length===(l.opening?10:(l.stage_total??9))?" course-finished":"")} key={l.id}>
          <CourseCompletionBadge complete={l.completed.length===(l.opening?10:(l.stage_total??9))}/>
          <div className="lesson-title-row"><h3>{l.title}</h3>{masterclasses.has(l.id)&&<span className="pin-indicator" title="Pinned masterclass">
            <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M16 3l5 5-3 1-4 5v3l-2 2-3-5-5-3 2-2h3l5-4 1-2zM9 15l-5 6"/></svg>
            <span>Pinned</span></span>}</div><p className="hint">{l.idea}</p><DifficultyBadge difficulty={l.difficulty}/>
          <div className="course-card-bottom"><span>{l.completed.length} / {l.opening?10:(l.stage_total??9)} stages</span>
            <button className="primary" disabled={busy} onClick={() => l.opening?onOpenGambit?.(l.id):void action(l, "open", l.completed.length === (l.stage_total??9) ? 0 : undefined)}>
              {l.completed.length === (l.opening?10:(l.stage_total??9)) ? "Revisit" : l.started ? "Resume" : "Start"}</button></div>
        </article>)}</div></section> : <>
      <div className="course-title"><h2>{lesson.title}</h2><CourseBackLinks onClose={close} label={"All "+path.title.toLowerCase()}/></div>
      <div className="course-layout"><section className="course-board">
        <div className="course-board-title"><strong>{state.stages[state.stage]}</strong>
          <span>Playing as {state.colour}{state.stage === 5 ? ` · ${state.cursor} / ${state.line_length} plies` : ""}
            {state.unit_count > 1 ? ` · Position ${state.unit + 1} / ${state.unit_count}` : ""}</span></div>
        <Board fen={state.stage <= 5 ? studyPosition?.fen ?? state.fen : state.fen} info={playable ? info : null} flipped={state.colour === "black"}
          selected={playable ? selected : null} last={state.stage <= 5 ? studyPosition?.uci ?? null : state.last_uci} onSelect={select} onMove={move} arrows={[]} insightCue={studyCue} free={false}/>
        {!!promotion.length&&<PromotionDialog moves={promotion} fen={state.fen} onChoose={m=>void action(lesson, "move", state.stage, m)} onCancel={()=>setPromotion([])}/>}
        <div className="actions course-controls">

          {state.stage >= 5 && state.stage <= 7 &&
            <button disabled={busy} onClick={() => void action(lesson, "reset", state.stage)}>Restart stage</button>}
          {state.hint && <button disabled={busy} onClick={() => setHint(!hint)}>{hint ? "Hide hint" : "Show hint"}</button>}
          {hint && state.hint && <span className="hint">{state.hint}</span>}
        </div>
      </section><aside className="course-side">
        <CourseStageList kind="concept" stages={state.stages} current={state.stage} completed={state.completed} hidden={state.hidden_stages}
          busy={busy} onOpen={i => void action(lesson, "open", i)}/>
        <section className="card course-coach"><div className="course-coach-head"><TeacherIcon/><h3>Coach</h3></div>
          {state.stage <= 5 ? <StudyChapters kind="concept" lessonId={lesson.id} onPosition={setStudyPosition} onCue={setStudyCue}
            stageIndex={state.study_chapters?undefined:state.stage} chapterIndices={state.study_chapters?.[state.stage]} onStage={i => void action(lesson, "open", i)} onNext={() => void action(lesson, state.stage === 5 ? "finish_study" : "next", state.stage)}/> : <>
            {state.reading.map(r => <div className="course-reading" data-coach-speech key={r.title}><h4>{lessonTitle(r.title)}</h4><p>{r.body}</p></div>)}
            <p data-coach-speech role="status" className={"course-feedback" + (state.wrong ? " wrong" : "")}>{state.coach}</p></>}
          {state.stage === 7 && !state.done && <p className="hint">Challenge mode has no hints. You can retry freely.</p>}
          {state.stage > 5 && (state.stage === 8 || state.done) && <button className="primary" disabled={busy}
            onClick={() => void action(lesson, "next", state.stage)}>{state.stage === 8 ? "Finish lesson" : "Next stage"}</button>}
          {state.stage === 8 && state.completed.length === state.stages.length-(state.hidden_stages?.length??0) && <p className="course-complete">Lesson completed.</p>}
        </section>
      </aside></div>
    </>}
  </div>;
}
