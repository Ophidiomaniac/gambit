// Cancel audio immediately before notifying the narration and writing queues.
export type CoachInterruptReason="navigation"|"position";
export function interruptCoach(reason:CoachInterruptReason){
  if("speechSynthesis" in window)window.speechSynthesis.cancel();
  const targets=reason==="navigation"?Array.from(document.querySelectorAll("[data-coach-speech]")).filter(el=>{
    const r=el.getBoundingClientRect();
    return r.width>0&&r.height>0&&r.bottom>0&&r.top<window.innerHeight&&!el.closest("[hidden]");
  }):[];
  window.dispatchEvent(new CustomEvent("gambit-coach-interrupt",{detail:{reason,targets}}));
}
export function installCoachNavigation(){
  function click(e:MouseEvent){
    const target=e.target instanceof Element?e.target:null;
    const button=target?.closest("button,a[href],[role=tab]");
    if(!button||button.hasAttribute("disabled"))return;
    const label=[button.getAttribute("aria-label"),button.getAttribute("title"),button.textContent].filter(Boolean).join(" ").trim();
    if(button.closest("nav,.study-navigation,.coach-navigation,.practice-board-controls,.nav,.learning-top-nav")||
       button.hasAttribute("data-review-shortcut")||
       /^(?:[|‹›<>←→\s]+)$/.test(label)||
       /\b(?:next|previous|back|retry|reset|restore|return to (?:game|board)|start position|first position|last position|show line on board|revisit|resume)\b/i.test(label)){
      interruptCoach("navigation");
    }
  }
  function key(e:KeyboardEvent){
    const target=e.target as HTMLElement;
    if(["INPUT","TEXTAREA","SELECT"].includes(target.tagName)||target.isContentEditable||e.ctrlKey||e.metaKey||e.altKey)return;
    const arrow=(e.key==="ArrowLeft"||e.key==="ArrowRight")&&!!document.querySelector(".board");
    const shortcut=e.key.toLowerCase()==="n"?"next":e.key.toLowerCase()==="p"?"previous":null;
    if(arrow||(shortcut&&document.querySelector(`[data-review-shortcut="${shortcut}"]:not(:disabled)`)))interruptCoach("navigation");
  }
  function pop(){interruptCoach("navigation")}
  function change(e:Event){
    const el=e.target;
    if(el instanceof HTMLSelectElement&&/step|stage|lesson|position|chapter/i.test(
      [el.name,el.id,el.getAttribute("aria-label"),el.closest("label")?.textContent].join(" ")))interruptCoach("navigation");
  }
  document.addEventListener("click",click,true);
  document.addEventListener("change",change,true);
  window.addEventListener("keydown",key,true);
  window.addEventListener("popstate",pop);
  return ()=>{
    document.removeEventListener("click",click,true);document.removeEventListener("change",change,true);
    window.removeEventListener("keydown",key,true);window.removeEventListener("popstate",pop);
  };
}
