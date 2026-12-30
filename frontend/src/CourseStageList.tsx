import React, { useEffect, useState } from "react";

type Kind = "opening" | "endgame" | "concept";
const groups: Record<Kind, { name: string; stages: number[] }[]> = {
  opening: [
    { name: "Learn", stages: [0, 1, 2] },
    { name: "Practise", stages: [3, 4, 5, 6] },
    { name: "Apply", stages: [7, 8, 9] },
  ],
  endgame: [
    { name: "Learn", stages: [0, 1, 2, 3, 4] },
    { name: "Practise", stages: [5, 6, 7] },
    { name: "Master", stages: [8] },
  ],
  concept: [
    { name: "Learn", stages: [0, 1, 2, 3, 4] },
    { name: "Practise", stages: [5, 6, 7] },
    { name: "Review", stages: [8] },
  ],
};

export function CourseStageList({ kind, stages, current, completed, hidden=[], busy, onOpen }: {
  kind: Kind; stages: string[]; current: number; completed: number[]; hidden?:number[]; busy: boolean; onOpen: (stage: number) => void;
}) {
  const visibleGroups=groups[kind].map(g=>({...g,stages:g.stages.filter(i=>!hidden.includes(i))})).filter(g=>g.stages.length);
  const stageNumbers=new Map(visibleGroups.flatMap(g=>g.stages).map((id,index)=>[id,index+1]));
  const activeGroup = visibleGroups.findIndex(g => g.stages.includes(current));
  const [expanded, setExpanded] = useState<number[]>(() => visibleGroups.map((_, i) => i));
  useEffect(() => {
    setExpanded(old => old.includes(activeGroup) ? old : [...old, activeGroup]);
  }, [activeGroup, kind]);
  return <section className="card course-stages">
    <h3>Course stages</h3><p className="hint">{completed.filter(i=>!hidden.includes(i)).length} of {stages.length-hidden.length} completed · Jump to any stage.</p>
    <div className="step-progress"><div style={{ width: 100 * completed.filter(i=>!hidden.includes(i)).length / (stages.length-hidden.length) + "%" }}/></div>
    <div className="course-stage-groups">{visibleGroups.map((group, gi) => {
      const done = group.stages.filter(i => completed.includes(i)).length;
      return <div className="course-stage-group" key={group.name}>
        <button className="course-group-toggle" aria-expanded={expanded.includes(gi)}
          onClick={() => setExpanded(old => old.includes(gi) ? old.filter(i => i !== gi) : [...old, gi])}>
          <span>{expanded.includes(gi) ? "▾" : "▸"} {group.name}</span><small>{done} / {group.stages.length}</small>
        </button>
        {expanded.includes(gi) && <div className="stage-list">{group.stages.map(i =>
          <button key={i} className={i === current ? "active" : ""} disabled={busy}
            aria-current={i === current ? "step" : undefined} onClick={() => onOpen(i)}>
            <span>{completed.includes(i) ? "✓" : stageNumbers.get(i)}</span>{stages[i]}
          </button>)}</div>}
      </div>;
    })}</div>
  </section>;
}
