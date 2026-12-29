import React, { useRef } from "react";

export const classDefinitions:Record<string,string>={
  Brilliant:"A sound, non-forced tactical offer or sacrifice detected in the engine's first choice. Pawn sacrifices qualify only in a verified decisive king-and-pawn ending.",
  Great:"A leading move that is clearly stronger than the second engine choice.",
  Tricky:"A move with a distinctive fork or mate threat that the first engine choice does not create.",
  Best:"The engine's first choice, or the only legal move.",
  Excellent:"A move with a very small estimated loss in winning chances.",
  Good:"A reasonable move with a small estimated loss in winning chances.",
  Book:"A move in Gambit's curated opening lines.",
  Inaccuracy:"A move with a noticeable estimated loss in winning chances.",
  Mistake:"A move with a substantial estimated loss in winning chances.",
  Miss:"A missed mate in one or a major missed winning opportunity.",
  Blunder:"A move with a severe estimated loss in winning chances."
};

export const themeDefinitions:Record<string,string>={
  Fork:"One piece attacks two or more opposing major or minor pieces or the king at once.",
  Pin:"A newly pinned opposing piece is restricted because moving it would expose its king.",
  Skewer:"A sliding piece attacks a more valuable target with another enemy piece behind it on the same line.",
  "Discovered attack":"Moving a piece opens an attack by another friendly bishop, rook or queen.",
  "Discovered check":"Moving one piece uncovers a check from another piece.",
  "Double check":"Two pieces give check at the same time.",
  Sacrifice:"The played piece can be taken and the engine continuation shows a material concession.",
  Check:"The move attacks the opposing king.",
  Capture:"The move takes an opposing piece.",
  "Pawn break":"A pawn advance attacks an opposing pawn and can challenge the structure.",
  Outpost:"A supported knight or bishop reaches the opposing half without an adjacent enemy pawn able to challenge it.",
  "Rook on open file":"A rook moves onto a file with no pawns of either colour.",
  "Rook on semi-open file":"A rook moves onto a file with no friendly pawn and at least one enemy pawn.",
  Castling:"The king and rook move together according to the castling rules.",
  Promotion:"A pawn reaches the last rank and becomes another piece.",
  "Passed pawn":"A pawn advances with no enemy pawn ahead on its own or adjacent files.",
  Development:"A knight or bishop moves off its original back rank.",
  "Central control":"The move adds an attack on a central square, d4, e4, d5 or e5.",
  "Defends a piece":"The moved piece newly guards a friendly non-pawn piece under attack.",
  "Hanging piece":"The stored engine continuation indicates a material concession involving the moved piece.",
  "Loose piece":"The continuation suggests a friendly piece is under pressure from more attackers than defenders.",
  "King exposed":"The opponent's continuation gives check after the move.",
  "Doubled pawns":"A pawn capture creates two or more friendly pawns on the same file.",
  "Isolated pawn":"The moved pawn becomes isolated, with no friendly pawn on either adjacent file.",
  "Missed tactic":"An alternative in the engine line contains a tactical motif that the played move missed.",
  "Material or positional error":"The move was classified as a mistake, miss or blunder."
};

export function MoveLabelGuide({title,groups,definitions}:{title:string;groups:{name:string;labels:string[]}[];definitions:Record<string,string>}){
  const dialog=useRef<HTMLDialogElement>(null);
  return <>
    <button type="button" className="label-help-button" aria-label={"Explain "+title}
      title={"Explain "+title} onClick={()=>dialog.current?.showModal()}>?</button>
    <dialog ref={dialog} className="label-guide" onClick={e=>{if(e.target===e.currentTarget)e.currentTarget.close()}}>
      <div className="label-guide-header"><h2>{title}</h2>
        <button type="button" onClick={()=>dialog.current?.close()} aria-label="Close definitions">Close</button></div>
      {groups.map(group=><section key={group.name}>
        {groups.length>1&&<h3>{group.name}</h3>}
        <dl>{group.labels.map(label=><div key={label}><dt>{label}</dt><dd>{definitions[label]}</dd></div>)}</dl>
      </section>)}
      <p className="hint">Gambit uses board and engine heuristics for these labels. A theme can occur alongside other themes.</p>
    </dialog>
  </>;
}
