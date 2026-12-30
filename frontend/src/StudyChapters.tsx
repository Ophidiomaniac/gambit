import { lessonTitle } from "./lessonText";
import React, { useEffect, useState } from "react";
import {BoardLesson, type BoardLessonData} from "./BoardLesson";
import type {InsightCue} from "./Board";

type Kind = "opening" | "endgame" | "concept";
export type StudyPosition = { fen: string; san: string | null; uci: string | null };
type Slide = { title: string; text: string; position: number; move_ply?: number };
type Chapter = { title: string; positions: StudyPosition[]; slides: Slide[] };
type Study = { chapters: Chapter[]; read: number[] };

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
  const [insight, setInsight] = useState<BoardLessonData | null>(null);
  const [insightError, setInsightError] = useState("");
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
  const movePly = slide?.move_ply;
  useEffect(() => {
    const controller = new AbortController();
    setInsight(null); setInsightError(""); onCue?.(null);
    if (movePly !== undefined) {
      fetch("/api/course-study/" + path + "/insight/" + index + "/" + movePly, {signal: controller.signal})
        .then(async r => { if (!r.ok) throw new Error("Board insight unavailable"); return r.json() as Promise<BoardLessonData>; })
        .then(setInsight)
        .catch(e => { if (e.name !== "AbortError") setInsightError(e.message); });
    }
    return () => { controller.abort(); onCue?.(null); };
  }, [path, index, movePly, onCue]);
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
  if (!study || !chapter || !slide) return <div className="study-reader"><p>{error || "Loading study slides…"}</p></div>;
  const last = slideIndex === chapter.slides.length - 1;
  return <div className="study-reader">
    <div className="study-slide-progress"><span>{lessonTitle(chapter.title)}</span>
      <small>{slideIndex + 1} / {chapter.slides.length}</small></div>
    <div className="study-slide" data-coach-speech={movePly === undefined ? "" : undefined} key={index + ":" + slideIndex}>
      {movePly !== undefined && onCue ? (insight
        ? <BoardLesson key={path + ":" + index + ":" + movePly} data={insight} embedded locked
            memoryKey={"study:" + path + ":" + index + ":" + movePly} onCue={onCue}/>
        : <p>{insightError ? slide.text : "Preparing board insight…"}</p>) : <p>{slide.text}</p>}
      {movePly !== undefined && insight && slide.text.includes(" Compare the stronger continuation,") &&
        <p data-coach-speech>Compare the stronger continuation,{slide.text.split(" Compare the stronger continuation,")[1]}</p>}
    </div>
    {error && <p className="error" role="alert">{error}</p>}
    <div className="actions study-navigation">
      <button disabled={!slideIndex || busy} onClick={() => setSlideIndex(i => i - 1)}>← Previous</button>
      <button className="primary" disabled={busy} onClick={() => last ? void finish() : setSlideIndex(i => i + 1)}>
        {last ? (onNext || chapterIndices ? "Continue" : "Mark as read") : "Next →"}</button>
    </div>
  </div>;
}
