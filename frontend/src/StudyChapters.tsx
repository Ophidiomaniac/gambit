import { lessonTitle } from "./lessonText";
import React, { useEffect, useState } from "react";

type Kind = "opening" | "endgame" | "concept";
export type StudyPosition = { fen: string; san: string | null; uci: string | null };
type Chapter = { title: string; paragraphs: string[]; positions: StudyPosition[]; question: string | null; answer: string | null };
type Study = { chapters: Chapter[]; read: number[]; coach_status: "idle" | "pending" | "ready" | "unavailable"; coach_notes: (string|string[]|null)[];
  audit_status: "idle" | "pending" | "ready" | "unavailable" | "live";
  audit_warnings: {line:number;ply:number;played:string;alternative:string;loss:number}[] };

async function request<T>(path: string, body?: unknown): Promise<T> {
  const r = await fetch("/api/course-study/" + path, body === undefined ? undefined :
    { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  if (r.status === 401) window.dispatchEvent(new Event("gambit-session-expired"));
  const data = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(typeof data.detail === "string" ? data.detail : "Study request failed");
  return data as T;
}

export function StudyChapters({ kind, lessonId, onPosition, stageIndex, onStage, onNext }: {
  kind: Kind; lessonId: string; onPosition: (position: StudyPosition | null) => void;
  stageIndex?: number; onStage?: (index: number) => void; onNext?: () => void;
}) {
  const [study, setStudy] = useState<Study | null>(null), [index, setIndex] = useState(0);
  const [ply, setPly] = useState(0);
  const [line, setLine] = useState<StudyPosition[] | null>(null), [error, setError] = useState("");
  const [loadingLine, setLoadingLine] = useState(false);
  const path = kind + "/" + encodeURIComponent(lessonId);
  useEffect(() => {
    let live = true;
    setStudy(null); setIndex(0); setPly(0); setLine(null); setError("");
    const refresh = () => request<Study>(path).then(s => {
      if (live) {
        setStudy(s);
        const unread = s.chapters.findIndex((_, i) => !s.read.includes(i));
        setIndex(stageIndex ?? (unread < 0 ? 0 : unread));
      }
    })
      .catch(e => { if (live) setError(e.message); });
    void refresh();
    return () => { live = false; onPosition(null); };
  }, [path, onPosition]);
  useEffect(() => {
    if (stageIndex === undefined) return;
    setIndex(stageIndex); setPly(0); setLine(null); setError("");
  }, [stageIndex]);
  const current = study?.chapters[index];
  const positions = line ?? current?.positions ?? [];
  useEffect(() => {
    onPosition(positions[ply] ?? null);
  }, [study, index, ply, line, onPosition]);
  useEffect(() => {
    if (study?.coach_status !== "pending" && study?.audit_status !== "pending") return;
    let live = true;
    const timer = window.setInterval(() => {
      request<Study>(path).then(s => { if (live) setStudy(s); }).catch(() => {});
    }, 1500);
    return () => { live = false; window.clearInterval(timer); };
  }, [study?.coach_status, study?.audit_status, path]);
  function select(i: number) {
    if (onStage) { onStage(i); return; }
    setIndex(i); setPly(0); setLine(null); setError("");
  }
  async function next() {
    try {
      const result = await request<{ read: number[] }>(path + "/read", { chapter: index });
      setStudy(s => s ? { ...s, read: result.read } : s);
      if (onNext) { onNext(); return; }
      if (study && index + 1 < study.chapters.length) select(index + 1);
    } catch (e) { setError((e as Error).message); }
  }
  async function calculate() {
    setLoadingLine(true); setError("");
    try {
      const result = await request<{ positions: StudyPosition[] }>(path + "/replay/" + index);
      setLine(result.positions); setPly(0);
      if (result.positions.length < 2) setError("The engine could not calculate a continuation for this position.");
    } catch (e) { setError((e as Error).message); } finally { setLoadingLine(false); }
  }
  async function retryCoach() {
    try {
      setError("");
      const result=await request<{status:Study["coach_status"];notes:Study["coach_notes"]}>(path + "/coach", {});
      setStudy(s=>s?{...s,coach_status:result.status,coach_notes:result.notes}:s);
    } catch (e) { setError((e as Error).message); }
  }
  async function retryAudit() {
    try {
      setError("");
      const result=await request<{status:Study["audit_status"];warnings:Study["audit_warnings"]}>(path + "/audit", {});
      setStudy(s=>s?{...s,audit_status:result.status,audit_warnings:result.warnings}:s);
    } catch (e) { setError((e as Error).message); }
  }
  const note=study?.coach_notes[index];
  const coachParagraph=Array.isArray(note)?note.join(" "):note??"";
  if (!study || !current) return <div className="study-reader"><p>{error || "Loading study chapters…"}</p></div>;
  return <div className="study-reader">
    <div className="study-reader-head"><strong>Study chapters</strong><span>{study.read.length} / {study.chapters.length} read</span></div>
    <label className="study-chapter-select">Study chapter
      <select value={index} disabled={loadingLine} onChange={e => select(Number(e.target.value))}>
        {study.chapters.map((c, i) => <option key={c.title} value={i}>{study.read.includes(i) ? "✓ " : ""}{c.title}</option>)}
      </select>
    </label>
    <div data-coach-speech><h4>{lessonTitle(current.title)}</h4>
    {current.paragraphs.map((p, i) => <p key={i}>{p}</p>)}</div>
    {study.audit_status === "ready" && <details className="study-audit">
      <summary>Study line check</summary>
      <p>Stockfish compared the example moves with its preferred moves at depth 12. A difference of one pawn or more is flagged for review.</p>
      {study.audit_warnings.length ? <>
        <p>Some moves are shown for comparison or as traps. Stockfish found a stronger alternative in these positions.</p>
        <ul>{study.audit_warnings.map((w,i)=><li key={i}>Line {w.line}, half-move {w.ply}: {w.played} · alternative {w.alternative}</li>)}</ul>
      </> : <p>No example moves lost a full pawn or more against the engine’s preferred move.</p>}
    </details>}
    {study.audit_status === "live" && <p className="hint">Stockfish checks practice moves and calculates optional example continuations.</p>}
    {study.audit_status === "pending" && <p className="hint">Stockfish is checking the study lines…</p>}
    {study.audit_status === "unavailable" && <button onClick={() => void retryAudit()}>Retry line checks</button>}
    {coachParagraph && <div className="study-coach-note" data-coach-speech><strong>Coach insight</strong>
      <p>{coachParagraph}</p></div>}
    {study.coach_status === "pending" && <p className="hint">Coach is preparing additional insights… {study.coach_notes.filter(Boolean).length} / {study.chapters.length}</p>}
    {study.coach_status === "unavailable" && <div className="study-coach-status" role="status">
      <p className="hint">Some coach insights could not be generated. Completed insights are kept.</p>
      <button onClick={() => void retryCoach()}>Retry coach insights</button></div>}
    {positions.length > 1 ? <div className="study-replay">
      <span>{ply ? "Played " + positions[ply].san : "Example position"}</span>
      <div className="actions"><button disabled={!ply} onClick={() => setPly(p => p - 1)}>← Previous</button>
        <button disabled={ply >= positions.length - 1} onClick={() => setPly(p => p + 1)}>Next →</button></div>
    </div> : kind === "endgame" && <button disabled={loadingLine} onClick={() => void calculate()}>
      {loadingLine ? "Calculating…" : "Calculate example line"}</button>}
    {error && <p className="error" role="alert">{error}</p>}
    <div className="actions study-navigation"><button disabled={!index} onClick={() => select(index - 1)}>Previous chapter</button>
      <button className="primary" onClick={() => void next()}>{onNext && index === study.chapters.length - 1 ?
        "Continue to practice" : index === study.chapters.length - 1 ? "Mark as read" : "Next chapter"}</button></div>
  </div>;
}
