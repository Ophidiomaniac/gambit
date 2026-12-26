import React from "react";
import type { Progress } from "./progressApi";

export function TrainingProgress({progress}:{progress:Progress["training_progress"]}){
  const game=progress.game_puzzles;
  const counts=[["General puzzles",progress.general_puzzles],["Opening lessons",progress.opening_lessons],
    ["Opening challenges",progress.opening_challenges],["Endgame lessons",progress.endgame_lessons],
    ["Endgame challenges",progress.endgame_challenges],["Gambit lessons",progress.gambits_lessons],
    ["Trap lessons",progress.traps_lessons],["Midgame lessons",progress.midgame_lessons],
    ["Calculation lessons",progress.calculation_lessons],["Defensive technique lessons",progress.defense_lessons],
    ["Pawn structure lessons",progress.structures_lessons]] as const;
  return <section className="card training-progress"><h2>Training progress</h2>
    <p className="hint">Unique game positions solved and completed training activities.</p>
    <div className="training-total"><strong>Game practice puzzles</strong><span>{game.solved} / {game.total} solved</span></div>
    <div className="report-track"><i style={{width:(game.total?100*game.solved/game.total:0)+"%"}}/></div>
    <p className="hint">{game.remaining} positions left to solve.</p>
    <div className="training-counts">{counts.map(([label,count])=><div key={label}><span>{label}</span><strong>{count} completed</strong></div>)}</div>

  </section>
}
