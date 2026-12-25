import React, { useId } from "react";

const shapes: Record<string, React.ReactNode> = {
  P: <><path d="M34 45 Q40 39 40 31 A10 10 0 1 1 56 31 Q56 39 62 45 L65 54 H31Z"/></>,
  R: <><path d="M27 17 H36 V25 H43 V17 H53 V25 H60 V17 H69 L67 35 L60 40 L63 55 H33 L36 40 L29 35Z"/><path d="M31 34 H65 M36 40 H60"/></>,
  N: <><path d="M29 54 Q31 42 40 35 L30 36 L22 31 L28 22 L39 15 L42 8 L48 14 Q67 16 69 35 Q70 46 65 54Z"/><path d="M44 17 Q53 22 53 30 M30 29 L34 28 M43 32 Q49 35 45 42"/><circle cx="40" cy="23" r="2" fill="currentColor" stroke="none"/></>,
  B: <><path d="M33 54 Q37 43 34 37 Q30 29 42 20 L48 12 Q53 20 62 27 Q68 35 60 42 L63 54Z"/><path d="M48 20 L40 33 M35 43 H61"/><circle cx="48" cy="11" r="3.5"/></>,
  Q: <><path d="M29 25 L38 35 L42 20 L48 33 L55 20 L59 35 L68 25 L63 48 L65 54 H31 L33 48Z"/><circle cx="28" cy="22" r="4"/><circle cx="42" cy="17" r="4"/><circle cx="55" cy="17" r="4"/><circle cx="69" cy="22" r="4"/><path d="M33 46 H63"/></>,
  K: <><path d="M43 10 H52 V16 H58 V23 H52 V29 H43 V23 H37 V16 H43Z"/><path d="M32 52 L34 44 Q25 33 33 28 Q39 23 48 31 Q57 23 63 28 Q71 33 62 44 L64 52Z"/><path d="M35 44 Q48 40 61 44"/></>,
};
export function Piece({piece}: {piece:string}){
  const id=useId().replace(/:/g,"");
  const white=piece===piece.toUpperCase();
  return <svg className="piece-art" viewBox="0 0 96 76" aria-hidden="true" style={{color:white?"#28362f":"#080e0c"}}>
    <defs><linearGradient id={id} x1="0" y1="0" x2=".8" y2="1">
      <stop offset="0" stopColor={white?"#fffdf0":"#65716b"}/><stop offset=".55" stopColor={white?"#f0e4c8":"#303b36"}/><stop offset="1" stopColor={white?"#c2ac88":"#141c18"}/>
    </linearGradient></defs>
    <g fill={`url(#${id})`} stroke={white?"#564b39":"#111a15"} strokeWidth="2.4" strokeLinejoin="round" strokeLinecap="round">
      {shapes[piece.toUpperCase()]}
      <path d="M32 52 Q48 48 64 52 L67 58 H29Z"/>
      <path d="M29 58 Q48 55 67 58 L71 65 Q48 70 25 65Z"/>
      <path d="M25 65 Q48 69 71 65 L72 69 Q48 74 24 69Z"/>
      <path d="M34 59 Q45 57 55 58" fill="none" stroke={white?"#fffdf3":"#77847c"} strokeWidth="1.5"/>
    </g>
  </svg>;
}
