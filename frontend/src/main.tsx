import { reviewRequest, type ReviewDetail } from "./reviewApi";
import { ReviewNotifications } from "./ReviewNotifications";
import { PromotionDialog } from "./PromotionDialog";
import {interruptCoach} from "./coachNavigation";
import React, { useEffect, useRef, useState } from "react";
import { createRoot } from "react-dom/client";
import { post, type Position, type BoardInfo, type Game, type Analysis } from "./api";
import { Board, squares, type ArrowTheme, type InsightCue } from "./Board";
import { SelfBoardInsights } from "./SelfBoardInsights";
import { clearSelfBoardLessonMemory } from "./BoardLesson";
import { streamHumanLines, type HumanMode, type HumanResult } from "./humanEngine";
import { Piece } from "./Piece";
import { Icon } from "./Icon";
import { useTabState, writeTab, clearTab, initializeHistory } from "./tabState";
import { AuthGate } from "./AuthGate";
import { GameLibrary } from "./GameLibrary";
import { ActivityView } from "./ActivityView";
import { ReviewView } from "./ReviewView";
import { CoachVoiceControl } from "./CoachVoice";
import { CoachLegend } from "./CoachLegend";
import { CoachView } from "./CoachPanel";
import { CoachPractice } from "./CoachPractice";
import { BotPlayView } from "./BotPlayView";
import { LearningsView } from "./LearningsView";
import { GeneralPuzzles } from "./GeneralPuzzles";
import { NotationTraining } from "./NotationTraining";
import { recordAnalysis } from "./libraryApi";
import { MoveTable } from "./MoveTable";
import { streamAnalysis } from "./engine";
import { TablebasePanel } from "./TablebasePanel";
import { editFen, pgnFrom, unlockAudio, sound, moveSound } from "./study";
import "./style.css";
import "./coach.css";
import "./boardCoach.css";
import "./study.css";
import "./typography.css";

