import React, { useId } from "react";

const shapes:Record<string,React.ReactNode>={
  P:<><circle cx="48" cy="23" r="11"/><path d="M36 36 Q48 31 60 36 Q63 40 57 43 L39 43 Q33 40 36 36Z"/>
    <path d="M40 43 Q40 50 34 55 Q48 61 62 55 Q56 50 56 43Z"/></>,
  R:<><path d="M29 17 Q28 12 34 12 Q39 12 39 17 V21 H43 V15 Q43 11 48 11 Q53 11 53 15 V21 H57 V17 Q57 12 63 12 Q69 12 67 19 L65 31 Q64 35 59 37 L61 51 Q64 54 64 57 H32 Q32 54 35 51 L37 37 Q31 35 30 31Z"/>
    <path d="M34 32 Q48 37 62 32 M36 39 Q48 43 60 39" fill="none"/></>,
  N:<><path d="M31 57 Q29 49 35 42 L41 36 Q33 39 27 34 Q23 31 27 26 L39 16 L41 9 Q45 8 48 15 Q60 12 67 26 Q74 40 63 57Z"/>
    <path d="M46 17 Q58 22 57 36 Q57 45 52 50 M29 29 Q34 31 38 27" fill="none"/>
    <circle cx="42" cy="23" r="2.2" fill="currentColor" stroke="none"/></>,
  B:<><path d="M35 55 Q39 46 36 40 Q28 34 35 25 Q40 19 47 13 Q53 18 60 26 Q68 35 60 41 Q57 48 62 55Z"/>
    <path d="M49 20 L41 34 M36 44 Q48 49 60 44" fill="none"/><circle cx="48" cy="12" r="4"/></>,
  Q:<><path d="M29 25 Q35 26 38 35 L41 19 Q45 21 48 34 Q51 21 55 19 L58 35 Q63 26 68 25 L62 49 Q63 53 65 57 H31 Q34 52 34 49Z"/>
    <circle cx="28" cy="23" r="4.5"/><circle cx="41" cy="16" r="4.5"/><circle cx="55" cy="16" r="4.5"/><circle cx="69" cy="23" r="4.5"/>
    <path d="M34 47 Q48 52 62 47" fill="none"/></>,
  K:<><path d="M44 8 Q48 6 52 8 V14 H59 V21 H52 V28 H44 V21 H37 V14 H44Z"/>
    <path d="M33 55 L35 44 Q26 38 30 30 Q34 22 41 26 Q45 27 48 32 Q51 27 55 26 Q63 22 67 30 Q71 38 61 44 L63 55Z"/>
    <path d="M35 44 Q48 49 61 44 M48 32 V42" fill="none"/></>,
};
export function Piece({piece}:{piece:string}){
  const id=useId().replace(/[^a-zA-Z0-9]/g,""),white=piece===piece.toUpperCase();
  return <svg className="piece-art" viewBox="0 0 96 82" aria-hidden="true" style={{color:"#343735"}}>
    <defs><linearGradient id={id} x1="0" y1="0" x2=".8" y2="1">
      <stop offset="0" stopColor={white?"#fffefa":"#797a76"}/>
      <stop offset="1" stopColor={white?"#e1e3e0":"#555652"}/>
    </linearGradient></defs>
    <g fill={`url(#${id})`} stroke={white?"#555954":"#333632"} strokeWidth="3" strokeLinejoin="round" strokeLinecap="round">
      {shapes[piece.toUpperCase()]}
      <path d="M33 55 Q48 51 63 55 Q69 60 69 65 Q68 72 48 73 Q28 72 27 65 Q27 60 33 55Z"/>
      <path d="M29 65 Q48 72 67 65" fill="none" strokeWidth="2"/>
    </g>
  </svg>
}
