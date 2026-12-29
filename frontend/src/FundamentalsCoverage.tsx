import React, { useEffect, useState } from "react";

type Coverage = { topic: string; lessons: { id: string; title: string }[] };

export function FundamentalsCoverage() {
  const [items, setItems] = useState<Coverage[]>([]);
  const [error, setError] = useState(false);
  useEffect(() => {
    const controller = new AbortController();
    fetch("/api/learning/coverage", { signal: controller.signal })
      .then(r => { if (!r.ok) throw new Error("Coverage unavailable"); return r.json(); })
      .then(setItems).catch(e => { if (e.name !== "AbortError") setError(true); });
    return () => controller.abort();
  }, []);
  return <details className="coverage-checklist">
    <summary>Fundamentals coverage checklist {items.length > 0 && `· ${items.length} topics`}</summary>
    <p className="hint">Each topic is mapped to lessons or the notation tutorial. The checklist tracks coverage, not mastery.</p>
    {error && <p className="error">Coverage is unavailable.</p>}
    <div className="coverage-grid">{items.map(item => <div key={item.topic}>
      <strong>{item.topic}</strong><span>{item.lessons.map(l => l.title).join(" · ")}</span>
    </div>)}</div>
  </details>;
}
