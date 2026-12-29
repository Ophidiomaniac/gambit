import React from "react";

export type CoachMode="board"|"hybrid"|"llm";
export function readCoachMode():CoachMode{
  try{const value=localStorage.getItem("gambit-review-coach-mode");return value==="hybrid"||value==="llm"?value:"board"}
  catch{return "board"}
}
export function CoachModeSelect({value,onChange}:{value:CoachMode;onChange:(v:CoachMode)=>void}){
  return <div className="coach-mode-select"><label>Coach mode
    <select value={value} onChange={e=>{const v=e.target.value as CoachMode;
      try{localStorage.setItem("gambit-review-coach-mode",v)}catch{/* optional */}onChange(v)}}>
      <option value="board">Board · default</option>
      <option value="hybrid">Hybrid</option><option value="llm">LLM</option>
    </select></label>
    <p className="hint">{value==="board"?"Fast, repeatable insights from legal moves and engine lines. No automatic LLM calls.":
      value==="hybrid"?"Uses board insights first. Complex standout or serious errors without a clear tactical clue may use the LLM.":
      "Human-like explanations from the inference and formatter models. Slower and sometimes capable of hallucinating."} Applies to new analyses.</p>
  </div>;
}
