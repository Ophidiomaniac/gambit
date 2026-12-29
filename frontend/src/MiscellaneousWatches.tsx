import React, { useEffect, useState } from "react";
import { VideoPlaylist } from "./VideoPlaylist";

type Watch = { id: string; title: string; creator: string; topic: string; description: string };

export function MiscellaneousWatches() {
  const [videos, setVideos] = useState<Watch[]>([]);
  const [selected, setSelected] = useState<string | null>(null);
  const [topic, setTopic] = useState("All");
  const [error, setError] = useState("");
  useEffect(() => {
    const controller = new AbortController();
    fetch("/api/learning/watches", { signal: controller.signal })
      .then(r => { if (!r.ok) throw new Error("Unable to load videos"); return r.json(); })
      .then(setVideos).catch(e => { if (e.name !== "AbortError") setError(e.message); });
    return () => controller.abort();
  }, []);
  const topics = ["All", ...Array.from(new Set(videos.map(v => v.topic)))];
  const current = videos.find(v => v.id === selected);
  return <div className="watches-view">
    <div className="heading"><div><div className="eyebrow">TRAINING / LEARNINGS</div>
      <h1>Miscellaneous watches</h1><p>Optional lessons on useful chess ideas and study habits.</p></div></div>
    {error && <p role="alert" className="error">{error}</p>}
    {current && <section className="card watch-player"><h2>{current.title}</h2>
      <p className="hint">{current.description} · {current.creator}</p>
      <VideoPlaylist key={current.id} videos={[current]}/></section>}
    <section className="card"><h2>Video library</h2>
      <label className="watch-filter">Topic <select value={topic} onChange={e => setTopic(e.target.value)}>
        {topics.map(t => <option key={t}>{t}</option>)}
      </select></label>
      <div className="watch-grid">{videos.filter(v => topic === "All" || v.topic === topic).map(v =>
        <article className="lesson-item" key={v.id}>
          <span className="pill">{v.topic}</span><h3>{v.title}</h3>
          <p className="hint">{v.description}</p><small>{v.creator}</small>
          <button className="primary" aria-pressed={selected === v.id}
            onClick={() => { setSelected(v.id); window.scrollTo({ top: 0, behavior: "smooth" }); }}>
            {selected === v.id ? "Selected" : "Watch video"}</button>
        </article>)}</div>
    </section>
  </div>;
}
