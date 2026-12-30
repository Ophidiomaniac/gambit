import {useLayoutEffect,useRef,type RefObject} from "react";

// Follow the writing gently, then return to the top after narration ends.
export function useChalkScroll(view:RefObject<HTMLSpanElement|null>,visible:string|number,done:boolean){
  const state=useRef({frame:0,target:0,last:0,done});
  useLayoutEffect(()=>{
    const box=view.current, s=state.current;
    if(!box)return;
    const reduced=window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const stop=()=>{cancelAnimationFrame(s.frame);s.frame=0;s.last=0;};
    if(done){
      if(s.done)return;
      s.done=true;stop();
      if(reduced){box.scrollTop=0;return;}
      const from=box.scrollTop,start=performance.now();
      if(from<1)return;
      function back(now:number){
        if(!box)return;
        const t=Math.min(1,(now-start)/1200);
        const eased=t*t*(3-2*t);
        box.scrollTop=from*(1-eased);
        s.frame=t<1?requestAnimationFrame(back):0;
      }
      s.frame=requestAnimationFrame(back);
      return;
    }
    if(s.done){stop();s.done=false;box.scrollTop=0;}
    s.target=Math.max(0,box.scrollHeight-box.clientHeight);
    if(reduced){stop();box.scrollTop=s.target;return;}
    if(s.frame)return;
    function follow(now:number){
      if(!box)return;
      const dt=s.last?Math.min(50,now-s.last):16;s.last=now;
      const delta=s.target-box.scrollTop;
      if(Math.abs(delta)<1){box.scrollTop=s.target;s.frame=0;s.last=0;return;}
      box.scrollTop+=delta*(1-Math.exp(-dt/350));
      s.frame=requestAnimationFrame(follow);
    }
    s.frame=requestAnimationFrame(follow);
  },[view,visible,done]);
  useLayoutEffect(()=>()=>cancelAnimationFrame(state.current.frame),[]);
}
