import React from "react";

export type Difficulty = { level: number; label: string; reason: string; order: number };

export function DifficultyBadge({ difficulty }: { difficulty: Difficulty }) {
  return <div className="difficulty-badge" title={difficulty.reason}>
    <span className="difficulty-meter" aria-hidden="true">
      {Array.from({ length: 5 }, (_, i) => <i key={i} className={i < difficulty.level ? "filled" : ""}/>)}
    </span>
    <span>Difficulty {difficulty.level}/5 · {difficulty.label}</span>
  </div>;
}
