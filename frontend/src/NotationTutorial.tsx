import React, { useEffect, useState } from "react";
import { Board } from "./Board";

type Step={fen:string;text:string;focus:string|null;arrow:string|null};
type Example={title:string;steps:Step[]};
type Section={title:string;examples:Example[]};

export function NotationTutorial(){
  const [sections,setSections]=useState<Section[]>([]),[error,setError]=useState("");
  const [guides,setGuides]=useState(false);
  const [section,setSection]=useState(0),[example,setExample]=useState(0),[step,setStep]=useState(0);
  useEffect(()=>{
    const c=new AbortController();
    fetch("/api/notation/tutorial",{signal:c.signal}).then(async r=>{
      if(r.status===401)window.dispatchEvent(new Event("gambit-session-expired"));
      if(!r.ok)throw new Error("Unable to load the notation tutorial");
      return r.json();
    }).then(data=>setSections(data.sections)).catch(e=>{if(!c.signal.aborted)setError(e.message)});
    return ()=>c.abort();
  },[]);
  const group=sections[section],item=group?.examples[example],current=item?.steps[step];
  function selectSection(i:number){setSection(i);setExample(0);setStep(0)}
  function next(){
    if(!item)return;
    if(step<item.steps.length-1){setStep(step+1);return}
    if(example<group.examples.length-1){setExample(example+1);setStep(0);return}
    if(section<sections.length-1)selectSection(section+1);
  }
  function previous(){
    if(step>0){setStep(step-1);return}
    if(example>0){const e=group.examples[example-1];setExample(example-1);setStep(e.steps.length-1);return}
    if(section>0){
      const s=sections[section-1],e=s.examples[s.examples.length-1];
      setSection(section-1);setExample(s.examples.length-1);setStep(e.steps.length-1);
    }
  }
  if(error)return <p className="error" role="alert">{error}</p>;
  if(!current||!item||!group)return <p className="hint">Loading tutorial…</p>;
  const first=section===0&&example===0&&step===0;
  const last=section===sections.length-1&&example===group.examples.length-1&&step===item.steps.length-1;
  return <section className="notation-guide">
    <div className="guide-sections" aria-label="Tutorial sections">
      {sections.map((s,i)=><button key={s.title} className={i===section?"active":""}
        aria-pressed={i===section} onClick={()=>selectSection(i)}>{s.title}</button>)}
    </div>
    <div className="notation-layout">
      <div className="notation-board"><Board fen={current.fen} info={null} flipped={false} selected={null}
        last={null} onSelect={()=>{}} onMove={()=>{}} arrows={guides&&current.arrow?[current.arrow]:[]}
        focusSquare={guides?current.focus:null} free={false}/></div>
      <div className="notation-panel">
        <section className="card guide-coach"><span className="pill">Gambit Coach</span>
          <h2>{group.title}</h2>
          <label className="guide-example">Example
            <select value={example} onChange={e=>{setExample(Number(e.target.value));setStep(0)}}>
              {group.examples.map((e,i)=><option key={i} value={i}>{i+1} · {e.title}</option>)}
            </select>
          </label>
          <p className="hint">Step {step+1} / {item.steps.length}</p>
          <div className="step-progress"><div style={{width:100*(step+1)/item.steps.length+"%"}}/></div>
          <p className="guide-text" aria-live="polite">{current.text}</p>
          <div className="actions"><button disabled={first} onClick={previous}>Previous</button>
            <button className="primary" disabled={last} onClick={next}>Next</button></div>
        </section>
        <label className="switch"><input type="checkbox" checked={guides} onChange={e=>setGuides(e.target.checked)}/>Show visual guides</label>
        <p className="hint">Guides highlight squares and move direction in this tutorial. Exercises use notation without arrows.</p>
      </div>
    </div>
  </section>;
}