const newInsightSession=()=>typeof crypto.randomUUID==="function"?crypto.randomUUID():Date.now()+"-"+Math.random();
const start:Position={fen:"rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1",ply:0,san:null,uci:null};
const empty="8/8/8/8/8/8/8/8 w - - 0 1";
function score(cp:number|null,mate:number|null){
  return mate!==null?(mate<0?"-":"+")+"M"+Math.abs(mate):cp===null?"-":(cp>0?"+":"")+(cp/100).toFixed(2);
}
function lineGroups(fen:string,moves:string[]){
  const groups:{san:string;j:number}[][]=[];
  let black=fen.split(" ")[1]==="b";
  moves.forEach((san,j)=>{
    if(!black||!groups.length)groups.push([]);
    groups[groups.length-1].push({san,j});
    black=!black;
  });
  return groups;
}
function App(){
  const [view,setView]=useTabState<"analysis"|"games"|"activity"|"review"|"coach"|"openings"|"bot"|"puzzles"|"notation"|"legend">("workspace-page","analysis",true);
  const [practiceTag,setPracticeTag]=useTabState<string|null>("practice-tag",null,true);
  const [reviewId,setReviewId]=useTabState<number|null>("review-id",null,true);
  const [reviewTarget,setReviewTarget]=useTabState<{analysisId:number;ply:number}|null>("review-target",null,true);
  const [positions,setPositions]=useTabState<Position[]>("analysis-positions",[start]);
  const [original,setOriginal]=useTabState<Position[]>("analysis-original",[start]);
  const [index,setIndex]=useTabState<number>("analysis-index",0),[info,setInfo]=useState<BoardInfo|null>(null);
  const [selected,setSelected]=useState<string|null>(null),[promote,setPromote]=useState<string[]>([]);
  const [flipped,setFlipped]=useState(false),[analysis,setAnalysis]=useState<Analysis|null>(null);
  const [busy,setBusy]=useState(false),[playing,setPlaying]=useState(false);
  const [arrows,setArrows]=useState(true),[muted,setMuted]=useState(false);
  const [boardInsights,setBoardInsights]=useState(()=>{
    try{return localStorage.getItem("gambit-board-insights")!=="off"}catch{return true}
  });
  function toggleBoardInsights(enabled:boolean){
    setBoardInsights(enabled);
    if(!enabled)setSelfCue(null);
    try{localStorage.setItem("gambit-board-insights",enabled?"on":"off")}catch{/* optional */}
  }
  const [arrowEngine,setArrowEngine]=useState<ArrowTheme>("stockfish");
  const [human,setHuman]=useState<Partial<Record<HumanMode,HumanResult>>>({});
  const [humanErrors,setHumanErrors]=useState<Partial<Record<HumanMode,string>>>({});
  const [error,setError]=useState("");
  const [dialog,setDialog]=useState<"pgn"|"fen"|null>(null),[input,setInput]=useState("");
  const [draft,setDraft]=useState<string|null>(null),[tool,setTool]=useState("move");
  const [notice,setNotice]=useState("");
  const [selfCue,setSelfCue]=useState<InsightCue|null>(null);
  const [insightRun,setInsightRun]=useState(newInsightSession);
  const playback=useRef(0),previous=useRef(start.fen),soundOff=useRef(false);
  const analysisFen=useRef<string|null>(null);
  const pendingQuality=useRef<{fen:string;beforeFen:string;uci:string;before:Analysis;depth:number}|null>(null);
  const fen=draft??positions[index]?.fen??start.fen;
  soundOff.current=muted;
  useEffect(()=>{
    const unlock=()=>unlockAudio();
    window.addEventListener("pointerdown",unlock);window.addEventListener("keydown",unlock);
    return ()=>{window.removeEventListener("pointerdown",unlock);window.removeEventListener("keydown",unlock)};
  },[]);
  useEffect(()=>{
    const c=new AbortController();setInfo(null);setAnalysis(null);setSelected(null);setPromote([]);
    analysisFen.current=null;
    if(pendingQuality.current?.fen!==fen)pendingQuality.current=null;
    if(draft!==null||fen===empty)return ()=>c.abort();
    post<BoardInfo>("position",{fen},c.signal).then(data=>{
      setInfo(data);
      if(previous.current!==fen&&!soundOff.current)sound(moveSound(previous.current,fen,data.check,data.checkmate));
      previous.current=fen;
    }).catch(e=>{if(e.name!=="AbortError")setError(e.message)});
    return ()=>c.abort();
  },[fen,draft!==null]);
  useEffect(()=>{
    if(view!=="analysis"||draft!==null||playing||!info||info.fen!==fen)return;
    const c=new AbortController();let timer:ReturnType<typeof setTimeout>;
    async function run(){
      if(c.signal.aborted)return;
      setBusy(true);
      try{
        await streamAnalysis(fen,c.signal,a=>{
          if(c.signal.aborted)return;
          analysisFen.current=fen;setAnalysis(a);
          const pending=pendingQuality.current, depth=a.lines[0]?.depth??0;
          if(!pending||pending.fen!==fen||depth<14||depth<=pending.depth)return;
          // Refresh only at a few depths using the existing Stockfish search.
          const stage=depth>=22?22:depth>=18?18:14;
          if(pending.depth>=stage)return;
          pending.depth=stage;
          void post<{label:string;square:string}>("live-quality",{
            fen:pending.beforeFen,uci:pending.uci,before:pending.before.lines.slice(0,3).map(l=>({
              cp:l.cp,mate:l.mate,uci:l.uci.slice(0,8)
            })),after:{cp:a.lines[0].cp,mate:a.lines[0].mate}
          },c.signal).then(q=>{
            if(!c.signal.aborted&&pendingQuality.current===pending&&pending.depth===stage)
              setPositions(old=>old.map(p=>p.fen===fen&&p.uci===pending.uci?{...p,quality:q.label,qualityBest:pending.before.lines[0]?.uci[0]}:p));
          }).catch(()=>{});
        });
      }catch(e){
        if(!c.signal.aborted){
          if((e as Error).message.includes("busy")){timer=setTimeout(()=>void run(),700);return}
          setError((e as Error).message);
        }
      }finally{if(!c.signal.aborted)setBusy(false)}
    }
    timer=setTimeout(()=>void run(),250);
    return ()=>{c.abort();clearTimeout(timer);setBusy(false)};
  },[fen,info,playing,draft!==null,view]);
  useEffect(()=>{
    setHuman({});setHumanErrors({});
    if(view!=="analysis"||draft!==null||playing||!info||info.fen!==fen||info.outcome)return;
    const c=new AbortController();
    const timer=setTimeout(()=>{
      for(const mode of ["high","mine"] as const){
        void streamHumanLines(fen,mode,c.signal,result=>{
          if(!c.signal.aborted)setHuman(old=>({...old,[mode]:result}));
        }).catch(e=>{
          if(!c.signal.aborted)setHumanErrors(old=>({...old,[mode]:(e as Error).message}));
        });
      }
    },650);
    return ()=>{c.abort();clearTimeout(timer)};
  },[fen,info,playing,draft!==null,view]);
  function stop(){playback.current++;setPlaying(false)}
  function go(i:number){
    interruptCoach("position");
    const target=Math.max(0,Math.min(positions.length-1,i));
    const next=positions[target];
    pendingQuality.current=target===index+1&&next?.uci&&!next.quality&&analysisFen.current===fen&&analysis?.lines.length
      ? {fen:next.fen,beforeFen:fen,uci:next.uci,before:analysis,depth:0}:null;
    recordAnalysis();stop();setIndex(target);setError("");
  }
  useEffect(()=>{
    const handler=(e:KeyboardEvent)=>{
      const target=e.target as HTMLElement;
      if(view!=="analysis"||dialog||draft!==null||target.isContentEditable||["INPUT","TEXTAREA","SELECT"].includes(target.tagName))return;
      if(e.key==="ArrowLeft"||e.key==="ArrowRight"){
        e.preventDefault();e.stopPropagation();go(index+(e.key==="ArrowLeft"?-1:1));
      }
    };
    window.addEventListener("keydown",handler,true);
    return ()=>window.removeEventListener("keydown",handler,true);
  },[index,positions,dialog,draft,view]);
  async function load(kind:"pgn"|"fen",value:string){
    interruptCoach("position");
    stop();setError("");
    try{
      const g=await post<Game>("load",{[kind]:value});
      recordAnalysis();
      previous.current=g.positions[g.positions.length-1].fen;
      setPositions(g.positions);setOriginal(g.positions);
      setIndex(g.positions.length-1);setDialog(null);setDraft(null);
    }catch(e){setError((e as Error).message)}
  }
  function editMove(from:string,to:string){
    if(draft===null||from===to)return;
    const p=squares(draft)[from];if(p)setDraft(editFen(draft,{[from]:"",[to]:p}));
    setSelected(null);
  }
  async function play(moves:string[],animate=false){
    interruptCoach("position");
    stop();setError("");
    const token=playback.current;
    try{
      const r=await post<{positions:Position[]}>("line",{fen,moves});
      recordAnalysis();
      if(token!==playback.current)return;
      const next=r.positions.slice(1).map((p,i)=>({...p,ply:index+i+1}));
      if(!next.length)return;
      if(!animate&&moves.length===1&&analysisFen.current===fen&&analysis?.lines.length){
        pendingQuality.current={fen:next[0].fen,beforeFen:fen,uci:moves[0],before:analysis,depth:0};
      }else pendingQuality.current=null;
      setPositions(old=>[...old.slice(0,index+1),...next]);
      if(animate&&next.length>1){
        setPlaying(true);
        for(let i=0;i<next.length;i++){
          if(token!==playback.current)return;
          setIndex(index+i+1);
          await new Promise(resolve=>setTimeout(resolve,300));
        }
        if(token===playback.current)setPlaying(false);
      }else setIndex(index+next.length);
    }catch(e){setError((e as Error).message);setPlaying(false)}
  }
  function move(from:string,to:string){
    if(draft!==null){editMove(from,to);return}
    const choices=info?.legal.filter(m=>m.uci.slice(0,2)===from&&m.uci.slice(2,4)===to)??[];
    if(choices.length>1)setPromote(choices.map(m=>m.uci));
    else if(choices.length===1)void play([choices[0].uci]);
  }
  function select(sq:string){
    if(draft!==null){
      if(tool!=="move"){setDraft(editFen(draft,{[sq]:tool==="erase"?"":tool}));setSelected(null);return}
      if(selected&&selected!==sq){editMove(selected,sq);return}
      setSelected(squares(draft)[sq]&&selected!==sq?sq:null);return;
    }
    if(!info)return;
    if(selected&&info.legal.some(m=>m.uci.slice(0,2)===selected&&m.uci.slice(2,4)===sq)){move(selected,sq);return}
    setSelected(info.legal.some(m=>m.uci.slice(0,2)===sq)&&selected!==sq?sq:null);
  }
  async function applyDraft(){
    if(draft===null)return;
    try{
      const data=await post<BoardInfo>("position",{fen:draft});
      const p={fen:data.fen,ply:0,san:null,uci:null};
      previous.current=p.fen;setPositions([p]);setOriginal([p]);
      setIndex(0);setDraft(null);setError("");
    }catch(e){setError("Position must be legal before analysis: "+(e as Error).message)}
  }
  function open(kind:"pgn"|"fen"){setDialog(kind);setInput(kind==="fen"?fen:"");setError("")}
  async function copy(value:string,label:string){
    try{await navigator.clipboard.writeText(value);setNotice(label+" copied");setTimeout(()=>setNotice(""),1800)}
    catch{setError("Clipboard unavailable")}
  }
  const quality=positions[index]?.quality;
  const issueReply=quality&&["inaccuracy","mistake","miss","blunder"].includes(quality.toLowerCase())&&analysisFen.current===fen
    ? (analysis?.lines[0]?.uci.slice(0,Math.abs(analysis?.lines[0]?.mate??99)<=5?12:4).join(",")??"") : "";
  const best=analysis?.lines[0];
  const white=best?(best.mate!==null?(best.mate>0?100:0):100/(1+Math.exp(-(best.cp??0)/250))):50;
  const lines=analysis?.lines??[];
  const selectedLines=arrowEngine==="stockfish"?lines:
    human[arrowEngine]?.fen===fen?human[arrowEngine]!.lines:[];
  const branched=positions.length!==original.length||positions.some((p,i)=>p.fen!==original[i]?.fen);
  return <div className="shell">
    <ReviewNotifications openGame={analysisId=>{
      // Resolve the game through the review detail before opening it.
      void reviewRequest<ReviewDetail>(String(analysisId)).then(r=>{
        writeTab("review-position:"+r.game_id,0);setReviewTarget(null);setReviewId(r.game_id);setView("review");
      }).catch(()=>{});
    }}/>
    <header className="topbar"><div className="brand"><span className="brand-icon">♞</span>Gambit</div>
      <span className="divider"/><nav className="main-nav" aria-label="Workspace">
        {(["analysis","games","bot","openings","puzzles","notation"] as const).map(v=><button key={v} className={view===v||(view==="review"&&v==="games")?"current":""} onClick={()=>setView(v)}>
          {v==="games"?"Game library":v==="analysis"?"Board analysis":v==="bot"?"Play bot":v==="puzzles"?"Puzzles":v==="notation"?"Notation":"Learnings"}</button>)}
      </nav><div className="account-nav"><CoachVoiceControl/><button className={"profile-link "+(view==="activity"?"current":"")} onClick={()=>setView("activity")}>Profile</button><button className={"profile-link "+(view==="coach"?"current":"")} onClick={()=>{setPracticeTag(null);setView("coach")}}>Coach</button><button className={"profile-link "+(view==="legend"?"current":"")} onClick={()=>setView("legend")}>Coach legend</button><button className="logout" onClick={()=>{clearTab();window.dispatchEvent(new Event("gambit-logout"))}}>Sign out</button></div>
    </header>
    <main>
      <div hidden={view!=="analysis"}>
      <div className="heading"><div><div className="eyebrow">STUDY / ANALYSIS</div><h1>Board analysis</h1>
        <p>Explore temporary positions with Stockfish and Maia at your own pace.</p></div>
        <div className="actions"><button onClick={()=>open("fen")}>Load FEN</button>
          <button className="primary" onClick={()=>open("pgn")}>Load PGN</button></div>
      </div>
      {error&&<div className="error" role="alert">{error}<button onClick={()=>setError("")}>Dismiss</button></div>}
      <div className="workspace">
        <section className="board-area">
          <div className="row"><span className="pill">{draft!==null?"Position editor":fen===empty?"Empty board":(info?.turn==="black"?"Black":"White")+" to move"}</span>
            <div className="actions"><label className="switch"><input type="checkbox" checked={arrows} onChange={e=>setArrows(e.target.checked)}/> <span>Show lines</span></label>
              <label className="switch" title="Generate coach insights for board analysis"><input type="checkbox" checked={boardInsights} onChange={e=>toggleBoardInsights(e.target.checked)}/> <span>Board insights</span></label>
              <button className="icon-control" onClick={()=>setFlipped(!flipped)} title="Flip board"><Icon name="flip"/> <span>Flip</span></button>
              <button className="icon-control" aria-label={muted?"Enable sound":"Mute sound"} title={muted?"Sound off":"Sound on"} onClick={()=>{setMuted(!muted);unlockAudio()}}><Icon name={muted?"muted":"sound"}/></button></div></div>
          <div className="board-with-eval">
            <div className="eval-column">
              <div className="eval-score">{best?score(best.cp,best.mate):"-"}</div>
              <div className={"vertical-eval "+(flipped?"flipped":"")} title={"White evaluation: "+(best?score(best.cp,best.mate):"-")}>
                <div className="white-share" style={{height:white+"%"}}/>
              </div>
            </div>
            <Board fen={fen} info={info} flipped={flipped} selected={selected}
              last={draft===null?positions[index].uci:null} onSelect={select} onMove={move}
              insightCue={boardInsights?selfCue:null} arrows={arrows&&draft===null&&(!boardInsights||!selfCue)?selectedLines.map(l=>l.uci[0]).filter(Boolean):[]} arrowTheme={arrowEngine} badge={draft===null&&positions[index]?.quality&&positions[index]?.uci
                ? {square:positions[index].uci!.slice(2,4),label:positions[index].quality!}:null} badgeAtEdge free={draft!==null}/>
          </div>
        {!!promote.length&&<PromotionDialog moves={promote} fen={fen} onChoose={m=>void play([m])} onCancel={()=>setPromote([])}/>}
          <div className="row bottom"><div className="actions nav">
            <button disabled={!index} title="First position" onClick={()=>go(0)}>|‹</button>
            <button disabled={!index} title="Previous move" onClick={()=>go(index-1)}>‹</button>
            <button disabled={index===positions.length-1} title="Next move" onClick={()=>go(index+1)}>›</button>
            <button disabled={index===positions.length-1} title="Last position" onClick={()=>go(positions.length-1)}>›|</button>
          </div><span className="muted">Ply {index} / {positions.length-1}</span></div>
          <div className="board-options">
            <label><input type="checkbox" checked={draft!==null} onChange={e=>{
              stop();setError("");setSelected(null);setTool("move");
              if(e.target.checked)setDraft(fen);else setDraft(null);
            }}/> Free position editor</label>
          </div>
          {draft!==null&&<div className="editor">
            <p>Move any piece, or select a piece to place on the board.</p>
            <div className="actions editor-actions"><button onClick={()=>{setDraft(start.fen);setSelected(null);setTool("move")}}>Standard board</button><button onClick={()=>{setDraft(empty);setSelected(null)}}>Clear board</button></div>
            <div className="palette">{["move","erase",..."KQRBNPkqrbnp"].map(p=><button key={p} className={tool===p?"active":""} onClick={()=>{setTool(p);setSelected(null)}}>
              {p==="move"?"Move":p==="erase"?"Erase":<span className="palette-piece"><Piece piece={p}/></span>}</button>)}</div>
            <div className="actions"><label>Turn <select value={draft.split(" ")[1]} onChange={e=>setDraft(editFen(draft,{},e.target.value))}>
              <option value="w">White</option><option value="b">Black</option></select></label>
              <button onClick={()=>{setDraft(null);setError("")}}>Cancel</button><button className="primary" onClick={()=>void applyDraft()}>Apply position</button></div>
          </div>}
          <p className="hint">Drag or select a piece to move. Use ← and → to navigate history.</p>
          <p className="art-credit">Chess artwork by Nendra Wahyu on <a href="https://www.vecteezy.com/" target="_blank" rel="noreferrer">Vecteezy</a></p>
        </section>
        <aside className="panels">
          {draft===null&&<TablebasePanel fen={fen} onMove={uci=>void play([uci])}/>}
          {view==="analysis"&&draft===null&&boardInsights&&<SelfBoardInsights key={insightRun} session={insightRun} fen={fen}
            initialFen={positions[0]?.fen} history={positions.slice(1,index).map(p=>p.uci).filter(Boolean).join(",")}
            previous={index>0?positions[index-1]?.fen:undefined} played={positions[index]?.uci??undefined}
            label={quality} reply={issueReply} alternative={positions[index]?.qualityBest}
            mate={issueReply?analysis?.lines[0]?.mate:undefined}
            onCue={setSelfCue}/>}
          <section className="card engine-card board-engine-card">
            <div className="board-engine-heading"><h2>Engine analysis</h2>
              <div className="engine-picker" role="radiogroup" aria-label="Engine arrows on board">
                {([["stockfish","Stockfish"],["high","Maia 2600"],["mine","My Elo"]] as const).map(([id,label])=>
                  <label key={id} className={"engine-choice "+id}>
                    <input type="radio" name="board-engine" value={id} checked={arrowEngine===id}
                      onChange={()=>setArrowEngine(id)}/><span>{label}</span>
                  </label>)}
              </div>
            </div>
            <div className="board-engine-group stockfish">
              <div className="board-engine-subhead"><h3>Stockfish</h3>
                <span>{best?"Depth "+best.depth:busy?"Analysing…":"Waiting"}</span>
                {best&&<strong className="compact-score">{score(best.cp,best.mate)}</strong>}
              </div>
              {[0,1,2].map(i=>{const l=lines[i];return <div className="compact-line" key={i}>
                <b>{l?score(l.cp,l.mate):"Line "+(i+1)}</b>
                <div className="compact-pv">{l&&lineGroups(fen,l.san.slice(0,8)).map((group,g)=>
                  <span className="full-move" key={g}>{g>0&&<span className="ply-separator">|</span>}
                    {group.map(({san,j})=><button key={j} title={"Play through "+san}
                      onClick={()=>void play(l.uci.slice(0,j+1),true)}>{san}</button>)}
                  </span>)}</div>
              </div>})}
            </div>
            {(["high","mine"] as const).map(mode=>{
              const result=human[mode]?.fen===fen?human[mode]:undefined;
              return <div className={"board-engine-group "+mode} key={mode}>
                <div className="board-engine-subhead"><h3>{mode==="high"?"Maia 2600":"Maia · My Elo"}</h3>
                  <span>{result?"Elo "+result.elo:humanErrors[mode]?"Unavailable":"Waiting…"}</span>
                </div>
                {humanErrors[mode]?<p className="engine-message">{humanErrors[mode]}</p>:
                  [0,1,2].map(i=>{const l=result?.lines[i];return <div className="compact-line" key={i}>
                    <b>Line {i+1}</b>
                    <div className="compact-pv">{l&&lineGroups(fen,l.san.slice(0,8)).map((group,g)=>
                      <span className="full-move" key={g}>{g>0&&<span className="ply-separator">|</span>}
                        {group.map(({san,j})=><button key={j} title={"Play through "+san}
                          onClick={()=>void play(l.uci.slice(0,j+1),true)}>{san}</button>)}
                      </span>)}</div>
                  </div>})}
              </div>
            })}
            {draft!==null&&<p className="engine-message">Apply a valid position to analyse.</p>}
          </section>
          <section className="card history-card"><div className="row"><h2>Move history</h2>
            <div className="actions history-actions">
              <button title="Go to the start of the current move history" disabled={index===0&&draft===null} onClick={()=>{
                setDraft(null);go(0);
              }}>Start</button>
              <button title="Restore the original game and reset board insight narration" onClick={()=>{
                clearSelfBoardLessonMemory();setInsightRun(newInsightSession());setSelfCue(null);
                pendingQuality.current=null;stop();setDraft(null);setPositions(original);setIndex(0);setError("");
              }}>Restore</button>
            </div>
          </div>
            <MoveTable positions={positions} index={index} go={go}/>
          </section>
          <section className="card"><div className="row"><h2>Position</h2></div><code>{fen}</code>
            <div className="actions"><button onClick={()=>void copy(fen,"FEN")}>Copy FEN</button>
              <button disabled={draft!==null} onClick={()=>void copy(pgnFrom(positions),"PGN")}>Copy PGN</button></div>
          </section>
        </aside>
      </div>
      </div>
      <div hidden={view!=="games"}><GameLibrary active={view==="games"} openGame={id=>{writeTab("review-position:"+id,0);setReviewTarget(null);setReviewId(id);setView("review")}}/></div>
      <div hidden={view!=="activity"}><ActivityView active={view==="activity"}/></div>
      {view==="openings"&&<LearningsView/>}
      {view==="puzzles"&&<GeneralPuzzles/>}
      {view==="notation"&&<NotationTraining/>}
      {view==="bot"&&<BotPlayView/>}
      {view==="legend"&&<CoachLegend/>}
      {view==="coach"&&(practiceTag!==null
        ? <div><div className="heading"><div><div className="eyebrow">COACH / PRACTICE</div><h1>Game practice</h1><p>Find the strongest move in positions from your games.</p></div></div>
            <CoachPractice key={practiceTag} tag={practiceTag==="all"?undefined:practiceTag} close={()=>setPracticeTag(null)}/></div>
        : <CoachView openPractice={setPracticeTag} openReview={(id,analysisId,ply)=>{writeTab("review-position:"+id,ply);setReviewTarget({analysisId,ply});setReviewId(id);setView("review")}}/>)}
      {view==="review"&&reviewId!==null&&<ReviewView gameId={reviewId} target={reviewTarget} back={()=>setView(reviewTarget?"coach":"games")}/>}
    </main>
    {notice&&<div className="toast" role="status">{notice}</div>}
    {dialog&&<div className="overlay"><section className="dialog" role="dialog" aria-modal="true" aria-label={"Load "+dialog}>
      <div className="row"><h2>Load {dialog.toUpperCase()}</h2><button onClick={()=>{setDialog(null);setError("")}}>Close</button></div>
      <textarea autoFocus value={input} onChange={e=>setInput(e.target.value)} rows={dialog==="pgn"?9:3}/>
      {error&&<p role="alert">{error}</p>}
      <div className="actions"><button onClick={()=>{setDialog(null);setError("")}}>Cancel</button>
        <button className="primary" disabled={!input.trim()} onClick={()=>void load(dialog,input)}>Load position</button></div>
    </section></div>}
  </div>
}
initializeHistory();
createRoot(document.getElementById("root")!).render(<AuthGate><App/></AuthGate>);
