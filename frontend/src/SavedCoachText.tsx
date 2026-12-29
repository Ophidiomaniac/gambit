import { useEffect, useState } from "react";

function seen(key: string) {
  try { return sessionStorage.getItem(key) === "1"; } catch { return false; }
}

export function SavedCoachText({id, text, className}: {id: string; text: string; className?: string}) {
  const storageKey = "gambit-coach-seen:" + id;
  const [visible, setVisible] = useState(() => seen(storageKey) ? text : "");
  useEffect(() => {
    if (!text) return;
    if (seen(storageKey) || window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
      setVisible(text);
      return;
    }
    let frame = 0;
    const start = performance.now();
    const duration = Math.min(3000, Math.max(400, text.length * 13));
    function draw(now: number) {
      const count = Math.min(text.length, Math.ceil((now - start) / duration * text.length));
      setVisible(text.slice(0, count));
      if (count < text.length) frame = requestAnimationFrame(draw);
      else { try { sessionStorage.setItem(storageKey, "1"); } catch { /* Storage may be unavailable. */ } }
    }
    frame = requestAnimationFrame(draw);
    return () => cancelAnimationFrame(frame);
  }, [storageKey, text]);
  return <p className={className} data-coach-speech>{visible}</p>;
}
