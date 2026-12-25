import React from "react";
import type { Position } from "./api";
import { moveRows } from "./study";

export function MoveTable({positions,index,go}:{positions:Position[];index:number;go:(n:number)=>void}){
  return <div className="move-table">
    <button className={"start-row "+(index===0?"active":"")} onClick={()=>go(0)}>Starting position</button>
    <div className="table-head"><span>Move</span><span>White</span><span>Black</span></div>
    {moveRows(positions).map(row=><div className="table-row" key={row.number}>
      <span className="move-number">{row.number}.</span>
      {(["white","black"] as const).map(color=>row[color]?
        <button key={color} className={index===row[color]?"active":""} onClick={()=>go(row[color]!)}>{positions[row[color]!].san}</button>:
        <span key={color} className="blank">—</span>)}
    </div>)}
  </div>;
}
