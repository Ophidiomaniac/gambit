import React from "react";

export function Icon({name}:{name:"flip"|"sound"|"muted"}){
  return <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor"
    strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    {name==="flip"?<><path d="M4 9a8 8 0 0 1 14-4l2 2 M20 3v4h-4 M20 15a8 8 0 0 1-14 4l-2-2 M4 21v-4h4"/></>:
      <><path d="M3 9h4l5-4v14l-5-4H3z"/>
      {name==="sound"?<><path d="M15 9a4 4 0 0 1 0 6 M18 6a8 8 0 0 1 0 12"/></>:<path d="m16 9 5 6 m0-6-5 6"/>}</>}
  </svg>
}
