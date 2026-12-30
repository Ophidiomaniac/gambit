import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {BoardLesson, type BoardLessonData} from "./BoardLesson";
import type {InsightCue} from "./Board";

type Kind = "opening" | "endgame" | "concept";
export type StudyPosition = { fen: string; san: string | null; uci: string | null };
type Slide = { title: string; text: string; position: number; move_ply?: number; cues?: unknown[] };
type Chapter = { title: string; positions: StudyPosition[]; slides: Slide[] };
type Study = { chapters: Chapter[]; read: number[] };
const noCue=()=>{};

async function request<T>(path: string, body?: unknown): Promise<T> {
  const r = await fetch("/api/course-study/" + path, body === undefined ? undefined :
    { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  if (r.status === 401) window.dispatchEvent(new Event("gambit-session-expired"));
  const data = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(typeof data.detail === "string" ? data.detail : "Study request failed");
  return data as T;
}

// Every slide owns both its text and its board frame. Advancing never waits
// for a model, and a new chapter starts on its own position.
export function StudyChapters({ kind, lessonId, onPosition, stageIndex, chapterIndices, onNext, onCue }: {
  kind: Kind; lessonId: string; onPosition: (position: StudyPosition | null) => void;
  stageIndex?: number; onStage?: (index: number) => void;
  chapterIndices?: number[]; onNext?: () => void; onCue?: (cue: InsightCue | null) => void;
}) {
  const [study, setStudy] = useState<Study | null>(null);
  const [chapterOffset, setChapterOffset] = useState(0);
  const [slideIndex, setSlideIndex] = useState(0);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [insightResult, setInsight] = useState<{key:string;data:BoardLessonData} | null>(null);
  const [insightError, setInsightError] = useState("");
  const [readyKey,setReadyKey]=useState("");
  const [countdown,setCountdown]=useState<number|null>(null);
  const reader=useRef<HTMLDivElement>(null);
  const visited=useRef(new Set<string>());
  const visit=useRef({key:"",first:false,cancelled:false});
  const path = kind + "/" + encodeURIComponent(lessonId);
  useEffect(() => {
    let live = true;
    setStudy(null); setChapterOffset(0); setSlideIndex(0); setError("");
    request<Study>(path).then(s => { if (live) setStudy(s); })
      .catch(e => { if (live) setError(e.message); });
    return () => { live = false; onPosition(null); };
  }, [path, onPosition]);
  const index = stageIndex ?? chapterIndices?.[chapterOffset] ?? chapterOffset;
  const chapter = study?.chapters[index];
  const slide = chapter?.slides?.[slideIndex];
  const position = chapter?.positions[slide?.position ?? 0] ?? null;
  useEffect(() => { setSlideIndex(0); }, [index, path]);
  useEffect(() => { onPosition(position); }, [position, onPosition]);
  const slideKey=path+":"+index+":"+slideIndex;
  const boardFinished=useCallback(()=>{setReadyKey(slideKey)},[slideKey]);
  const movePly = slide?.move_ply;
  const insightKey=path+":"+index+":"+movePly;
  const insight=insightResult?.key===insightKey?insightResult.data:null;
  // Theory and move explanations share the same chalkboard presentation.
  const theoryBoard=useMemo<BoardLessonData|null>(()=>slide&&position?{
    use_llm:false,steps:[{type:"move",text:slide.text,frames:[position],parts:[]}]
  }:null,[slide,position]);
  useEffect(() => {
    const controller = new AbortController();
    setInsight(null); setInsightError(""); onCue?.(null);
    if (movePly !== undefined) {
      fetch("/api/course-study/" + path + "/insight/" + index + "/" + movePly, {signal: controller.signal})
        .then(async r => { if (!r.ok) throw new Error("Board insight unavailable"); return r.json() as Promise<BoardLessonData>; })
        .then(data=>{if(!controller.signal.aborted)setInsight({key:insightKey,data})})
        .catch(e => { if (e.name !== "AbortError") setInsightError(e.message); });
    }
    return () => { controller.abort(); onCue?.(null); };
  }, [path, index, movePly, insightKey, onCue]);
  async function finish() {
    setBusy(true); setError("");
    try {
      const result = await request<{ read: number[] }>(path + "/read", { chapter: index });
      setStudy(s => s ? { ...s, read: result.read } : s);
      if (chapterIndices && chapterOffset + 1 < chapterIndices.length) {
        setChapterOffset(i => i + 1); setSlideIndex(0);
      } else if (onNext) onNext();
      else if (study && index + 1 < study.chapters.length) {
        setChapterOffset(i => i + 1); setSlideIndex(0);
      }
    } catch (e) { setError((e as Error).message); }
    finally { setBusy(false); }
  }
  // Match review navigation. Only the first visit can advance automatically.
  useEffect(()=>{
    if(!slide)return;
    if(visit.current.key===slideKey)return;
    let seen=visited.current.has(slideKey);
    try{seen=seen||sessionStorage.getItem("gambit-study-visited:"+slideKey)==="1";
      sessionStorage.setItem("gambit-study-visited:"+slideKey,"1")}catch{/* storage is optional */}
    visited.current.add(slideKey);
    visit.current={key:slideKey,first:!seen,cancelled:false};
    setCountdown(null);
  },[slideKey,slide]);
  useEffect(()=>{
    if(!slide)return;
    const root=reader.current;
    function complete(e:Event){
      const d=(e as CustomEvent<{element:Element;interrupted?:boolean}>).detail;
      if(!d||d.interrupted||!root?.contains(d.element))return;
      const passages=root.querySelectorAll("[data-coach-speech]");
      if(passages[passages.length-1]===d.element)setReadyKey(slideKey);
    }
    window.addEventListener("gambit-coach-narration-complete",complete);
    return ()=>window.removeEventListener("gambit-coach-narration-complete",complete);
  },[slideKey,slide]);
  const advance=useRef<()=>void>(()=>{});
  advance.current=()=>{if(!busy){if(slideIndex===((chapter?.slides.length??1)-1))void finish();
    else setSlideIndex(i=>i+1)}};
  useEffect(()=>{
    setCountdown(null);
    if(!slide||busy||readyKey!==slideKey||!visit.current.first||visit.current.cancelled)return;
    const board=reader.current?.querySelector(".board-lesson-chalk, .study-slide[data-coach-speech]");
    if(board?.matches(":hover")){visit.current.cancelled=true;return;}
    const deadline=Date.now()+3000;
    setCountdown(3);
    const tick=setInterval(()=>setCountdown(Math.max(1,Math.ceil((deadline-Date.now())/1000))),100);
    const timer=setTimeout(()=>{clearInterval(tick);setCountdown(null);advance.current()},3000);
    function cancel(){visit.current.cancelled=true;setCountdown(null);clearInterval(tick);clearTimeout(timer)}
    document.addEventListener("pointerdown",cancel,true);
    document.addEventListener("keydown",cancel,true);
    board?.addEventListener("pointerenter",cancel);
    return ()=>{clearInterval(tick);clearTimeout(timer);
      document.removeEventListener("pointerdown",cancel,true);document.removeEventListener("keydown",cancel,true);
      board?.removeEventListener("pointerenter",cancel)};
  },[slideKey,readyKey,slide,busy]);
  if (!study || !chapter || !slide) return <div className="study-reader"><p>{error || "Loading study slides…"}</p></div>;
  const last = slideIndex === chapter.slides.length - 1;
  return <div className="study-reader" ref={reader}>
    <div className="study-slide-progress"><span>{movePly !== undefined && onCue && !insightError ? "Board-generated insight" : "Preloaded theory"}</span>
      <small>{slideIndex + 1} / {chapter.slides.length}</small></div>
    <div className="study-slide" key={index + ":" + slideIndex}>
      {movePly !== undefined && onCue ? (insight
        ? <BoardLesson key={path + ":" + index + ":" + movePly} data={insight} embedded locked
            memoryKey={"study:" + path + ":" + index + ":" + movePly} onCue={onCue}
            onFinished={boardFinished}/>
        : insightError && theoryBoard
          ? <BoardLesson data={theoryBoard} embedded locked memoryKey={"study-narration-v2:"+slideKey+":fallback"} narrationIdentity={"study-narration-v2:"+slideKey+":fallback"}
              onCue={onCue} narrationCues={slide.cues??[]} onFinished={boardFinished}/>
          : <p className="hint">Preparing board insight…</p>)
        : theoryBoard&&<BoardLesson key={slideKey} data={theoryBoard} embedded locked
            memoryKey={"study-narration-v2:"+slideKey+":theory"} narrationIdentity={"study-narration-v2:"+slideKey+":theory"} onCue={onCue??noCue}
            narrationCues={slide.cues??[]} onFinished={boardFinished}/>}
      {movePly !== undefined && insight && slide.text.includes(" Compare the stronger continuation,") &&
        <p data-coach-speech>Compare the stronger continuation,{slide.text.split(" Compare the stronger continuation,")[1]}</p>}
    </div>
    {error && <p className="error" role="alert">{error}</p>}
    <div className="actions study-navigation">
      <button disabled={!slideIndex || busy} onClick={() => setSlideIndex(i => i - 1)}>← Previous</button>
      <button className={"primary coach-next"+(countdown!==null?" counting":"")} disabled={busy}
        onClick={() => last ? void finish() : setSlideIndex(i => i + 1)}>
        {countdown!==null&&<span className="coach-countdown-fill" aria-hidden="true"/>}
        <span className="coach-next-label">{last ? (onNext || chapterIndices ? "Continue" : "Mark as read") : "Next →"}
          {countdown!==null&&<small className="coach-countdown"> · {countdown}s</small>}</span></button>
    </div>
  </div>;
}
