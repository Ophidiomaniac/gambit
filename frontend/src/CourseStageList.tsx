import React, { useEffect, useState } from "react";

type Kind = "opening" | "endgame" | "concept";
const groups: Record<Kind, { name: string; stages: number[] }[]> = {
  opening: [
    { name: "Learn", stages: [0, 1, 2] },
    { name: "Practise", stages: [3, 4, 5, 6] },
    { name: "Apply", stages: [7, 8, 9] },
  ],
  endgame: [
    { name: "Learn", stages: [0] },
    { name: "Practise", stages: [1, 2, 3] },
    { name: "Master", stages: [4] },
  ],
  concept: [
    { name: "Learn", stages: [0, 1] },
    { name: "Practise", stages: [2, 3] },
    { name: "Review", stages: [4] },
  ],
};

export function CourseStageList({ kind, stages, current, completed, busy, onOpen }: {
  kind: Kind; stages: string[]; current: number; completed: number[]; busy: boolean; onOpen: (stage: number) => void;
}) {
  const activeGroup = groups[kind].findIndex(g => g.stages.includes(current));
  const [expanded, setExpanded] = useState(activeGroup);
  useEffect(() => { setExpanded(activeGroup); }, [activeGroup, kind]);
  return <section className="card course-stages">
    <h3>Course stages</h3><p className="hint">{completed.length} of {stages.length} completed · Jump to any stage.</p>
    <div className="step-progress"><div style={{ width: 100 * completed.length / stages.length + "%" }}/></div>
    <div className="course-stage-groups">{groups[kind].map((group, gi) => {
      const done = group.stages.filter(i => completed.includes(i)).length;
      return <div className="course-stage-group" key={group.name}>
        <button className="course-group-toggle" aria-expanded={expanded === gi}
          onClick={() => setExpanded(expanded === gi ? -1 : gi)}>
          <span>{expanded === gi ? "▾" : "▸"} {group.name}</span><small>{done} / {group.stages.length}</small>
        </button>
        {expanded === gi && <div className="stage-list">{group.stages.map(i =>
          <button key={i} className={i === current ? "active" : ""} disabled={busy}
            aria-current={i === current ? "step" : undefined} onClick={() => onOpen(i)}>
            <span>{completed.includes(i) ? "✓" : i + 1}</span>{stages[i]}
          </button>)}</div>}
      </div>;
    })}</div>
  </section>;
}
