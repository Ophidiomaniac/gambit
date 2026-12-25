import React from "react";
import { symbols } from "./classifications";

export function MoveSymbol({label}:{label:string}){
  if(label!=="Good")return <>{symbols[label]??"?"}</>;
  return <svg className="move-thumb" width="1em" height="1em" viewBox="0 0 24 24" fill="none"
    stroke="currentColor" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    <path d="M8 10v10H4V10z M8 10l5-7c2 0 2.7 1.5 2.2 3.5l-.8 3.5H19c1.4 0 2.3 1.1 2 2.5l-1.3 5.8c-.2 1-1.1 1.7-2.1 1.7H8"/>
  </svg>;
}

export function Icon({name}:{name:"flip"|"sound"|"muted"}){
  return <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor"
    strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    {name==="flip"?<><path d="M4 9a8 8 0 0 1 14-4l2 2 M20 3v4h-4 M20 15a8 8 0 0 1-14 4l-2-2 M4 21v-4h4"/></>:
      <><path d="M3 9h4l5-4v14l-5-4H3z"/>
      {name==="sound"?<><path d="M15 9a4 4 0 0 1 0 6 M18 6a8 8 0 0 1 0 12"/></>:<path d="m16 9 5 6 m0-6-5 6"/>}</>}
  </svg>
}
