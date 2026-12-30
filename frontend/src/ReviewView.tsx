import { interruptCoach } from "./coachNavigation";
import { BoardLesson, type BoardLessonData, type LessonFrame } from "./BoardLesson";
import { readCoachMode, type CoachMode } from "./CoachMode";
import { ReviewChat } from "./ReviewChat";
import type { InsightCue } from "./Board";
import { PromotionDialog } from "./PromotionDialog";
import { SavedCoachText } from "./SavedCoachText";
import { readTab, writeTab } from "./tabState";
import React, { useEffect, useRef, useState } from "react";
import { post, type BoardInfo, type Game, type Position } from "./api";
import { Board } from "./Board";
import { Icon, MoveSymbol } from "./Icon";
import { libraryRequest } from "./libraryApi";
import { evaluation, reviewRequest, reviewStreamRequest, type ReviewDetail, type ReviewRun, type StudyLine, type ReviewScore } from "./reviewApi";
import { labels, quality } from "./classifications";
import { moveRows, moveSound, sound, unlockAudio } from "./study";
import { LineChart } from "./LineChart";
import { TeacherIcon } from "./TeacherIcon";
import { ContinuationLines, type Annotation, type Continuation } from "./ContinuationLines";
import { TablebasePanel } from "./TablebasePanel";

type Metadata={white:string;black:string;source:string;played_at:string;pgn:string;colour:string|null};
type Branch={root:number;positions:Position[];index:number;id?:number;title:string;guided?:boolean};

