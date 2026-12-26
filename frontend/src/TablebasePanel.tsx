import React, { useEffect, useState } from "react";
import { post } from "./api";

type TableResult = { status: string; wdl?: number; dtz?: number; turn?: "white" | "black";
  halfmove_clock?: number; fifty_move_claim?: boolean; moves?: { uci: string; san: string; wdl: number }[] };

export function TablebasePanel({ fen, onMove }: { fen: string; onMove?: (uci: string) => void }) {
  const [result, setResult] = useState<TableResult | null>(null);
  const eligible = (fen.split(" ")[0].match(/[KQRBNPkqrbnp]/g) ?? []).length <= 5;
  useEffect(() => {
    setResult(null);
    if (!eligible) return;
    const controller = new AbortController();
    post<TableResult>("tablebase", { fen }, controller.signal).then(setResult).catch(() => {});
    return () => controller.abort();
  }, [fen, eligible]);
  if (!eligible || result?.status !== "ready") return null;
  const outcome = result.wdl === 2 ? (result.turn === "white" ? "White wins" : "Black wins") :
    result.wdl === -2 ? (result.turn === "white" ? "Black wins" : "White wins") :
    result.wdl === 0 ? "Draw" : "Draw under the 50-move rule";
  return <section className="card tablebase-panel">
    <div className="row"><h2>Endgame tablebase</h2><span className="pill">Syzygy</span></div>
    <strong>{result.fifty_move_claim ? "50-move draw can be claimed" :
      outcome + (result.halfmove_clock && result.wdl !== 0 ? " from a fresh count" : "")}</strong>
    <p className="hint">Exact lookup with the 50-move rule, assuming a fresh move count.
      {result.halfmove_clock ? " The current move count can affect the result." : ""}
      {result.dtz !== undefined && result.dtz !== 0 && Math.abs(result.dtz) <= 100 ?
        ` Distance to a pawn move or capture: about ${Math.abs(result.dtz)} plies.` : ""}</p>
    {!!result.moves?.length && <div className="tablebase-moves">{result.moves.map(m => onMove ?
      <button key={m.uci} onClick={() => onMove(m.uci)}>{m.san}</button> : <span key={m.uci}>{m.san}</span>)}</div>}
  </section>;
}
