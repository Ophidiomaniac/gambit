import { CourseBackLinks } from "./LearningNav";
import { lessonTitle } from "./lessonText";
import { PromotionDialog } from "./PromotionDialog";
import React, { useEffect, useState } from "react";
import { Board, type InsightCue } from "./Board";
import {MasterclassMoveInsight} from "./MasterclassMoveInsight";
import { TeacherIcon } from "./TeacherIcon";
import { post, type BoardInfo } from "./api";
import { useTabState } from "./tabState";

type Position = {fen:string; san:string|null; uci:string|null};
type StudyStep = {title:string;body:string;line:Position[]};
type Reflection = {assessment:string;candidate:string;reasoning:string};
type State = {stage:number;stages:string[];completed:number[];mode:"theory"|"worked"|"challenge";
  group:string;title:string;question:string;fen:string;colour:"white"|"black";steps:StudyStep[];
  feedback:string;done:boolean;answered:boolean;wrong:boolean;attempts:number;
  reflection?:Reflection|null;reference_label?:string|null};

export function ExchangeWorkshop({onClose,backLabel="All midgame lessons",reflectionMode=false,
  lessonId="exchange-workshop",title="Exchange decisions masterclass",eyebrow="MIDGAME STRATEGIES / MASTERCLASS"}:
  {onClose:()=>void;backLabel?:string;lessonId?:string;title?:string;eyebrow?:string;reflectionMode?:boolean}) {
  const [state,setState]=useState<State|null>(null),[info,setInfo]=useState<BoardInfo|null>(null);
  const [busy,setBusy]=useState(false),[error,setError]=useState(""),[selected,setSelected]=useState<string|null>(null);
  const [cursor,setCursor]=useTabState(lessonId+"-study-cursor",{stage:-1,step:0}),[ply,setPly]=useState(0);
  const [studyCue,setStudyCue]=useState<InsightCue|null>(null);
  const [promotion,setPromotion]=useState<string[]>([]);
  const [reflection,setReflection]=useState<Reflection>({assessment:"",candidate:"",reasoning:""});
  async function act(action:"open"|"next"|"reset"|"move"|"reflect",stage?:number,move?:string,notes?:Reflection) {
    setBusy(true);setError("");setSelected(null);setPromotion([]);
    try {
      const r=await fetch("/api/learning/"+lessonId+"/session",{method:"POST",headers:{"Content-Type":"application/json"},
        body:JSON.stringify({action,stage,move,reflection:notes})});
      if(r.status===401)window.dispatchEvent(new Event("gambit-session-expired"));
      const data=await r.json().catch(()=>({}));
      if(!r.ok)throw new Error(typeof data.detail==="string"?data.detail:"Workshop request failed");
      setState(data);
      setReflection(data.reflection??{assessment:"",candidate:"",reasoning:""});
      if(cursor.stage!==data.stage)setCursor({stage:data.stage,step:0});
      setPly(0);
    } catch(e) {setError((e as Error).message)} finally {setBusy(false)}
  }
  useEffect(()=>{void act("open")},[]);
  const playable=!!state && state.mode==="challenge" && !state.answered && !reflectionMode;
  const index=Math.max(0,Math.min(cursor.stage===state?.stage?cursor.step:0,(state?.steps.length??1)-1));
  const study=state?.steps[index];
  const line=study?.line??[];
  const position=line[Math.min(ply,Math.max(0,line.length-1))];
  const fen=position?.fen ?? state?.fen;
  useEffect(()=>{setStudyCue(null)},[fen, index, state?.stage]);
  useEffect(()=>{
    setInfo(null);
    if(!fen||!playable)return;
    const c=new AbortController();
    post<BoardInfo>("position",{fen},c.signal).then(setInfo).catch(e=>{if(e.name!=="AbortError")setError(e.message)});
    return ()=>c.abort();
  },[fen,playable]);
  function move(from:string,to:string) {
    if(!state||!playable||busy)return;
    const choices=info?.legal.filter(m=>m.uci.slice(0,2)===from&&m.uci.slice(2,4)===to)??[];
    if(choices.length>1)setPromotion(choices.map(m=>m.uci));
    else if(choices[0])void act("move",state.stage,choices[0].uci);
  }
  function select(sq:string) {
    if(!playable||busy)return;
    if(selected&&info?.legal.some(m=>m.uci.slice(0,2)===selected&&m.uci.slice(2,4)===sq)){move(selected,sq);return}
    setSelected(info?.legal.some(m=>m.uci.slice(0,2)===sq)&&selected!==sq?sq:null);
  }
  function nextStep(){
    if(!state)return;
    if(index+1<state.steps.length){setCursor({stage:state.stage,step:index+1});setPly(0);return}
    if(state.stage===state.stages.length-1){onClose();return}
    void act("next",state.stage);
  }
  if(!state)return <section className="card"><button onClick={onClose}>Back to courses</button><p>{error||"Loading masterclass…"}</p></section>;
  const workedStart=state.stages.findIndex(s=>s.startsWith("Worked example · "));
  const challengeStart=state.stages.findIndex(s=>s.startsWith("Reflection · "));
  const groups=reflectionMode?[{name:"1 · Theory",start:0,end:workedStart},
    {name:"2 · Worked positions",start:workedStart,end:challengeStart},
    {name:"3 · Reflections",start:challengeStart,end:state.stages.length}]:
    [{name:"1 · Theory",start:0,end:6},{name:"2 · Worked positions",start:6,end:24},
    {name:"3 · Challenges",start:24,end:30}];
  return <div className="course-view">
    <div className="course-title"><div><div className="eyebrow">{eyebrow}</div>
      <h2>{title}</h2></div><CourseBackLinks onClose={onClose} label={backLabel}/></div>
    {error&&<p className="error" role="alert">{error}</p>}
    <div className="course-layout">
      <section className="course-board">
        <div className="course-board-title"><strong>{state.title}</strong><span>{state.colour} to move at start</span></div>
        {fen&&<Board fen={fen} info={playable?info:null} flipped={state.colour==="black"} selected={selected}
          last={position?.uci??null} onSelect={select} onMove={move} arrows={[]} insightCue={studyCue} free={false}/>}
        {!!promotion.length&&<PromotionDialog moves={promotion} fen={fen??""} onChoose={m=>void act("move",state.stage,m)} onCancel={()=>setPromotion([])}/>}
        {line.length>1&&<div className="actions course-controls">
          <button disabled={!ply} onClick={()=>setPly(p=>p-1)}>← Previous move</button>
          <span className="hint">{ply?position?.san:"Start"} · {ply}/{line.length-1}</span>
          <button disabled={ply>=line.length-1} onClick={()=>setPly(p=>p+1)}>Next move →</button></div>}
        {playable&&<p className="hint">Play your decision on the board. You can retry freely.</p>}
      </section>
      <aside className="course-side">
        <section className="card course-stages"><h3>Masterclass outline</h3>
          <p className="hint">{state.completed.length} / {state.stages.length} stages completed</p>
          <div className="step-progress"><div style={{width:100*state.completed.length/state.stages.length+"%"}}/></div>
          {groups.map(g=><details key={g.name} open={state.stage>=g.start&&state.stage<g.end}>
            <summary>{g.name}</summary>
            <div className="stage-list">{state.stages.slice(g.start,g.end).map((s,j)=>{const i=g.start+j;
              return <button key={i} disabled={busy} className={i===state.stage?"active":""} onClick={()=>void act("open",i)}>
                <span>{state.completed.includes(i)?"✓":i+1}</span>{s.split(" · ").slice(1).join(" · ")}</button>})}</div>
          </details>)}
        </section>
        <section className="card course-coach"><div className="course-coach-head"><TeacherIcon/><h3>Coach</h3></div>
          {study?<><p className="hint">{state.mode==="theory"?"Theory":state.mode==="worked"?"Worked example":reflectionMode?"Reflection":"Challenge"} · Step {index+1} / {state.steps.length}</p>
            {reflectionMode&&state.mode==="challenge"&&<details className="course-reading"><summary>Your assessment · {state.reference_label} reference</summary>
              <p>{state.reflection?.reasoning}</p>{state.reflection?.candidate&&<p>Candidate: {state.reflection.candidate}</p>}</details>}
            <div className="course-reading" data-coach-speech><h4>{lessonTitle(study.title)}</h4><p>{study.body}</p></div>
            {ply>0&&line[ply-1]&&position?.uci&&<MasterclassMoveInsight
              key={lessonId+":"+state.stage+":"+index+":"+ply} fen={line[ply-1].fen} uci={position.uci} onCue={setStudyCue}/>}
            <div className="actions"><button disabled={!index} onClick={()=>{setCursor({stage:state.stage,step:index-1});setPly(0)}}>← Previous step</button>
              <button className="primary" disabled={busy} onClick={nextStep}>
                {index+1<state.steps.length?"Next step →":state.stage===state.stages.length-1?"Finish masterclass":"Next stage →"}</button></div>
          </>:reflectionMode?<form className="course-reading" onSubmit={e=>{e.preventDefault();void act("reflect",state.stage,undefined,reflection)}}>
            <h4>Assess it yourself</h4><p>{state.question}</p>
            <label>Position assessment<select required value={reflection.assessment}
              onChange={e=>setReflection({...reflection,assessment:e.target.value})}>
              <option value="">Choose an assessment</option><option value="white_better">White better</option>
              <option value="white_slightly">White slightly better</option><option value="equal">Roughly equal</option>
              <option value="black_slightly">Black slightly better</option><option value="black_better">Black better</option>
            </select></label>
            <label>Candidate move or plan (optional)<input maxLength={80} value={reflection.candidate}
              onChange={e=>setReflection({...reflection,candidate:e.target.value})}/></label>
            <label>Your reasoning<textarea required maxLength={600} value={reflection.reasoning}
              onChange={e=>setReflection({...reflection,reasoning:e.target.value})}/></label>
            <button className="primary" disabled={busy||!reflection.assessment||!reflection.reasoning.trim()}>Save and compare</button>
          </form>:<><div className="course-reading"><h4>Challenge</h4><p>{state.question}</p></div>
            {state.wrong&&<p data-coach-speech role="status" className="course-feedback wrong">{state.feedback}</p>}
            <p className="hint">No hints in this challenge.</p></>}
          {state.mode==="challenge"&&(!reflectionMode||state.answered)&&<button disabled={busy} onClick={()=>void act("reset",state.stage)}>{reflectionMode?"Edit reflection":"Restart challenge"}</button>}
        </section>
      </aside>
    </div>
  </div>
}
