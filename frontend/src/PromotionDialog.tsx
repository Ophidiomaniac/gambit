import React, { useEffect, useRef } from "react";
import { Piece } from "./Piece";
import "./promotion.css";

const names: Record<string,string> = {q:"Queen", r:"Rook", b:"Bishop", n:"Knight"};

export function PromotionDialog({moves,fen,onChoose,onCancel}:{
  moves:string[]; fen:string; onChoose:(move:string)=>void; onCancel:()=>void;
}){
  const dialog=useRef<HTMLDialogElement>(null);
  useEffect(()=>{
    const el=dialog.current;
    if(!el)return;
    el.showModal();
    return ()=>{if(el.open)el.close()};
  },[]);
  const black=fen.split(" ")[1]==="b";
  return <dialog ref={dialog} className="promotion-dialog" aria-labelledby="promotion-title"
    onCancel={e=>{e.preventDefault();onCancel()}}
    onClick={e=>{if(e.target===e.currentTarget){
      const r=e.currentTarget.getBoundingClientRect();
      if(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom)onCancel();
    }}}>
    <div className="promotion-heading"><strong id="promotion-title">Promote pawn</strong>
      <button className="promotion-close" aria-label="Cancel promotion" onClick={onCancel}>×</button></div>
    <div className="promotion-options">
      {["q","r","b","n"].map(p=>{
        const move=moves.find(m=>m[4]?.toLowerCase()===p);
        return move?<button key={p} className="promotion-piece" aria-label={"Promote to "+names[p]}
          title={names[p]} onClick={()=>onChoose(move)}>
          <Piece piece={black?p:p.toUpperCase()}/></button>:null;
      })}
    </div>
  </dialog>;
}
