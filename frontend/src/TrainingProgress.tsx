import React from "react";
import type { Progress, NotationProgress } from "./progressApi";

export function TrainingProgress({progress,notation}:{progress:Progress["training_progress"];notation?:NotationProgress}){
  const lessons=[["Openings","opening_lessons"],["Midgame strategies","midgame_lessons"],
    ["Calculation","calculation_lessons"],["Defensive technique","defense_lessons"],
    ["Pawn structures","structures_lessons"],["Endgames","endgame_lessons"],
    ["Common patterns","patterns_lessons"],["Gambits","gambits_lessons"],["Traps","traps_lessons"]] as const;
  const rows=[{label:"Game practice",done:progress.game_puzzles.solved,total:progress.game_puzzles.total},
    {label:"General puzzles",done:progress.general_puzzle_bank.solved,total:progress.general_puzzle_bank.total},
    {label:"Notation positions",done:notation?.solved??0,total:notation?.total??0},
    ...lessons.map(([label,key])=>({label,done:progress.lesson_stages[key]?.done??0,total:progress.lesson_stages[key]?.total??0}))];
  return <section className="card training-progress"><h2>Training progress</h2>
    <p className="hint">Solved puzzles and completed lesson stages.</p>
    <div className="training-bars">{rows.map(({label,done,total})=><div className="training-bar-row" key={label}>
      <span>{label}</span><div className="report-track" role="progressbar" aria-label={label}
        aria-valuemin={0} aria-valuemax={total||1} aria-valuenow={Math.min(done,total)}>
        <i style={{width:(total?Math.min(100,100*done/total):0)+"%"}}/></div>
      <small>{done} / {total}</small>
    </div>)}</div>
    {notation&&<p className="hint">Notation · {notation.seen} seen · {notation.mastered} mastered (8 solves) · {notation.available} available.</p>}
  </section>
}