export function ReviewView({gameId,back,target}:{gameId:number;back:()=>void;target?:{analysisId:number;ply:number}|null}){
  const [mobileLayout,setMobileLayout]=useState(()=>window.matchMedia("(max-width: 600px)").matches);
  useEffect(()=>{
    const query=window.matchMedia("(max-width: 600px)");
    const update=()=>setMobileLayout(query.matches);
    query.addEventListener("change",update);
    update();
    return ()=>query.removeEventListener("change",update);
  },[]);
  const [meta,setMeta]=useState<Metadata|null>(null),[positions,setPositions]=useState<Position[]>([]);
  const [runId,setRunId]=useState<number|null>(null),[run,setRun]=useState<ReviewDetail|null>(null);
  const [index,setIndex]=useState(0),[branch,setBranch]=useState<Branch|null>(null),[coachPly,setCoachPly]=useState(0);
  const [info,setInfo]=useState<BoardInfo|null>(null),[selected,setSelected]=useState<string|null>(null);
  const [error,setError]=useState(""),[mode,setMode]=useState("deep"),[refresh,setRefresh]=useState(0);
  const coachMode=readCoachMode();
  const [insightCue,setInsightCue]=useState<InsightCue|null>(null);
  const [exploredResult,setExploredBoard]=useState<{key:string;data:BoardLessonData}|null>(null);
  const insightRequest=useRef(0);
  const autoPrepared=useRef(new Set<number>());
  const [previewReset,setPreviewReset]=useState(0);
  const [flipped,setFlipped]=useState(false),[arrows,setArrows]=useState(true),[muted,setMuted]=useState(false);
  const [step,setStep]=useState(0),[busy,setBusy]=useState(false),[promote,setPromote]=useState<string[]>([]);
  const [annotation,setAnnotation]=useState<Annotation|null>(null),[annotationError,setAnnotationError]=useState(""),[humanError,setHumanError]=useState(""),[humanLoading,setHumanLoading]=useState(false);
  const annotations=useRef(new Map<string,Promise<Annotation>>()),activeAnnotation=useRef("");
  const engineQueue=useRef<Promise<unknown>>(Promise.resolve());
  const [exploredScore,setExploredScore]=useState<{fen:string;score:ReviewScore}|null>(null);
  const [explorationLoading,setExplorationLoading]=useState(false),[explorationError,setExplorationError]=useState("");
  const returnIndex=useRef(0),requestId=useRef(0),previous=useRef(""),muteRef=useRef(false);
  const [coachSpeaking,setCoachSpeaking]=useState(false);
  function cancelAuto(){
    window.dispatchEvent(new Event("gambit-board-coach-pause"));
  }

  muteRef.current=muted;
  const current=branch?branch.positions[branch.index]:positions[index],fen=current?.fen;
  const explorationKey=branch&&!branch.guided
    ? annotationKey(branch.root,branch.positions.slice(1,branch.index+1).map(p=>p.uci!).filter(Boolean)):"";
  const exploredBoard=exploredResult?.key===explorationKey?exploredResult.data:null;
  const moves=run?.moves??[];
  const selectedMove=coachPly?moves[coachPly-1]:undefined;
  const opponentMove=!!meta?.colour&&!!selectedMove&&selectedMove.colour!==meta.colour;
  const coachEligible=!!selectedMove&&["Good","Inaccuracy","Mistake","Miss","Blunder","Great","Brilliant","Tricky"].includes(selectedMove.label);
  // Engine lines belong to the displayed board, while coachPly identifies
  // the recorded move being explained (the preceding ply).
  const boardPly=branch?.root??index;
  const mainLines=moves[boardPly]?.lines??moves[boardPly-1]?.after_lines??[];
  const branchAnnotation=branch&&branch.index>0&&annotation?.ply===branch.index
    &&annotation.uci===branch.positions[branch.index]?.uci?annotation:null;
  const boardLines=branch&&branch.index>0?branchAnnotation?.lines??[]:mainLines;
  const lesson=run?.coaching[String(coachPly)];
  const steps=lesson?.steps??[];
  const activeStep=steps[step];
  const [humanText,setHumanText]=useState(""),[humanRetry,setHumanRetry]=useState(0);
  const activeCoachMode=readCoachMode();
  useEffect(()=>{
    function state(event:Event){
      const d=(event as CustomEvent<{element:Element;speaking:boolean}>).detail;
      if(d?.element?.closest(".review-view .coach-panel"))setCoachSpeaking(d.speaking);
    }
    window.addEventListener("gambit-coach-narration-state",state);
    return ()=>window.removeEventListener("gambit-coach-narration-state",state);
  },[]);
  // Review observations are delivered with the saved review. Selecting a move
  // never runs board analysis or calls a language model.
  const boardReview=run?.board_insights_outdated?null:run?.board_observations?.[String(coachPly)]??null;
  useEffect(()=>{
    if(!runId||!run?.board_insights_outdated||run.status!=="complete"||autoPrepared.current.has(runId))return;
    autoPrepared.current.add(runId);
    void prepareBoardInsights();
  },[runId,run?.board_insights_outdated,run?.status]);
  useEffect(()=>{
    if(!runId||!coachPly||!activeStep?.human_pending)return;
    let live=true;
    setHumanText("");setHumanError("");
    const key=String(runId)+":"+coachPly+":"+step+":"+(lesson?.model??"board-rules");
    reviewStreamRequest(runId+"/human-steps/"+coachPly+"/explain/"+step,{},t=>{if(live)setHumanText(t)})
      .then(body=>{
        if(!live)return;
        setRun(old=>old?{...old,coaching:{...old.coaching,[String(coachPly)]:{
          ...old.coaching[String(coachPly)],steps:old.coaching[String(coachPly)].steps.map((s,i)=>
            i===step?{...s,body,human_pending:false}:s)}}}:old);
      }).catch(e=>{if(live)setHumanError(e.message)});
    return ()=>{live=false};
  },[runId,coachPly,step,activeStep?.human_pending,humanRetry]);
  const currentMain=branch?undefined:index?moves[index-1]:undefined;
  const badge=current?.uci&&(currentMain?.label||branchAnnotation?.label)
    ?{square:current.uci.slice(2,4),label:(currentMain?.label??branchAnnotation?.label)!}:null;

  useEffect(()=>{
    let live=true;annotations.current.clear();setError("");setRun(null);setIndex(0);setBranch(null);setRunId(null);setPositions([]);
    async function load(){
      const m=await libraryRequest<Metadata>("games/"+gameId);
      const g=await post<Game>("load",{pgn:m.pgn});
      const runs=await reviewRequest<ReviewRun[]>("games/"+gameId);
      if(!live)return;
      setMeta(m);setFlipped(m.colour==="black");setPositions(g.positions);
      setRunId(runs[0]?.id??null);
      const saved=readTab<number>("review-position:"+gameId,target?.ply??0);
      const at=Math.max(0,Math.min(Number.isFinite(saved)?saved:0,g.positions.length-1));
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
        let r=await reviewRequest<ReviewDetail>(String(runId));
        if(!live)return;
        if(!live)return;
        setRun(r);
        if(["pending","running","cancelling"].includes(r.status))timer=setTimeout(()=>void poll(),1000);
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
  function annotationKey(root:number,uci:string[]){return root+":"+uci.join(",")}
  function getAnnotation(root:number,uci:string[]):Promise<Annotation>{
    const key=annotationKey(root,uci),cached=annotations.current.get(key);if(cached)return cached;
    const task=(async()=>{
      const payload={root_ply:root,moves:uci};
      let data:{san:string;lines:Continuation[];label:string|null};
      for(let attempt=0;;attempt++){
        try{data=await reviewRequest(""+runId+"/explore",payload);break}
        catch(e){if(attempt>=3)throw e;await new Promise(r=>setTimeout(r,500*(attempt+1)))}
      }
      const base={ply:uci.length,uci:uci[uci.length-1],model:"Local coach",lines:data.lines,label:data.label,streaming:true};
      if(activeAnnotation.current===key)setAnnotation({...base,body:""});
      const body=await reviewStreamRequest(""+runId+"/explore/coach",payload,text=>{
        if(activeAnnotation.current===key)setAnnotation({...base,body:text});
      });
      return {...base,body,streaming:false};
    })();
    annotations.current.set(key,task);void task.catch(()=>annotations.current.delete(key));return task;
  }
  useEffect(()=>{
    let live=true;activeAnnotation.current="";setAnnotation(null);setAnnotationError("");
    setExplorationLoading(false);setExplorationError("");setExploredBoard(null);
    if(branch&&branch.index>0&&runId){
      const uci=branch.positions.slice(1,branch.index+1).map(p=>p.uci!).filter(Boolean);
      const key=annotationKey(branch.root,uci);
      activeAnnotation.current=key;
      // Coalesce rapid moves/navigation. The shared short Stockfish engine
      // must not accumulate a backlog of obsolete exploration requests.
      const timer=window.setTimeout(()=>{
        const task=engineQueue.current.catch(()=>{}).then(async()=>{
          if(!live)return;
          const a=await reviewRequest<{lines:Continuation[];label:string|null;score:ReviewScore}>(""+runId+"/explore",{root_ply:branch.root,moves:uci});
          if(live){
            setExploredScore({fen:branch.positions[branch.index].fen,score:a.score});
            setAnnotation(old=>({...old,ply:uci.length,uci:uci[uci.length-1],
              body:old?.body??"",model:old?.model??"",lines:a.lines,label:a.label}));
          }
        }).catch(e=>{if(live)setAnnotationError(e.message)});
        engineQueue.current=task;
      },250);
      const saved=annotations.current.get(key);
      if(saved&&!branch.guided)void saved.then(a=>{if(live)setAnnotation(a)}).catch(()=>{});
      return ()=>{live=false;window.clearTimeout(timer)};
    }
    return ()=>{live=false};
  },[branch,runId]);
  useEffect(()=>{
    if(!branch||branch.guided||!branch.index||!runId)return;
    let live=true;
    const uci=branch.positions.slice(1,branch.index+1).map(p=>p.uci!).filter(Boolean);
    const timer=setTimeout(()=>{
      void reviewRequest<BoardLessonData>(runId+"/explore/insights",{
        root_ply:branch.root,moves:uci,board_only:true
      }).then(d=>{if(live)setExploredBoard({key:annotationKey(branch.root,uci),data:d})})
        .catch(e=>{if(live)setExplorationError(e.message)});
    },180);
    return ()=>{live=false;clearTimeout(timer)};
  },[branch,runId]);
  async function explainExploration(){
    if(!branch||!runId||branch.index<1)return;
    const uci=branch.positions.slice(1,branch.index+1).map(p=>p.uci!).filter(Boolean);
    const key=annotationKey(branch.root,uci);
    setExplorationLoading(true);setExplorationError("");
    try{
      if(activeCoachMode!=="llm"){
        const board=await reviewRequest<BoardLessonData>(runId+"/explore/insights",{root_ply:branch.root,moves:uci,board_only:true});
        if(activeAnnotation.current!==key)return;
        if(!board.use_llm){setExploredBoard({key,data:board});return}
      }
      const result=await getAnnotation(branch.root,uci);
      if(activeAnnotation.current===key)setAnnotation(result);
    }catch(e){
      if(activeAnnotation.current===key)setExplorationError((e as Error).message||"Coach could not explain this move.");
    }finally{
      if(activeAnnotation.current===key)setExplorationLoading(false);
    }
  }
  function mainGo(n:number){
    interruptCoach("position");
    cancelAuto();insightRequest.current++;setInsightCue(null);
    requestId.current++;setBusy(false);setBranch(null);
    const at=Math.max(0,Math.min(positions.length-1,n));setIndex(at);setCoachPly(at);setStep(0);setHumanError("");
    returnIndex.current=at;writeTab("review-position:"+gameId,at);setSelected(null);
  }
  function navigate(n:number){
    interruptCoach("position");
    cancelAuto();insightRequest.current++;setInsightCue(null);
    if(branch){setBranch({...branch,index:Math.max(0,Math.min(branch.positions.length-1,n))});setSelected(null)}
    else mainGo(n);
  }
  useEffect(()=>{
    const key=(e:KeyboardEvent)=>{
      const target=e.target as HTMLElement;
      if(["INPUT","SELECT","TEXTAREA"].includes(target.tagName)||target.isContentEditable||
         e.ctrlKey||e.metaKey||e.altKey||e.repeat||document.querySelector('[aria-modal="true"]'))return;
      const shortcut=({n:"next",p:"previous",l:"line",r:"return"} as Record<string,string>)[e.key.toLowerCase()];
      if(shortcut){
        const button=document.querySelector<HTMLButtonElement>(`.review-view .coach-panel [data-review-shortcut="${shortcut}"]:not(:disabled)`)
          ??document.querySelector<HTMLButtonElement>(`.review-view [data-review-shortcut="${shortcut}"]:not(:disabled)`);
        if(button&&button.getClientRects().length){e.preventDefault();e.stopPropagation();button.click();}
        return;
      }
      if(e.key==="ArrowLeft"||e.key==="ArrowRight"){
        e.preventDefault();e.stopPropagation();
        const delta=e.key==="ArrowLeft"?-1:1;
        navigate((branch?branch.index:index)+delta);
      }
    };
    window.addEventListener("keydown",key,true);return ()=>window.removeEventListener("keydown",key,true);
  });
  async function explore(uci:string){
    interruptCoach("position");
    cancelAuto();insightRequest.current++;setInsightCue(null);
    if(!fen||busy||!runId||!moves.length)return;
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
      if(!branch&&whichStep===undefined)returnIndex.current=index;
      line.annotations?.forEach(a=>annotations.current.set(annotationKey(line.root_ply,line.moves.slice(0,a.ply)),Promise.resolve(a)));
      setBranch({root:line.root_ply,positions:result.positions,index:Math.min(upto,result.positions.length-1),id:line.kind==="user"?line.id:undefined,title:line.title,guided:whichStep!==undefined});
      if(whichStep!==undefined)setStep(whichStep);
    }catch(e){setError((e as Error).message)}finally{if(token===requestId.current)setBusy(false)}
  }
  function returnGame(){cancelAuto();setPreviewReset(n=>n+1);insightRequest.current++;setInsightCue(null);setBranch(null);setIndex(returnIndex.current);setSelected(null)}
  async function saveLine(){
    if(!branch||!runId)return;
    const analysisId=runId,root=branch.root;
    const uci=branch.positions.slice(1,branch.index+1).map(p=>p.uci!).filter(Boolean);
    if(!uci.length)return;
    setBusy(true);setError("");
    try{
      // Persist the moves first. Coach generation must never block saving.
      const line=await reviewRequest<StudyLine>(analysisId+"/branches",{
        root_ply:root,moves:uci,title:"My exploration",annotations:[]
      });
      setRun(old=>old?{...old,branches:[...old.branches.filter(b=>b.id!==line.id),line]}:old);
      setBranch(old=>old&&old.root===root&&old.index===branch.index&&old.positions===branch.positions
        ?{...old,id:line.id,title:line.title}:old);

      // Save only explanations already requested; saving never starts a coach call.
      const pending=uci.map((_,i)=>annotations.current.get(annotationKey(root,uci.slice(0,i+1))));
      void Promise.allSettled(pending.filter((p):p is Promise<Annotation>=>!!p)).then(async results=>{
        const saved=results.flatMap(r=>r.status==="fulfilled"?[r.value]:[]);
        if(!saved.length)return;
        const updated=await reviewRequest<StudyLine>(analysisId+"/branches",{
          root_ply:root,moves:uci,title:"My exploration",annotations:saved
        });
        setRun(old=>old&&old.id===analysisId?{...old,branches:old.branches.map(b=>b.id===updated.id?updated:b)}:old);
      }).catch(()=>{/* The move line is already saved; coaching can be retried on reopening. */});
    }catch(e){setError((e as Error).message)}finally{setBusy(false)}
  }
  async function prepareBoardInsights(){
    if(!runId)return;
    setError("");
    try{await reviewRequest(runId+"/board/prepare",{});setRefresh(v=>v+1)}
    catch(e){setError((e as Error).message)}
  }
  async function retryCoach(){
    if(!runId)return;
    setError("");
    try{
      const next=await reviewRequest<ReviewRun>(runId+"/coach/prepare",{});
      setRun(old=>old?{...old,...next,moves:[],branches:[],coaching:{}}:old);
      setRefresh(v=>v+1);
    }catch(e){setError((e as Error).message)}
  }
  async function cancelReview(){
    if(!runId || !window.confirm("Cancel this analysis? All saved analysis, coaching and branches for this game will be deleted."))return;
    try{
      await reviewRequest(String(runId)+"/cancel",{});
      setRun(old=>old?{...old,status:"cancelling"}:old);
      setRefresh(v=>v+1);
    }catch(e){setError((e as Error).message)}
  }
  async function startReview(){
    setError("");
    try{
      const next=await reviewRequest<ReviewRun>("games/"+gameId,{mode,coach_mode:coachMode});
      setRun(old=>old?{...old,...next}:null);setRunId(next.id);setRefresh(v=>v+1);
      setBranch(null);setCoachPly(0);setStep(0);
    }catch(e){setError((e as Error).message)}
  }
  async function goStep(n:number){
    cancelAuto();
    if(n>=steps.length&&runId&&coachPly){
      setHumanLoading(true);setHumanError("");
      try{
        const result=await reviewRequest<{steps:typeof steps;branches:StudyLine[]}>(runId+"/human-steps/"+coachPly,{});
        setRun(old=>old?{...old,coaching:{...old.coaching,[String(coachPly)]:{steps:result.steps,model:lesson?.model??"board-rules"}},branches:[...old.branches.filter(b=>!result.branches.some(x=>x.id===b.id)),...result.branches]}:old);
        const line=result.branches.find(b=>b.id===result.steps[n]?.line_id);
        if(line){setStep(n)}
      }catch(e){setHumanError((e as Error).message)}finally{setHumanLoading(false)}
      return;
    }
    setStep(n);
    // Narration completes before the guided line is played. Manual playback remains available.
  }
  async function playContinuation(line:Continuation,upto:number){
    if(branch){
      const prefix=branch.positions.slice(0,branch.index+1);
      try{
        const result=await post<{positions:Position[]}>("line",{fen:prefix[prefix.length-1].fen,moves:line.uci.slice(0,upto)});
        setBranch({root:branch.root,positions:[...prefix,...result.positions.slice(1)],index:prefix.length-1+upto,title:"Exploration"});
      }catch(e){setError((e as Error).message)}
    }else if(positions[index])void openLine({id:0,root_ply:index,kind:"engine",title:"Engine continuation",moves:line.uci},undefined,upto);
  }
  const counts:{white:Record<string,number>;black:Record<string,number>}={white:{},black:{}};
  moves.forEach(m=>{counts[m.colour][m.label]=(counts[m.colour][m.label]??0)+1});
  const root=branch?.root??index;
  const selectedBranchRoot=branch?branch.root:Math.max(0,index-1);
  const nearby=(run?.branches??[]).filter(b=>b.root_ply===selectedBranchRoot);
  function branchTitle(b:StudyLine){
    const move=moves[b.root_ply];
    if(!move)return b.title;
    return `${move.move_number}${move.colour==="black"?"...":"."} ${b.title.replace(/^\d+\.(?:\.\.)?\s*/,"")}`;
  }
  const score=branch&&branch.index>0
    ? (exploredScore?.fen===fen?exploredScore.score:null)
    : branch?moves[branch.root]?.before_score??moves[branch.root-1]?.after_score
    : index?moves[index-1]?.after_score:moves[0]?.before_score;
  const working=run&&["pending","running","cancelling"].includes(run.status);
  const coachPending=!!coachPly&&!!run?.coach_pending_plies?.includes(coachPly);
  function showLessonFrame(frames:LessonFrame[],forceBranch=false){
    if(!selectedMove)return;
    const root=selectedMove.ply-1;
    returnIndex.current=selectedMove.ply;
    // Only the first, recorded move is the actual game. A guided continuation
    // remains a preview even when its moves happen to match the game.
    const actual=frames.length===1&&frames[0].uci===selectedMove.uci;
    setSelected(null);
    if(actual&&!forceBranch){setBranch(null);setIndex(selectedMove.ply);return;}
    const replay=[positions[root],...frames.map((f,i)=>({...f,ply:i+1}))];
    setBranch({root,positions:replay,index:frames.length,title:"Coach lesson",guided:true});
  }
  const eligible=coachEligible;
  const localBoard=(opponentMove||activeCoachMode!=="llm")&&!!boardReview&&!boardReview.use_llm;
  const coachPanel=eligible&&selectedMove&&(opponentMove||activeCoachMode!=="llm")&&!boardReview&&!(branch&&!branch.guided)
    ? <section className="card coach-panel"><h2><TeacherIcon/> Coach</h2>
        {working?<p className="hint">Board observations are being prepared…</p>:
          <><p className="hint">Board observations were not saved for this review.</p>
            <button onClick={()=>void prepareBoardInsights()}>Prepare board insights</button></>}
      </section>
    : eligible&&selectedMove&&localBoard&&! (branch&&!branch.guided)
    ? <BoardLesson key={String(runId)+":"+coachPly} data={boardReview!} moveClass={selectedMove.label} autoAdvance previewReset={previewReset} atActual={!branch&&index===coachPly}
        memoryKey={"review:"+runId+":"+coachPly} onReturn={()=>{returnIndex.current=coachPly;returnGame()}}
        onFrame={f=>showLessonFrame(f)} onCue={setInsightCue}/>
    : branch&&!branch.guided&&branch.index===0
    ? <section className="card coach-panel"><h2><TeacherIcon/> Coach · Exploration</h2><p className="hint">Play a move to explore its purpose.</p></section>
    : branch&&!branch.guided&&exploredBoard
    ? (exploredBoard.steps.length?<BoardLesson key={fen} data={exploredBoard} memoryKey={"explore:"+runId+":"+fen} title="Coach · Exploration" locked onReturn={returnGame}
        onFrame={()=>{}} onCue={setInsightCue}/>:<section className="card coach-panel"><h2><TeacherIcon/> Coach</h2>
          <p className="hint">This move does not need a coaching insight.</p></section>)
    : branch&&!branch.guided
    ? <section className="card coach-panel">
        <div className="row"><h2><TeacherIcon/> Coach · Exploration</h2></div>
        {annotation?.body
          ? <SavedCoachText key={annotation.uci+":"+branch.index} id={"explore:"+runId+":"+annotation.uci+":"+branch.index+":"+branch.positions[branch.index]?.fen} className="lesson-content" text={annotation.body} complete={!annotation.streaming}/>
          : <p className="hint">{explorationLoading?"Coach is reviewing this move…":"Request an explanation for this move when you need one."}</p>}
        {explorationError&&<p className="error" role="alert">{explorationError}</p>}
        {(!annotation?.body||explorationError)&&<button className="primary compact-explain" disabled={explorationLoading}
          onClick={()=>void explainExploration()}>{explorationLoading?"Explaining…":explorationError?"Retry explanation":"Explain move"}</button>}
        {annotationError&&<p className="hint">Engine details unavailable: {annotationError}</p>}
      </section>
    : eligible&&selectedMove&&coachPending
      ? <section className="card coach-panel"><h2><TeacherIcon/> Coach · {selectedMove.san}</h2>
          <p className="hint" role="status">{run?.status==="coach_failed"?"Coach explanation unavailable. Retry coaching below.":"Coach is thinking…"}</p>
        </section>
    : eligible&&selectedMove&&lesson
      ? <section className="card coach-panel">
          <div className="row"><h2><TeacherIcon/> Coach · {activeStep?.section==="played"?"Played move: "+selectedMove.san:activeStep?.section==="alternative"?"Alternative":selectedMove.san}</h2></div>
          <div className="step-progress"><div style={{width:((step+1)/Math.max(1,steps.length)*100)+"%"}}/></div>
          {!activeStep?.section&&<p className="hint">{steps.some(s=>s.human_rating!==undefined)?`Step ${step+1} of ${steps.length}`:`Step ${step+1} · Engine guidance`} · {lesson.model==="board-rules"?"Preparing coach":"Local coach"}</p>}
          {!activeStep?.section&&<h3>{step===0&&["Tricky","Great","Brilliant"].includes(selectedMove.label)?"Why this move stands out":
            step===1&&["Tricky","Great","Brilliant","Book","Best","Excellent"].includes(selectedMove.label)?"What it creates":
            step===0&&["Book","Best","Excellent"].includes(selectedMove.label)?"Why this move works":
            step===0&&selectedMove.label!=="Blunder"?"What could be better":activeStep?.title?.replace(/ · Maia (\d+)/g," · $1 ELO")}</h3>}
          <SavedCoachText key={String(runId)+":"+selectedMove.ply+":"+step+":"+lesson.model}
              id={String(runId)+":"+selectedMove.ply+":"+step+":"+lesson.model}
              complete={!activeStep?.human_pending}
              className={activeStep?.section?"lesson-content coach-review-paragraph":"lesson-content"}
              text={(activeStep?.human_pending?humanText:activeStep?.body??"").replace(/Maia.s likely reply/g,"The predicted reply").replace(/Maia/g,"the model")}/>
          {activeStep?.human_pending&&!humanText&&<p className="hint">Coach is preparing this explanation…</p>}
          <div className="coach-navigation"><button data-review-shortcut={branch?.guided?"return":"line"} className={activeStep?.section&&activeStep.line_ready?"primary":""} disabled={!branch?.guided&&(!activeStep?.line_id||activeStep.line_ready===false)} onClick={()=>{
            if(branch?.guided){returnGame();return;}
            const line=run?.branches.find(b=>b.id===activeStep?.line_id);if(line)void openLine(line,step);
          }}>{branch?.guided?"Return to game":"Show line on board"}</button>
          <button data-review-shortcut="previous" disabled={!!branch||step===0} onClick={()=>void goStep(step-1)}>Previous</button><span aria-hidden="true">|</span>
          <button data-review-shortcut="next" className="primary" disabled={!!branch||humanLoading||(step>=steps.length-1&&steps.some(s=>s.human_rating!==undefined))}
            onClick={()=>void goStep(step+1)}>{humanLoading?"Loading…":step===steps.length-1&&!steps.some(s=>s.human_rating!==undefined)?"Explore further":"Next"}</button></div>
          {humanError&&<p className="hint">{humanError.includes("Maia")?"Predictions are unavailable right now.":humanError} {activeStep?.human_pending&&<button onClick={()=>setHumanRetry(n=>n+1)}>Retry</button>}</p>}
        </section>
      : selectedMove&&!eligible ? <section className="card coach-panel">
          <h2><TeacherIcon/> Coach</h2>
          <p className="coach-writing-board coach-static-board">
            <span className="coach-writing-window finished"><span className="coach-writing-page">This move is all good.</span></span>
            <span className="coach-pointer-overlay" aria-hidden="true"/>
          </p>
        </section>
      : <section className="card coach-panel"><h2><TeacherIcon/> Coach</h2>
          <p className="hint">{selectedMove?"No corrective lesson for this move.":
            working?"Coaching will be available after analysis.":
            moves.length?"Select a game move for coaching, or play a move to explore from here.":"Analyse the game to see move-by-move coaching."}</p>
        </section>;
  const continuationLines=boardLines;
  return <div className="review-view">
    <div className="heading"><div><div className="eyebrow">LIBRARY / GAME REVIEW</div>
      <h1>{meta?meta.white+" vs "+meta.black:"Game review"}</h1><p>{meta?meta.source+" · "+meta.played_at.slice(0,10):"Loading game…"}</p></div>
      <div className="actions"><button onClick={back}>Back to {target?"coach":"library"}</button></div></div>
    {error&&<div className="error" role="alert">{error}<button onClick={()=>setError("")}>Dismiss</button></div>}
    <div className="workspace">
      {mobileLayout&&coachPanel}
      <section className="board-area">
        <div className="row"><div className="actions"><span className="pill">{branch?"Exploring line":"Actual game"}</span>
          {!branch&&coachPending&&run?.status!=="coach_failed"&&<span className="pill coach-thinking" role="status">Coach is thinking</span>}</div><div className="actions">
          <label className="switch"><input type="checkbox" checked={arrows} onChange={e=>setArrows(e.target.checked)}/>Show lines</label>
          <button className="icon-control" onClick={()=>setFlipped(!flipped)}><Icon name="flip"/> Flip</button>
          <button className="icon-control" aria-label={muted?"Enable sound":"Mute sound"} onClick={()=>{setMuted(!muted);unlockAudio()}}><Icon name={muted?"muted":"sound"}/></button>
        </div></div>
        {fen&&<div className="board-with-eval"><div className="eval-column"><div className="eval-score">{score?evaluation(score.cp,score.mate):"-"}</div>
          <div className={"vertical-eval "+(flipped?"flipped":"")}><div className="white-share" style={{height:(score?.white_probability??.5)*100+"%"}}/></div></div>
          <Board fen={fen} info={info} flipped={flipped} selected={selected} last={current?.uci??null} badge={badge}
            onSelect={select} onMove={move} free={false} insightCue={insightCue}
            arrows={arrows&&!coachSpeaking&&!insightCue?boardLines.map(l=>l.uci[0]).filter(Boolean):[]}/>
        </div>}
        {!!promote.length&&<PromotionDialog moves={promote} fen={fen??""} onChoose={m=>void explore(m)} onCancel={()=>setPromote([])}/>}
        <div className="row bottom"><div className="actions nav">
          <button onClick={()=>navigate(0)}>|‹</button><button onClick={()=>navigate((branch?.index??index)-1)}>‹</button>
          <button onClick={()=>navigate((branch?.index??index)+1)}>›</button>
          <button onClick={()=>navigate(branch?branch.positions.length-1:positions.length-1)}>›|</button></div>
          <span className="muted">{branch?"Line "+branch.index+" / "+(branch.positions.length-1):"Ply "+index+" / "+Math.max(0,positions.length-1)}</span></div>
        {(branch||eligible&&selectedMove)&&<div className="actions branch-actions">
          {branch&&<button data-review-shortcut="return" onClick={returnGame}>Return to actual game</button>}
          <button className="primary" disabled={!branch||!!branch.guided||busy||!!branch.id||branch.index<1}
            onClick={()=>void saveLine()}>{branch?.id?"Line saved":"Save line"}</button></div>}
        {moves.length>0&&<section className="card graph-card"><h2>Evaluation graph</h2><div className="eval-legend"><span><i className="white-key"/> White advantage</span><span><i className="black-key"/> Black advantage</span></div><EvalGraph moves={moves} index={index} go={mainGo}/></section>}
      </section>
      <aside className="panels">
        {fen&&<TablebasePanel fen={fen}/>}
        <section className="card"><div className="row"><h2>Move history</h2></div>
          <p className="hint">Select a move to jump to that position in the game.</p>
          <div className="move-table review-table"><div className="table-head"><span>Move</span><span>White</span><span>Black</span></div>
            {moveRows(positions).map(row=><div className="table-row" key={row.number}><span className="move-number">{row.number}.</span>
              {(["white","black"] as const).map(c=>{
                const ply=row[c],m=ply?moves[ply-1]:undefined;
                return ply?<button key={c} className={"review-history-move "+((branch?.guided?coachPly===ply:!branch&&index===ply)?"active":"")} onClick={()=>mainGo(ply)}>
                  <span className="review-move-san">{positions[ply]?.san}</span> {m&&<span className="review-classification"><small className={quality(m.label)}><MoveSymbol label={m.label}/> {m.label}</small>{m.lines?.[0]?.depth ? <span className="review-depth" title="Stockfish search depth">({m.lines[0].depth})</span> : null}</span>}</button>:<span key={c} className="blank">-</span>;
              })}</div>)}
          </div>
        </section>

        {!mobileLayout&&coachPanel}
        {!coachSpeaking&&<ContinuationLines lines={continuationLines} fen={fen}
          onPlay={(line,upto)=>void playContinuation(line,upto)}/>}
        {selectedMove&&selectedMove.traits?.length>0&&<section className="card"><h2>Move themes</h2>
          <p className="hint">Board features of {selectedMove.san}.</p><div className="theme-pills">{selectedMove.traits.map(t=><span className="pill" key={t}>{t}</span>)}</div></section>}
        {!!moves.length&&<section className="card"><div className="row"><h2>Move classifications</h2>
          </div>
          <p className="hint">Book, Excellent, Best, Great, Brilliant and Tricky earn full credit. Good earns half.</p>
          <table className="classification-table"><thead><tr><th>Class</th>
            {(meta?.colour==="black"?["black","white"]:["white","black"]).map(c=><th key={c}>{c==="white"?"White":"Black"} {meta?.colour===c&&"(You)"}</th>)}
          </tr></thead><tbody>            {[{name:"Standout",labels:["Brilliant","Great","Tricky"]},{name:"Progress",labels:["Best","Excellent","Good","Book"]},{name:"Issues",labels:["Inaccuracy","Mistake","Miss","Blunder"]}].flatMap(group=>group.labels.map((label,i)=><tr key={label}><td><span className={quality(label)}><MoveSymbol label={label}/> {label}</span></td>
            {(meta?.colour==="black"?["black","white"]:["white","black"]).map(c=><td key={c}><button disabled={!counts[c as "white"|"black"][label]} onClick={()=>{
              const found=[...moves.slice(index),...moves.slice(0,index)].find(m=>m.colour===c&&m.label===label);
              if(found)mainGo(found.ply);
            }}>{counts[c as "white"|"black"][label]??0}</button></td>)}
            {i===0&&<td rowSpan={group.labels.length} className="classification-group">{group.name}</td>}
          </tr>))}
            <tr className="classification-accuracy"><th scope="row">Game accuracy</th>
            {(meta?.colour==="black"?["black","white"]:["white","black"]).map(c=><td key={c}>{run?.accuracy?.[c as "white"|"black"]==null?"-":run.accuracy[c as "white"|"black"]!.toFixed(1)+"%"}</td>)}
            <td/></tr>
            {(["opening","middlegame","endgame"] as const).map(phase=><tr className="classification-phase" key={phase}>
              <th scope="row">{phase[0].toUpperCase()+phase.slice(1)} accuracy</th>
              {(meta?.colour==="black"?["black","white"]:["white","black"]).map(c=>{
                const value=run?.phase_accuracy?.[c as "white"|"black"]?.[phase];
                return <td key={c}>{value==null?"-":value.toFixed(1)+"%"}</td>;
              })}<td/></tr>)}
          </tbody></table>
        </section>}
        <section className="card"><div className="row"><h2>Saved branches</h2>
          </div>
          <p className="hint">Saved variations for the selected move. Open one to replay it.</p>
          {nearby.length?nearby.map(b=><button className="branch-link" key={b.id} onClick={()=>void openLine(b)}>{branchTitle(b)} · {b.kind==="user"?"Saved":"Coach"}</button>):<p className="empty">No saved lines at this move.</p>}
          {!!run?.branches.length&&<details><summary>All saved branches ({run.branches.length})</summary>
            {run.branches.map(b=><button className="branch-link" key={b.id} onClick={()=>void openLine(b)}>Ply {b.root_ply} · {b.title}</button>)}</details>}
        </section>
        <section className="card"><div className="row"><h2>{moves.length?"Reanalyse game":"Analyse game"}</h2><span className="pill">Stockfish</span></div>
          <p className="hint">All presets search to at least depth 18. Standard starts at 20 and Deep at 23, with deeper checks for critical positions. Reanalyze to update older reviews.</p>
          {run && run.settings.adaptive !== null && typeof run.settings.adaptive === "object" &&
            <p className="hint">Adaptive rechecks completed · {String((run.settings.adaptive as {refined_positions?:number}).refined_positions ?? 0)} positions</p>}
          <p className="hint">Coach uses board insights for this review.</p>
          <div className="controls"><label>Preset<select value={mode} onChange={e=>setMode(e.target.value)}>
            <option value="quick">Quick</option><option value="standard">Standard</option><option value="deep">Deep</option></select></label>
            <button className="primary" disabled={!!working} onClick={()=>void startReview()}>{working?"Analysing…":moves.length?"Reanalyse":"Analyse game"}</button></div>
          {working&&<div className="coach-preparation" role="status">
            <button disabled={run?.status==="cancelling"} onClick={()=>void cancelReview()}>{run?.status==="cancelling"?"Cancelling…":"Cancel analysis"}</button>
            {run?.settings.phase!=="coaching"&&<p className="hint">Stockfish · {run?.completed??0} / {run?.total??0} plies</p>}
            {run?.settings.phase==="engine"&&<p className="hint">Search depth reached · {String(run.settings.search_depth??0)}</p>}
            <p className="hint">Move classification · {String(run?.settings.moves_classified??0)} / {run?.total??0} plies</p>
            <p className="hint">Board insights · {String(run?.settings.insights_finished??0)} / {String(run?.settings.insights_queued??0)}</p>
            <progress aria-label="Board insights prepared" value={Number(run?.settings.insights_finished??0)}
              max={Math.max(1,Number(run?.settings.insights_queued??0))}/>
            {activeCoachMode!=="board"&&<>
              <p className="hint">Coach inference · {String(run?.settings.coach_inferred??0)} / {String(run?.settings.coach_queued??run?.coach_progress?.total??0)}</p>
              <p className="hint">Coach formatting · {String(run?.settings.coach_finished??run?.coach_progress?.completed??0)} / {String(run?.settings.coach_queued??run?.coach_progress?.total??0)}</p>
            </>}
          </div>}
          {run?.status==="coach_failed"&&<button className="primary" onClick={()=>void retryCoach()}>Retry coaching</button>}
          {!working&&run?.board_insights_outdated&&<button onClick={()=>void prepareBoardInsights()}>
            Refresh board insights
          </button>}
        </section>
      </aside>
    </div>
    {runId&&moves.length>0&&<ReviewChat key={runId} runId={runId} selectedPly={coachPly}
      onLine={(ply,line)=>{cancelAuto();setInsightCue(null);insightRequest.current++;
        void openLine({id:0,root_ply:ply-1,kind:"coach_played",title:line.title,moves:line.moves},0,line.moves.length)}}/>}
  </div>
}

function EvalGraph({moves,index,go}:{moves:ReviewDetail["moves"];index:number;go:(n:number)=>void}){
  const values=[moves[0].before_score,...moves.map(m=>m.after_score)];
  return <LineChart points={values.map((v,i)=>({x:i,y:Math.max(-1000,Math.min(1000,v.numeric)),label:(i===0?"Start":"Ply "+i)+" · "+(v.numeric>0?"White":v.numeric<0?"Black":"Equal")+" "+evaluation(v.cp,v.mate)}))}
    xLabel="Ply" yLabel="Evaluation" formatX={n=>Math.round(n).toString()} formatY={n=>(n>0?"+":"")+(n/100).toFixed(1)}
    split selected={index} onPick={go}/>;
}
