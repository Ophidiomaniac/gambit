import React from "react";
import type { Progress } from "./progressApi";
export function ResultsTable({results,duration}:{results:Progress["game_results"];duration:string}){
  const today=Date.parse(new Date().toISOString().slice(0,10)+"T00:00:00Z");
  const selected=results.filter(r=>duration==="All"||Date.parse(r.date.slice(0,10)+"T00:00:00Z")>=today-(Number(duration)-1)*86400000);
  const wins=selected.filter(r=>r.outcome==="win").length, losses=selected.filter(r=>r.outcome==="loss").length, draws=selected.filter(r=>r.outcome==="draw").length;
  const known=wins+losses+draws;
  return <section className="card"><h2>Game results</h2><p className="hint">Results for the rating chart's selected duration. Win rate uses games with a known result.</p>
    <table className="results-table"><thead><tr><th>Games played</th><th>Wins</th><th>Draws</th><th>Losses</th><th>Win rate</th></tr></thead>
      <tbody><tr><td>{selected.length}</td><td>{wins}</td><td>{draws}</td><td>{losses}</td><td>{known?(100*wins/known).toFixed(1)+"%":"—"}</td></tr></tbody></table></section>
}
