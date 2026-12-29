import React from "react";
import type { Progress } from "./progressApi";
import { quality } from "./classifications";
import { MoveSymbol } from "./Icon";

const standard=["Brilliant","Great","Tricky","Best","Excellent","Good","Book","Inaccuracy","Mistake","Miss","Blunder"];
const groups=[
  {name:"Tactical strengths",kind:"strength",labels:["Fork","Pin","Skewer","Discovered attack","Discovered check","Double check","Sacrifice","Check","Capture"]},
  {name:"Useful progress",kind:"progress",labels:["Castling","Promotion","Passed pawn","Development","Central control","Pawn break","Outpost","Rook on open file","Rook on semi-open file","Defends a piece"]},
  {name:"Risks and missed chances",kind:"risk",labels:["Hanging piece","Loose piece","King exposed","Doubled pawns","Isolated pawn","Missed tactic","Material or positional error"]},
];
export function MoveStatistics({report}:{report:Progress}){
  const total=report.retained_moves;
  return <section className="move-statistics"><div><h2>Move statistics</h2>
    <p className="hint">Your move distribution across {report.analyzed_games} analyzed {report.analyzed_games===1?"game":"games"}.</p></div>
    <div className="move-stats-layout">
      <article className="card move-quality-card"><h3>Move classifications</h3>
        <p className="hint">One class per move, from standout to error.</p>
        <table className="move-stats-table quality-stats-table"><colgroup><col/><col style={{width:42}}/><col style={{width:46}}/></colgroup>
          <thead><tr><th>Class</th><th>Moves</th><th>Share</th></tr></thead><tbody>{standard.map(name=><tr key={name}>
            <th scope="row"><span className={quality(name)}><MoveSymbol label={name}/> {name}</span></th>
            <td>{report.retained_labels?.[name]??0}</td><td>{total?(100*(report.retained_labels?.[name]??0)/total).toFixed(1)+"%":"-"}</td>
          </tr>)}</tbody>
          <tfoot><tr><th>Total</th><td>{total}</td><td>{total?"100%":"-"}</td></tr></tfoot>
        </table>

      </article>
      <article className="card move-theme-card"><h3>Tactical and positional themes</h3>
        <p className="hint">Themes can overlap. {report.incomplete_theme_games>0?"Some older archived games have board-only themes.":"They are tracked independently of move class."}</p>
        <div className="theme-groups"><div className="theme-stack">{groups.filter(g=>g.kind!=="strength").map(g=><section className={"theme-group theme-"+g.kind} key={g.name}>
          <h4 className="theme-bracket">{g.name}</h4>
          <table className="theme-stats-table"><colgroup><col/><col style={{width:42}}/><col style={{width:46}}/></colgroup>
            <thead><tr><th>Theme</th><th>Moves</th><th>Share</th></tr></thead><tbody>{g.labels.map(name=>{
              const count=report.retained_traits?.[name]??0;
              return <tr key={name}><th scope="row"><span>{name}</span></th><td>{count}</td>
                <td>{total?(100*count/total).toFixed(1)+"%":"-"}</td></tr>
            })}</tbody>
          </table>
        </section>)}</div>{groups.filter(g=>g.kind==="strength").map(g=><section className={"theme-group theme-"+g.kind} key={g.name}>
          <h4 className="theme-bracket">{g.name}</h4><table className="theme-stats-table"><colgroup><col/><col style={{width:42}}/><col style={{width:46}}/></colgroup>
            <thead><tr><th>Theme</th><th>Moves</th><th>Share</th></tr></thead><tbody>{g.labels.map(name=>{const count=report.retained_traits?.[name]??0;return <tr key={name}><th scope="row"><span>{name}</span></th><td>{count}</td><td>{total?(100*count/total).toFixed(1)+"%":"-"}</td></tr>})}</tbody>
          </table></section>)}</div>
      </article>
    </div>
  </section>
}
