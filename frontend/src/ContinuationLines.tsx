import React from "react";
export type Continuation={san:string[];uci:string[]};
export type Annotation={ply:number;uci:string;body:string;model:string;lines:Continuation[];streaming?:boolean;label?:string|null};
export function ContinuationLines({lines,fen,onPlay}:{lines:Continuation[];fen?:string;onPlay:(line:Continuation,upto:number)=>void}){
  const black=fen?.split(" ")[1]==="b";
  return <section className="card continuation-card"><h2>Engine continuations</h2>
    <p className="hint">{lines.length?"Select a move to explore the line through that point.":"Engine lines will appear here when available."}</p>
    {Array.from({length:3},(_,i)=>{const line=lines[i];return <div className="review-line" key={i}><strong>Line {i+1}</strong>
      <div>{line?line.san.slice(0,8).map((san,j)=><React.Fragment key={j}>
        {j>0&&(black?j%2===1:j%2===0)&&<span className="line-divider" aria-hidden="true">|</span>}
        <button onClick={()=>onPlay({san:line.san.slice(0,8),uci:line.uci.slice(0,8)},j+1)}>{san}</button>
      </React.Fragment>):<span className="hint">-</span>}</div></div>})}
  </section>
}
