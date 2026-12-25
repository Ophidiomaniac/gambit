import React from "react";
import type { Progress } from "./progressApi";
import { quality, symbols } from "./classifications";

const standard=["Brilliant","Great","Tricky","Best","Excellent","Good","Book","Inaccuracy","Mistake","Miss","Blunder"];
const traits=["Fork","Pin","Skewer","Discovered attack","Sacrifice","Check","Capture","Castling","Promotion","Passed pawn","Development","Central control","Quiet move"];

export function MoveStatistics({report}:{report:Progress}){
  const total=report.retained_moves;
  function table(names:string[],counts:Record<string,number>,standardTable:boolean){
    return <table className="move-stats-table"><thead><tr><th>{standardTable?"Classification":"Theme"}</th><th>Moves</th><th>Share</th></tr></thead>
      <tbody>{names.map(name=><tr key={name}><th scope="row">{standardTable?<span className={quality(name)}>{symbols[name]} {name}</span>:name}</th>
        <td>{counts[name]??0}</td><td>{total?(100*(counts[name]??0)/total).toFixed(1)+"%":"—"}</td></tr>)}</tbody>
      <tfoot><tr><th>Total moves</th><td>{total}</td><td>{total?"100%":"—"}</td></tr></tfoot></table>
  }
  return <section className="move-statistics"><div><h2>Move statistics</h2>
    <p className="hint">Your moves from currently retained game reviews. Archived games are excluded.</p></div>
    <div className="profile-grid"><article className="card"><h3>Move classifications</h3>
      <p className="hint">One classification per move, ordered from best to worst.</p>
      {table(standard,report.retained_labels??{},true)}
      <p className="hint">Tricky is a custom standout label for a practical tactical threat.</p>
    </article><article className="card"><h3>Tactical and positional themes</h3>
      <p className="hint">Themes can overlap on a move, so shares may add up to more than 100%.</p>
      {table(traits,report.retained_traits??{},false)}
    </article></div>
  </section>
}
