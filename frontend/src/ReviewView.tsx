import React, { useEffect, useRef, useState } from "react";
import { post, type BoardInfo, type Game, type Position } from "./api";
import { Board } from "./Board";
import { Icon } from "./Icon";
import { libraryRequest } from "./libraryApi";
import { evaluation, reviewRequest, type ReviewDetail, type ReviewRun, type StudyLine } from "./reviewApi";
import { labels, quality, symbols } from "./classifications";
import { moveRows, moveSound, sound, unlockAudio } from "./study";
import { Walkthrough } from "./walkthrough";
import { LineChart } from "./LineChart";
import { HumanContext } from "./HumanContext";

type Metadata={white:string;black:string;source:string;played_at:string;pgn:string;colour:string|null};
type Branch={root:number;positions:Position[];index:number;id?:number;title:string};

export function ReviewView({gameId,back,target}:{gameId:number;back:()=>void;target?:{analysisId:number;ply:number}|null}){
  const [meta,setMeta]=useState<Metadata|null>(null),[positions,setPositions]=useState<Position[]>([]);
  const [runId,setRunId]=useState<number|null>(null),[run,setRun]=useState<ReviewDetail|null>(null);
  const [index,setIndex]=useState(0),[branch,setBranch]=useState<Branch|null>(null),[coachPly,setCoachPly]=useState(0);
  const [info,setInfo]=useState<BoardInfo|null>(null),[selected,setSelected]=useState<string|null>(null);
  const [error,setError]=useState(""),[mode,setMode]=useState("standard"),[refresh,setRefresh]=useState(0);
  const [flipped,setFlipped]=useState(false),[arrows,setArrows]=useState(true),[muted,setMuted]=useState(false);
  const [step,setStep]=useState(0),[busy,setBusy]=useState(false),[promote,setPromote]=useState<string[]>([]);
  const returnIndex=useRef(0),requestId=useRef(0),previous=useRef(""),muteRef=useRef(false),polls=useRef(0);
  muteRef.current=muted;
  const current=branch?branch.positions[branch.index]:positions[index],fen=current?.fen;
  const moves=run?.status==="complete"?run.moves:[];
  const selectedMove=coachPly?moves[coachPly-1]:undefined;
  const lesson=run?.coaching[String(coachPly)];
  const steps=lesson?.steps??[];
  const activeStep=steps[step];
  useEffect(()=>{
    polls.current=0;
    if(lesson?.model!=="board-rules")return;
    const timer=setInterval(()=>{
      if(++polls.current>=40){clearInterval(timer);return}
      setRefresh(v=>v+1);
    },15000);
    return ()=>clearInterval(timer);
  },[runId,coachPly,lesson?.model]);
  const currentMain=branch?undefined:index?moves[index-1]:undefined;
  const badge=currentMain&&current?.uci?{square:current.uci.slice(2,4),label:currentMain.label}:null;

  useEffect(()=>{
    let live=true;setError("");setRun(null);setIndex(0);setBranch(null);setRunId(null);setPositions([]);
    async function load(){
      const m=await libraryRequest<Metadata>("games/"+gameId);
      const g=await post<Game>("load",{pgn:m.pgn});
      const runs=await reviewRequest<ReviewRun[]>("games/"+gameId);
      if(!live)return;
      setMeta(m);setFlipped(m.colour==="black");setPositions(g.positions);
      setRunId(runs[0]?.id??null);
      const at=target?Math.min(target.ply,g.positions.length-1):0;
      setIndex(at);setCoachPly(at);returnIndex.current=at;previous.current=g.positions[at].fen;
    }
    void load().catch(e=>{if(live)setError(e.message)});
    return ()=>{live=false;requestId.current++};
  },[gameId,target]);
  useEffect(()=>{
    if(runId===null)return;
    let live=true,timer:ReturnType<typeof setTimeout>;
    async function poll(){
      try{
        const r=await reviewRequest<ReviewDetail>(String(runId));
        if(!live)return;
        setRun(r);
        if(["pending","running"].includes(r.status))timer=setTimeout(()=>void poll(),1000);
        else if(r.error)setError(r.error);
      }catch(e){if(live)setError((e as Error).message)}
    }
    void poll();return ()=>{live=false;clearTimeout(timer)};
  },[runId,refresh]);
  useEffect(()=>{
    if(!fen)return;
    const c=new AbortController();setInfo(null);setSelected(null);setPromote([]);
    post<BoardInfo>("position",{fen},c.signal).then(data=>{
      if(previous.current&&previous.current!==fen&&!muteRef.current)sound(moveSound(previous.current,fen,data.check,data.checkmate));
      previous.current=fen;setInfo(data);
    }).catch(e=>{if(e.name!=="AbortError")setError(e.message)});
    return ()=>c.abort();
  },[fen]);
  function mainGo(n:number){
    requestId.current++;setBusy(false);setBranch(null);
    const at=Math.max(0,Math.min(positions.length-1,n));setIndex(at);setCoachPly(at);setStep(0);
    returnIndex.current=at;setSelected(null);
  }
  function navigate(n:number){
    if(branch){setBranch({...branch,index:Math.max(0,Math.min(branch.positions.length-1,n))});setSelected(null)}
    else mainGo(n);
  }
  useEffect(()=>{
    const key=(e:KeyboardEvent)=>{
      if(["INPUT","SELECT","TEXTAREA"].includes((e.target as HTMLElement).tagName))return;
      if(e.key==="ArrowLeft"||e.key==="ArrowRight"){
        e.preventDefault();e.stopPropagation();navigate((branch?branch.index:index)+(e.key==="ArrowLeft"?-1:1));
      }
    };
    window.addEventListener("keydown",key,true);return ()=>window.removeEventListener("keydown",key,true);
  });
  async function explore(uci:string){
    if(!fen||busy||!runId||run?.status!=="complete")return;
    const token=++requestId.current;setBusy(true);setError("");
    try{
      const data=await post<{positions:Position[]}>("line",{fen,moves:[uci]});
      if(token!==requestId.current)return;
      const root=branch?.root??index;
      if(!branch)returnIndex.current=index;
      const prefix=branch?branch.positions.slice(0,branch.index+1):[positions[index]];
      setBranch({root,positions:[...prefix,data.positions[1]],index:prefix.length,title:branch?.title??"Exploration"});
      setSelected(null);setPromote([]);
    }catch(e){setError((e as Error).message)}finally{if(token===requestId.current)setBusy(false)}
  }
  function move(from:string,to:string){
    const options=info?.legal.filter(m=>m.uci.slice(0,2)===from&&m.uci.slice(2,4)===to)??[];
    if(options.length>1)setPromote(options.map(m=>m.uci));
    else if(options.length)void explore(options[0].uci);
  }
  function select(sq:string){
    if(selected&&info?.legal.some(m=>m.uci.slice(0,2)===selected&&m.uci.slice(2,4)===sq)){move(selected,sq);return}
    setSelected(info?.legal.some(m=>m.uci.slice(0,2)===sq)&&selected!==sq?sq:null);
  }
  async function openLine(line:StudyLine,whichStep?:number,upto=1){
    if(!positions[line.root_ply])return;
    const token=++requestId.current;setBusy(true);setError("");
    try{
      const result=await post<{positions:Position[]}>("line",{fen:positions[line.root_ply].fen,moves:line.moves});
      if(token!==requestId.current)return;
      if(!branch)returnIndex.current=index;
      setBranch({root:line.root_ply,positions:result.positions,index:Math.min(upto,result.positions.length-1),id:line.id,title:line.title});
      if(whichStep!==undefined)setStep(whichStep);
    }catch(e){setError((e as Error).message)}finally{if(token===requestId.current)setBusy(false)}
  }
  function returnGame(){mainGo(returnIndex.current)}
  async function saveLine(){
    if(!branch||!runId)return;
    setBusy(true);setError("");
    try{
      const uci=branch.positions.slice(1).map(p=>p.uci!).filter(Boolean);
      const line=await reviewRequest<StudyLine>(runId+"/branches",{root_ply:branch.root,moves:uci,title:"My exploration"});
      setRun(old=>old?{...old,branches:[...old.branches.filter(b=>b.id!==line.id),line]}:old);
      setBranch(old=>old?{...old,id:line.id,title:line.title}:old);
    }catch(e){setError((e as Error).message)}finally{setBusy(false)}
  }
  async function startReview(){
    setError("");
    try{
      const next=await reviewRequest<ReviewRun>("games/"+gameId,{mode});
      setRun(old=>old?{...old,...next}:null);setRunId(next.id);setRefresh(v=>v+1);
      setBranch(null);setCoachPly(0);setStep(0);
    }catch(e){setError((e as Error).message)}
  }
  function goStep(n:number){
    setStep(n);
    const line=run?.branches.find(b=>b.id===steps[n]?.line_id);
    if(line)void openLine(line,n);
  }
  const counts:{white:Record<string,number>;black:Record<string,number>}={white:{},black:{}};
  moves.forEach(m=>{counts[m.colour][m.label]=(counts[m.colour][m.label]??0)+1});
  const root=branch?.root??index;
  const nearby=(run?.branches??[]).filter(b=>b.root_ply===root||b.root_ply===Math.max(0,root-1));
  const score=branch?null:index?moves[index-1]?.after_score:moves[0]?.before_score;
  const working=run&&["pending","running"].includes(run.status);
  return <div className="review-view">
    <div className="heading"><div><div className="eyebrow">LIBRARY / GAME REVIEW</div>
      <h1>{meta?meta.white+" vs "+meta.black:"Game review"}</h1><p>{meta?meta.source+" · "+meta.played_at.slice(0,10):"Loading game…"}</p></div>
      <div className="actions"><Walkthrough title="Game review walkthrough" steps={["Select a move in the history to inspect the game position.","Read the coach steps and click an engine move to explore its continuation.","Save an exploration to keep it, or return to the actual game.","Use the evaluation graph and classifications to find critical moves."]}/><button onClick={back}>Back to {target?"coach":"library"}</button></div></div>
    {error&&<div className="error" role="alert">{error}<button onClick={()=>setError("")}>Dismiss</button></div>}
    <div className="workspace">
      <section className="board-area">
        <div className="row"><span className="pill">{branch?"Exploring line":"Actual game"}</span><div className="actions">
          <label className="switch"><input type="checkbox" checked={arrows} onChange={e=>setArrows(e.target.checked)}/>Show lines</label>
          <button className="icon-control" onClick={()=>setFlipped(!flipped)}><Icon name="flip"/> Flip</button>
          <button className="icon-control" aria-label={muted?"Enable sound":"Mute sound"} onClick={()=>{setMuted(!muted);unlockAudio()}}><Icon name={muted?"muted":"sound"}/></button>
        </div></div>
        {fen&&<div className="board-with-eval"><div className="eval-column"><div className="eval-score">{score?evaluation(score.cp,score.mate):"—"}</div>
          <div className={"vertical-eval "+(flipped?"flipped":"")}><div className="white-share" style={{height:(score?.white_probability??.5)*100+"%"}}/></div></div>
          <Board fen={fen} info={info} flipped={flipped} selected={selected} last={current?.uci??null} badge={badge}
            onSelect={select} onMove={move} free={false} arrows={arrows&&!branch?(moves[index]?.lines??[]).map(l=>l.uci[0]).filter(Boolean):[]}/>
        </div>}
        {promote.length>0&&<div className="actions">Promote {promote.map(m=><button key={m} onClick={()=>void explore(m)}>{m[4].toUpperCase()}</button>)}</div>}
        <div className="row bottom"><div className="actions nav">
          <button onClick={()=>navigate(0)}>|‹</button><button onClick={()=>navigate((branch?.index??index)-1)}>‹</button>
          <button onClick={()=>navigate((branch?.index??index)+1)}>›</button>
          <button onClick={()=>navigate(branch?branch.positions.length-1:positions.length-1)}>›|</button></div>
          <span className="muted">{branch?"Line "+branch.index+" / "+(branch.positions.length-1):"Ply "+index+" / "+Math.max(0,positions.length-1)}</span></div>
        {branch&&<div className="actions branch-actions"><button onClick={returnGame}>Return to game</button>
          <button className="primary" disabled={busy||!!branch.id||branch.positions.length<2} onClick={()=>void saveLine()}>{branch.id?"Line saved":"Save line"}</button></div>}
        {moves.length>0&&<section className="card graph-card"><h2>Evaluation graph</h2><div className="eval-legend"><span><i className="white-key"/> White advantage</span><span><i className="black-key"/> Black advantage</span></div><EvalGraph moves={moves} index={index} go={mainGo}/></section>}
      </section>
      <aside className="panels">
        <section className="card"><div className="row"><h2>Move history</h2>
          {branch&&<button onClick={returnGame}>Return to game</button>}</div>
          <div className="move-table review-table"><div className="table-head"><span>Move</span><span>White</span><span>Black</span></div>
            {moveRows(positions).map(row=><div className="table-row" key={row.number}><span className="move-number">{row.number}.</span>
              {(["white","black"] as const).map(c=>{
                const ply=row[c],m=ply?moves[ply-1]:undefined;
                return ply?<button key={c} className={!branch&&index===ply?"active":""} onClick={()=>mainGo(ply)}>
                  {positions[ply]?.san} {m&&<small className={quality(m.label)} title={m.label}>{symbols[m.label]} {m.label}</small>}</button>:<span key={c} className="blank">—</span>;
              })}</div>)}
          </div>
        </section>

        {selectedMove&&lesson&&<section className="card coach-panel">
          <div className="row"><h2>Coach · {selectedMove.move_number}. {selectedMove.san}</h2>
            </div>
          <div className="step-progress"><div style={{width:((step+1)/Math.max(1,steps.length)*100)+"%"}}/></div>
          <p className="hint">Step {step+1} of {steps.length} · {lesson.model==="board-rules"?"Engine evidence":"Local coach"}</p>
          <h3>{activeStep?.title}</h3><p className="lesson-content">{activeStep?.body}</p>
          <div className="actions"><button disabled={!activeStep?.line_id} onClick={()=>{
            const line=run?.branches.find(b=>b.id===activeStep?.line_id);if(line)void openLine(line,step);
          }}>Show line on board</button>
          <button disabled={step===0} onClick={()=>goStep(step-1)}>Previous step</button>
          <button className="primary" disabled={step>=steps.length-1} onClick={()=>goStep(step+1)}>Next step</button></div>
        </section>}
        {selectedMove&&!lesson&&<section className="card"><div className="row"><h2>Move {selectedMove.move_number}. {selectedMove.san}</h2>
          <span className={quality(selectedMove.label)}>{symbols[selectedMove.label]} {selectedMove.label}</span></div>
          <p className="hint">{selectedMove.label==="Excellent"||selectedMove.label==="Best"||selectedMove.label==="Brilliant"||selectedMove.label==="Great"?"A strong move.":"No coaching lesson for this move."}</p>
          {selectedMove.lines[0]&&<p className="hint">Engine line: {selectedMove.lines[0].san.slice(0,6).join(" ")}</p>}</section>}
        {selectedMove&&selectedMove.lines.length>0&&<section className="card"><h2>Engine continuations</h2><p className="hint">From the position before the selected move. Select a move to explore through it.</p>{selectedMove.lines.map((line,i)=><div className="review-line" key={i}><strong>Line {i+1}</strong><div>{line.san.slice(0,8).map((san,j)=><button key={j} onClick={()=>void openLine({id:0,root_ply:selectedMove.ply-1,kind:"engine",title:"Engine line "+(i+1),moves:line.uci},undefined,j+1)}>{san}</button>)}</div></div>)}</section>}
        {run?.status==="complete"&&(selectedMove?.fen_before??fen)&&<HumanContext key={selectedMove?.fen_before??fen} fen={selectedMove?.fen_before??fen!} explore={uci=>void openLine({id:0,root_ply:selectedMove?selectedMove.ply-1:index,kind:"human",title:"Human context",moves:[uci]})}/>}
        {!!moves.length&&<section className="card"><div className="row"><h2>Move classifications</h2>
          </div>
          <div className="classification-grid"><strong>Class</strong><strong>White</strong><strong>Black</strong>
            {labels.map(label=><React.Fragment key={label}><span className={quality(label)}>{symbols[label]} {label}</span>
              {(["white","black"] as const).map(c=><button key={c} disabled={!counts[c][label]} onClick={()=>{
                const found=[...moves.slice(index),...moves.slice(0,index)].find(m=>m.colour===c&&m.label===label);
                if(found)mainGo(found.ply);
              }}>{counts[c][label]??0}</button>)}</React.Fragment>)}
          </div>
        </section>}
        <section className="card"><div className="row"><h2>Saved branches</h2>
          </div>
          <p className="hint">Lines near the current game move</p>
          {nearby.length?nearby.map(b=><button className="branch-link" key={b.id} onClick={()=>void openLine(b)}>{b.title} · {b.kind==="user"?"Saved":"Coach"}</button>):<p className="empty">No saved lines at this move.</p>}
          {!!run?.branches.length&&<details><summary>All saved branches ({run.branches.length})</summary>
            {run.branches.map(b=><button className="branch-link" key={b.id} onClick={()=>void openLine(b)}>Ply {b.root_ply} · {b.title}</button>)}</details>}
        </section>
        <section className="card"><div className="row"><h2>{moves.length?"Reanalyse game":"Analyse game"}</h2><span className="pill">Stockfish</span></div>
          <p className="hint">One analysis is saved per game. Reanalysis replaces engine results and coach lines, keeping your saved explorations.</p>
          <div className="controls"><label>Preset<select value={mode} onChange={e=>setMode(e.target.value)}>
            <option value="quick">Quick</option><option value="standard">Standard</option><option value="deep">Deep</option></select></label>
            <button className="primary" disabled={!!working} onClick={()=>void startReview()}>{working?"Analysing…":moves.length?"Reanalyse":"Analyse game"}</button></div>
          {working&&<p className="hint">{run?.completed??0} / {run?.total??0} plies</p>}
        </section>
      </aside>
    </div>
  </div>
}

function EvalGraph({moves,index,go}:{moves:ReviewDetail["moves"];index:number;go:(n:number)=>void}){
  const values=[moves[0].before_score,...moves.map(m=>m.after_score)];
  return <LineChart points={values.map((v,i)=>({x:i,y:Math.max(-1000,Math.min(1000,v.numeric)),label:(i===0?"Start":"Ply "+i)+" · "+(v.numeric>0?"White":v.numeric<0?"Black":"Equal")+" "+evaluation(v.cp,v.mate)}))}
    xLabel="Ply" yLabel="Evaluation" formatX={n=>Math.round(n).toString()} formatY={n=>(n>0?"+":"")+(n/100).toFixed(1)}
    split selected={index} onPick={go}/>;
}
