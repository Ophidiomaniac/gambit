import React, { useEffect, useState } from "react";

export function TeacherIcon(){
  const [enabled,setEnabled]=useState(()=>typeof window!=="undefined"&&"speechSynthesis" in window&&localStorage.getItem("gambit-coach-voice")!=="off");
  useEffect(()=>{
    const update=()=>setEnabled("speechSynthesis" in window&&localStorage.getItem("gambit-coach-voice")!=="off");
    window.addEventListener("gambit-voice-change",update);
    return ()=>window.removeEventListener("gambit-voice-change",update);
  },[]);
  return <><span className="teacher-icon" aria-hidden="true"/>
    <button type="button" className="coach-repeat" title="Repeat this coach explanation" aria-label="Repeat coach explanation"
      disabled={!enabled} onClick={e=>{
        e.preventDefault();e.stopPropagation();
        const scope=e.currentTarget.closest(".coach-panel,.course-coach,.coach-writing-board")??e.currentTarget.parentElement;
        if(scope)window.dispatchEvent(new CustomEvent("gambit-coach-repeat",{detail:{scope}}));
      }}><svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
        <path d="M4 11a8 8 0 0 1 14-5l2 2M20 3v5h-5M20 13a8 8 0 0 1-14 5l-2-2M4 21v-5h5"/>
      </svg></button></>;
}
