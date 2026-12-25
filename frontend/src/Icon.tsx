import React from "react";
import { symbols } from "./classifications";

export function MoveSymbol({label}:{label:string}){
  if(label!=="Good")return <>{symbols[label]??"?"}</>;
  return <svg className="move-thumb" width="1em" height="1em" viewBox="0 0 24 24" fill="#fff" aria-hidden="true">
    <rect x="2" y="10" width="4.8" height="11" rx="1.3"/>
    <path d="M8.2 10.3c2.4-2.2 3.7-4.2 4.1-6.4.2-1.2.8-1.9 1.7-1.9 1.6 0 2.6 1.4 2.4 3.2l-.7 4.1h3.9a2.4 2.4 0 0 1 2.3 2.9l-1.4 6.7a2.6 2.6 0 0 1-2.5 2.1h-6.6c-1.2 0-2.2-.3-3.2-.9z"/>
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
