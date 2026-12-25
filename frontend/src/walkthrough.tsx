import React, { useState } from "react";

export function Walkthrough({title,steps}:{title:string;steps:string[]}){
  const [open,setOpen]=useState(false),[step,setStep]=useState(0);
  return <span className="walkthrough">
    <button className="walkthrough-trigger" onClick={()=>{setOpen(!open);setStep(0)}} aria-expanded={open}>Walkthrough</button>
    {open&&<span className="walkthrough-pop" role="dialog" aria-label={title}>
      <strong>{title}</strong><span>{steps[step]}</span>
      <span className="actions"><button disabled={!step} onClick={()=>setStep(step-1)}>Back</button>
        <button onClick={()=>step===steps.length-1?setOpen(false):setStep(step+1)}>{step===steps.length-1?"Done":"Next"}</button>
        <small>{step+1}/{steps.length}</small></span></span>}
  </span>
}
