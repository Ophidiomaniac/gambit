import React from "react";

export function Piece({piece}:{piece:string}){
  const color=piece===piece.toUpperCase()?"w":"b";
  return <img className="piece-art" src={`/pieces/${color}${piece.toLowerCase()}.svg`}
    alt="" draggable={false} aria-hidden="true"/>;
}
