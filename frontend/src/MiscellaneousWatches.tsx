import { useEffect, useState } from "react";
import { VideoPlaylist } from "./VideoPlaylist";

type Watch = { id: string; title: string; creator: string; description: string; watched: boolean };

export function MiscellaneousWatches() {
  const [videos, setVideos] = useState<Watch[]>([]);
  const [selected, setSelected] = useState<string | null>(null);
  const [filter, setFilter] = useState("");
  const [error, setError] = useState("");
  useEffect(() => {
    const controller = new AbortController();
    fetch("/api/learning/watches", { signal: controller.signal })
      .then(r => { if (!r.ok) throw new Error("Unable to load videos"); return r.json(); })
      .then(setVideos).catch(e => { if (e.name !== "AbortError") setError(e.message); });
    return () => controller.abort();
  }, []);
  function openVideo(id: string) {
    setSelected(id);
    setVideos(items => items.map(v => v.id === id ? {...v, watched: true} : v));
    void fetch("/api/learning/watches/" + id + "/watched", {method: "POST"}).then(r => {
      if (!r.ok) throw new Error("Could not save watched status");
    }).catch(e => setError(e.message));
    window.scrollTo({ top: 0, behavior: "smooth" });
  }
  async function discard(video: Watch) {
    if (!window.confirm('Permanently delete "' + video.title + '" from your watches?')) return;
    try {
      const r = await fetch("/api/learning/watches/" + video.id, {method: "DELETE"});
      if (!r.ok) throw new Error("Could not delete video");
      setVideos(items => items.filter(v => v.id !== video.id));
      if (selected === video.id) setSelected(null);
    } catch (e) { setError((e as Error).message); }
  }
  const current = videos.find(v => v.id === selected);
  const query = filter.trim().toLowerCase();
  const visible = videos.filter(v => !query || (v.title + " " + v.creator).toLowerCase().includes(query));
  return <div className="watches-view">
    <div className="heading"><div><div className="eyebrow">TRAINING / LEARNINGS</div>
      <h1>Miscellaneous watches</h1><p>Chess lessons and game breakdowns to watch here.</p></div></div>
    {error && <p role="alert" className="error">{error}</p>}
    {current && <section className="card watch-player"><h2>{current.title}</h2>
      <p className="hint">{current.description} · {current.creator}</p>
      <VideoPlaylist key={current.id} videos={[current]}/></section>}
    <section className="card">
      <label className="watch-filter">Filter <input value={filter} placeholder="Video or creator"
        onChange={e => setFilter(e.target.value)}/></label>
      <div className="watch-grid">{visible.map(v => <article className="watch-card" key={v.id}>
        <button type="button" className="watch-thumbnail" aria-label={"Watch " + v.title} onClick={() => openVideo(v.id)}>
          <img src={"https://i.ytimg.com/vi/" + v.id + "/hqdefault.jpg"} alt="" loading="lazy"
            onError={e => { e.currentTarget.style.visibility = "hidden"; }}/>
          <span aria-hidden="true">▶</span>
        </button>
        <h3>{v.title}</h3><p className="hint">{v.description}</p><small>{v.creator}</small>
        <div className="watch-card-actions">{v.watched && <span className="pill">Watched</span>}
          <button type="button" className="watch-delete" onClick={() => void discard(v)}>Delete</button></div>
      </article>)}</div>
      {!visible.length && <p className="hint">No videos to show.</p>}
    </section>
  </div>;
}
