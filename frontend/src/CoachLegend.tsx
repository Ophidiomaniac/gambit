import React from "react";
import { insightColors, markerPaths, type InsightMarker } from "./coachSymbols";
import { labels, quality } from "./classifications";
import { MoveSymbol } from "./Icon";
import { classDefinitions } from "./MoveLabelGuide";

const markers:Record<InsightMarker,{name:string;meaning:string}>={
  pin:{name:"Pin",meaning:"A piece is restricted because moving it would expose its king or a more valuable piece."},
  fork:{name:"Fork",meaning:"One piece attacks multiple valuable targets. The coach checks whether the exchanges are viable."},
  skewer:{name:"Skewer",meaning:"A valuable front target is attacked along a line, exposing another target behind it."},
  castle:{name:"Castling",meaning:"The king and rook castle together."},
  double_check:{name:"Double check",meaning:"Two pieces give check at the same time."},
  discovered:{name:"Discovered attack or check",meaning:"Moving one piece uncovers an attack or check by another."},
  file:{name:"Rook file",meaning:"A rook occupies an open file or a semi-open file. The text identifies which."},
  passed:{name:"Passed pawn",meaning:"No enemy pawn is ahead on the same or adjacent files to stop it."},
  break:{name:"Pawn break",meaning:"A pawn challenges the opposing pawn structure."},
  pawns:{name:"Pawn structure",meaning:"The move creates isolated or doubled pawns. Read the text for the specific change."},
  outpost:{name:"Outpost",meaning:"A pawn-supported knight or bishop occupies a square resistant to enemy pawn challenges."},
  center:{name:"Central control",meaning:"The move adds relevant influence over d4, e4, d5 or e5."},
  promotion:{name:"Promotion",meaning:"A pawn reaches the last rank and promotes. Uses a crown, like checkmate."},
  checkmate:{name:"Checkmate",meaning:"The king is checked and has no legal escape. Uses a crown, like promotion."},
  check:{name:"Check",meaning:"The move attacks the opposing king."},
  capture:{name:"Capture",meaning:"The move takes an opposing piece."},
  development:{name:"Development",meaning:"A knight or bishop develops from its starting rank."}
};
const arrows:{kind:keyof typeof insightColors;name:string;meaning:string;cross?:boolean;dashed?:boolean}[]=[
  {kind:"move",name:"Orange · move",meaning:"The move being explained or a hypothetical move."},
  {kind:"attack",name:"Red · attack",meaning:"An attack on a piece or king."},
  {kind:"threat",name:"Dashed red · threat",meaning:"A potential threat.",dashed:true},
  {kind:"defend",name:"Blue · defense",meaning:"A piece protects a target."},
  {kind:"control",name:"White · control or open line",meaning:"A square is controlled or a line opens or becomes blocked. Read the text for context."},
  {kind:"prevent",name:"Orange with cross · prevention",meaning:"A relevant opposing move is discouraged by a viable reply.",cross:true},
  {kind:"lost_control",name:"Gray with cross · lost control",meaning:"The move gives up relevant control of a square.",cross:true},
  {kind:"hanging",name:"Blue with cross · hanging",meaning:"A piece loses a defender and can be captured.",cross:true},
  {kind:"trade_even",name:"Yellow · even exchange",meaning:"A capture sequence is materially balanced."},
  {kind:"trade_gain",name:"Green · favorable exchange",meaning:"The highlighted capture contributes to a material gain."},
  {kind:"trade_reply",name:"Pink · reply in a favorable exchange",meaning:"A responding capture in a sequence favorable to the player being explained."},
  {kind:"sacrifice",name:"Turquoise · sacrifice",meaning:"A sound tactical material offer."},
  {kind:"checkmate",name:"Gold · checkmate",meaning:"A mating move or part of a displayed mating sequence."}
];
function MarkerSample({kind}:{kind:InsightMarker}){
  return <span className="legend-marker"><svg viewBox="0 0 24 24" aria-hidden="true">
    <path d={markerPaths[kind]} fill="none" stroke="#e7d6ff" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round"/>
  </svg></span>;
}
function ArrowSample({kind,cross,dashed}:{kind:keyof typeof insightColors;cross?:boolean;dashed?:boolean}){
  return <svg className="legend-arrow" viewBox="0 0 72 28" aria-hidden="true">
    {dashed?<path d="M5 14H53" stroke={insightColors[kind]} strokeWidth="5" strokeDasharray="7 4"/>:
      <path d="M5 11H51V6L67 14 51 22V17H5Z" fill={insightColors[kind]}/>}
    {dashed&&<path d="M51 6L67 14 51 22Z" fill={insightColors[kind]}/>}
    {cross&&<path d="M31 9l10 10m0-10L31 19" stroke="#ed5058" strokeWidth="3" strokeLinecap="round"/>}
  </svg>;
}
export function CoachLegend(){
  return <div className="coach-legend">
    <div className="heading"><div><div className="eyebrow">REFERENCE / COACH</div><h1>Coach legend</h1>
      <p>Decode the symbols, arrows and move badges used in board insights.</p></div></div>
    <section className="card"><h2>Board markers</h2><p className="hint">Purple circular markers identify the theme. The coach text gives the exact context.</p>
      <div className="legend-grid">{(Object.keys(markers) as InsightMarker[]).map(k=><div className="legend-item" key={k}>
        <MarkerSample kind={k}/><div><strong>{markers[k].name}</strong><p>{markers[k].meaning}</p></div>
      </div>)}</div>
    </section>
    <section className="card"><h2>Insight arrows</h2><p className="hint">Colors describe the current insight. A red cross modifies the arrow's meaning.</p>
      <div className="legend-grid">{arrows.map(a=><div className="legend-item" key={a.kind}>
        <ArrowSample {...a}/><div><strong>{a.name}</strong><p>{a.meaning}</p></div>
      </div>)}</div>
      <div className="legend-note"><b>Board annotations</b><p>Lavender square backgrounds mark the current focus. Small letters such as a and b distinguish alternative exchanges. Numbers such as 1, 2 and 3 show the order of moves in an exchange.</p></div>
    </section>
    <section className="card"><h2>Move classification badges</h2>
      <div className="legend-grid">{labels.map(label=><div className="legend-item" key={label}>
        <span className={quality(label)}><MoveSymbol label={label}/> {label}</span><p>{classDefinitions[label]}</p>
      </div>)}</div>
    </section>
    <section className="card"><h2>Engine continuation arrows</h2><p className="hint">The selected engine determines the color. Fainter arrows represent lower-ranked lines.</p>
      <div className="legend-grid">{[["Stockfish","#167a50"],["Maia 2600","#7843bc"],["Maia · My Elo","#008d92"]].map(([name,color])=>
        <div className="legend-item" key={name}><span className="legend-engine-swatch" style={{background:color}}/><strong>{name}</strong></div>)}</div>
    </section>
  </div>;
}
