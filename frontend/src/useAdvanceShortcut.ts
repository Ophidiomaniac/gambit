import { useEffect, useRef } from "react";

export function useAdvanceShortcut(enabled:boolean, advance:()=>void){
  const action=useRef(advance);
  action.current=advance;
  useEffect(()=>{
    if(!enabled)return;
    function keydown(event:KeyboardEvent){
      const target=event.target;
      if(event.defaultPrevented||event.repeat||event.altKey||event.ctrlKey||event.metaKey||event.shiftKey)return;
      if(target instanceof HTMLElement&&(target.isContentEditable||["INPUT","TEXTAREA","SELECT"].includes(target.tagName)))return;
      if(event.key!=="Enter"&&event.key!==" ")return;
      event.preventDefault();
      action.current();
    }
    window.addEventListener("keydown",keydown);
    return ()=>window.removeEventListener("keydown",keydown);
  },[enabled]);
}
