import React from "react";
import type { Position } from "./api";
import { moveRows } from "./study";
import { quality } from "./classifications";
import { MoveSymbol } from "./Icon";

export function MoveTable({positions,index,go}:{positions:Position[];index:number;go:(n:number)=>void}){
  return <div className="move-table">
    <div className="table-head"><span>Move</span><span>White</span><span>Black</span></div>
    {moveRows(positions).map(row=><div className="table-row" key={row.number}>
      <span className="move-number">{row.number}.</span>
      {(["white","black"] as const).map(color=>{
        const ply=row[color],position=ply===undefined?undefined:positions[ply];
        return position?<button key={color} className={"history-move "+(index===ply?"active":"")}
          onClick={()=>go(ply!)}>
          <span>{position.san}</span>
          {position.quality&&<span className={"history-quality "+quality(position.quality)}
            title={"Live estimate · "+position.quality} aria-label={"Live estimate: "+position.quality}>
            <MoveSymbol label={position.quality}/>
          </span>}
        </button>:<span key={color} className="blank">—</span>;
      })}
    </div>)}
  </div>;
}
