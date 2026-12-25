import React from "react";

export type Continuation={san:string[];uci:string[]};
export type Annotation={ply:number;uci:string;body:string;model:string;lines:Continuation[]};

export function ContinuationLines({lines,fen,onPlay}:{lines:Continuation[];fen:string;onPlay:(line:Continuation,upto:number)=>void}){
  const black=fen.split(" ")[1]==="b";
  return <section className="card continuation-card"><h2>Engine continuations</h2>
    <p className="hint">Select a move to explore the line through that point.</p>
    {!lines.length&&<p className="empty">No continuation available.</p>}
    {lines.map((line,i)=><div className="review-line" key={i}><strong>Line {i+1}</strong>
      <div>{line.san.slice(0,8).map((san,j)=><React.Fragment key={j}>
        {j>0&&(black?j%2===1:j%2===0)&&<span className="line-divider" aria-hidden="true">|</span>}
        <button onClick={()=>onPlay({san:line.san.slice(0,8),uci:line.uci.slice(0,8)},j+1)}>{san}</button>
      </React.Fragment>)}</div></div>)}
  </section>
}
