import React from "react";
import type { BoardInfo } from "./api";

const glyph: Record<string,string> = {K:"♚",Q:"♛",R:"♜",B:"♝",N:"♞",P:"♟",k:"♚",q:"♛",r:"♜",b:"♝",n:"♞",p:"♟"};
const files = "abcdefgh";

export function Board({fen, info, flipped, selected, last, onSelect}: {
  fen:string; info:BoardInfo|null; flipped:boolean; selected:string|null; last:string|null;
  onSelect:(square:string)=>void;
}) {
  const pieces: Record<string,string> = {};
  fen.split(" ")[0].split("/").forEach((rank,row)=>{
    let col=0;
    for (const c of rank) {
      if (/\d/.test(c)) col+=Number(c);
      else pieces[files[col++]+(8-row)]=c;
    }
  });
  const ranks=flipped?[1,2,3,4,5,6,7,8]:[8,7,6,5,4,3,2,1];
  const columns=flipped?[...files].reverse():[...files];
  const targets=new Set(info?.legal.filter(m=>m.uci.slice(0,2)===selected).map(m=>m.uci.slice(2,4)));
  return <div className="board" aria-label="Chessboard">{ranks.flatMap((rank,row)=>columns.map((file,col)=>{
    const sq=file+rank, piece=pieces[sq], dark=(files.indexOf(file)+rank)%2===1;
    const white=piece && piece===piece.toUpperCase();
    return <button key={sq} className={["square",dark?"dark":"light",selected===sq?"selected":"",last&&(last.slice(0,2)===sq||last.slice(2,4)===sq)?"last":""].join(" ")}
      aria-label={sq+(piece?" "+(white?"white ":"black ")+piece.toUpperCase():"")} onClick={()=>onSelect(sq)}>
      {col===0&&<span className="rank-label">{rank}</span>}
      {row===7&&<span className="file-label">{file}</span>}
      {piece&&<span className={"piece "+(white?"white-piece":"black-piece")}>{glyph[piece]}</span>}
      {targets.has(sq)&&<span className={piece?"capture":"target"}/>}
    </button>;
  }))}</div>;
}
