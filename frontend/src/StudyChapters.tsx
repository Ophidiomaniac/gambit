import React, { useEffect, useState } from "react";

type Kind = "opening" | "endgame" | "concept";
export type StudyPosition = { fen: string; san: string | null; uci: string | null };
type Chapter = { title: string; paragraphs: string[]; positions: StudyPosition[]; question: string | null; answer: string | null };
type Study = { chapters: Chapter[]; read: number[]; coach_status: "idle" | "pending" | "ready" | "unavailable"; coach_notes: (string|string[])[];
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
  const [ply, setPly] = useState(0), [answer, setAnswer] = useState(false);
  const [line, setLine] = useState<StudyPosition[] | null>(null), [error, setError] = useState("");
  const [loadingLine, setLoadingLine] = useState(false);
  const [coachPage,setCoachPage]=useState(0);
  const path = kind + "/" + encodeURIComponent(lessonId);
  useEffect(() => {
    let live = true;
    setStudy(null); setIndex(0); setPly(0); setAnswer(false); setLine(null); setError("");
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
    setIndex(stageIndex); setPly(0); setAnswer(false); setLine(null); setError("");
  }, [stageIndex]);
  useEffect(()=>{setCoachPage(0)},[index,lessonId,kind]);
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
    }, 10000);
    return () => { live = false; window.clearInterval(timer); };
  }, [study?.coach_status, study?.audit_status, path]);
  function select(i: number) {
    if (onStage) { onStage(i); return; }
    setIndex(i); setPly(0); setAnswer(false); setLine(null); setError("");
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
      await request(path + "/coach", {});
      setStudy(s => s ? { ...s, coach_status: "pending", audit_status: s.audit_status === "unavailable" ? "pending" : s.audit_status } : s);
    } catch (e) { setError((e as Error).message); }
  }
  const note=study?.coach_notes[index];
  const coachLines=(Array.isArray(note)?note:(note??"").split(/(?<=[.!?])\s+/)).filter(Boolean).slice(0,12);
  if (!study || !current) return <div className="study-reader"><p>{error || "Loading study chapters…"}</p></div>;
  return <div className="study-reader">
    <div className="study-reader-head"><strong>Study chapters</strong><span>{study.read.length} / {study.chapters.length} read</span></div>
    <label className="study-chapter-select">Study chapter
      <select value={index} disabled={loadingLine} onChange={e => select(Number(e.target.value))}>
        {study.chapters.map((c, i) => <option key={c.title} value={i}>{study.read.includes(i) ? "✓ " : ""}{c.title}</option>)}
      </select>
    </label>
    <h4>{current.title}</h4>
    {current.paragraphs.map((p, i) => <p key={i}>{p}</p>)}
    {study.audit_status === "ready" && <details className="study-audit">
      <summary>Stockfish checked the study lines · depth 12</summary>
      {study.audit_warnings.length ? <>
        <p>Some moves are shown for comparison or as traps. Stockfish found a stronger alternative in these positions.</p>
        <ul>{study.audit_warnings.map((w,i)=><li key={i}>Line {w.line}, half-move {w.ply}: {w.played} · alternative {w.alternative}</li>)}</ul>
      </> : <p>No moves crossed the audit’s evaluation-loss threshold.</p>}
    </details>}
    {study.audit_status === "live" && <p className="hint">Stockfish checks practice moves and calculates optional example continuations.</p>}
    {study.audit_status === "pending" && <p className="hint">Stockfish is checking the study lines…</p>}
    {study.audit_status === "unavailable" && <button onClick={() => void retryCoach()}>Retry line checks</button>}
    {coachLines.length>0 && <div className="study-coach-note"><strong>Coach insight</strong>
      {coachLines.slice(coachPage*4,coachPage*4+4).map((line,i)=><p key={i}>{line}</p>)}
      {coachLines.length>4&&<div className="actions coach-note-nav">
        <button disabled={coachPage===0} onClick={()=>setCoachPage(p=>p-1)}>Previous</button>
        <span>{coachPage+1} / {Math.ceil(coachLines.length/4)}</span>
        <button disabled={(coachPage+1)*4>=coachLines.length} onClick={()=>setCoachPage(p=>p+1)}>Next</button>
      </div>}</div>}
    {study.coach_status === "pending" && <p className="hint">Coach is preparing additional insights…</p>}
    {study.coach_status === "unavailable" && <button onClick={() => void retryCoach()}>Retry coach insights</button>}
    {positions.length > 1 ? <div className="study-replay">
      <span>{ply ? "Played " + positions[ply].san : "Example position"}</span>
      <div className="actions"><button disabled={!ply} onClick={() => setPly(p => p - 1)}>← Previous</button>
        <button disabled={ply >= positions.length - 1} onClick={() => setPly(p => p + 1)}>Next →</button></div>
    </div> : kind === "endgame" && <button disabled={loadingLine} onClick={() => void calculate()}>
      {loadingLine ? "Calculating…" : "Calculate example line"}</button>}
    {current.question && <div className="study-question"><strong>Think it through</strong><p>{current.question}</p>
      <button onClick={() => setAnswer(!answer)}>{answer ? "Hide answer" : "Reveal answer"}</button>
      {answer && <p>{current.answer}</p>}</div>}
    {error && <p className="error" role="alert">{error}</p>}
    <div className="actions study-navigation"><button disabled={!index} onClick={() => select(index - 1)}>Previous chapter</button>
      <button className="primary" onClick={() => void next()}>{onNext && index === study.chapters.length - 1 ?
        "Continue to practice" : index === study.chapters.length - 1 ? "Mark as read" : "Next chapter"}</button></div>
  </div>;
}
