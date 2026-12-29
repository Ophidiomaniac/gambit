import { PromotionDialog } from "./PromotionDialog";
import { SavedCoachText } from "./SavedCoachText";
import { useAdvanceShortcut } from "./useAdvanceShortcut";
import React, { useEffect, useRef, useState } from "react";
import { post, type BoardInfo, type EngineLine, type Position } from "./api";
import { Board } from "./Board";
import { PuzzleSuccess } from "./PuzzleSuccess";
import { sound, unlockAudio } from "./study";
import { quality } from "./classifications";
import { coachRequest, coachStreamRequest, tagName } from "./coachApi";
import { TeacherIcon } from "./TeacherIcon";
import { evaluation } from "./reviewApi";
import { ContinuationLines, type Continuation } from "./ContinuationLines";

type Exercise={analysis_id:number;game_id:number;ply:number;fen:string;colour:"white"|"black";tags:string[];players:string;last_uci?:string|null;played_uci?:string;label?:string};
type Result={correct:boolean;explanation:string};
type Comment={body:string;model:string};
function attemptId(){
  return Array.from(crypto.getRandomValues(new Uint8Array(16)),n=>n.toString(16).padStart(2,"0")).join("");
}
export function CoachPractice({tag,close}:{tag?:string;close:()=>void}){
  const [items,setItems]=useState<Exercise[]|null>(null),[index,setIndex]=useState(0);
  const [line,setLine]=useState<Position[]>([]),[cursor,setCursor]=useState(0),[selected,setSelected]=useState<string|null>(null);
  const [info,setInfo]=useState<BoardInfo|null>(null),[result,setResult]=useState<Result|null>(null);
  const [score,setScore]=useState<Pick<EngineLine,"cp"|"mate">|null>(null),[lines,setLines]=useState<EngineLine[]>([]),[showLines,setShowLines]=useState(true);
  const [engineStatus,setEngineStatus]=useState("");
  const [comment,setComment]=useState(""),[commentBusy,setCommentBusy]=useState(false);
  const [error,setError]=useState(""),[busy,setBusy]=useState(false),[promotion,setPromotion]=useState<string[]>([]);
  const attempt=useRef(attemptId()),commentId=useRef(0);
  const item=items?.[index],fen=line[cursor]?.fen??item?.fen;
  useEffect(()=>{
    let live=true;
    coachRequest<Exercise[]>("training"+(tag?"?tag="+encodeURIComponent(tag):"")).then(x=>{if(live)setItems(x)}).catch(e=>{if(live)setError(e.message)});
    return ()=>{live=false};
  },[tag]);
  useEffect(()=>{
    if(!fen)return;
    const c=new AbortController();setInfo(null);setScore(null);setLines([]);setSelected(null);setPromotion([]);
    setEngineStatus(result?.correct?"Stockfish is calculating…":"");
    post<BoardInfo>("position",{fen},c.signal).then(setInfo).catch(e=>{if(e.name!=="AbortError")setError(e.message)});
    async function evaluate(){
      try{
        const data=await post<{lines:EngineLine[]}>("analyse",{fen,seconds:result?.correct ? .4 : .25,multipv:result?.correct?3:1},c.signal);
        if(c.signal.aborted)return;
        setScore(data.lines[0]??null);
        if(result?.correct)setLines(data.lines);
        setEngineStatus("");
      }catch(e){
        if(!c.signal.aborted)setEngineStatus((e as Error).message);
      }
    }
    void evaluate();
    return ()=>c.abort();
  },[fen,result?.correct]);
  function explain(before:string,uci:string,fallback:string,hintOnly=false){
    const token=++commentId.current;setComment("");setCommentBusy(true);
    coachStreamRequest("practice/explain",{fen:before,uci,learner_colour:item?.colour,hint_only:hintOnly},text=>{
      if(token===commentId.current)setComment(text);
    }).then(text=>{
      if(token===commentId.current)setComment(text||"Coach failed to generate a response. Please try again.");
    }).catch((e:Error)=>{if(token===commentId.current)setComment(e.message||"Coach failed to generate a response.")}).finally(()=>{if(token===commentId.current)setCommentBusy(false)});
  }
  async function play(uci:string){
    if(!fen||!item||busy||(result&&!result.correct))return;
    if(!result)unlockAudio();
    setBusy(true);setError("");
    try{
      const next=await post<{positions:Position[]}>("line",{fen,moves:[uci]});
      if(!result){
        const answer=await coachRequest<Result>("training/"+item.analysis_id+"/"+item.ply,{uci,attempt:attempt.current});
        setResult(answer);
        if(answer.correct)sound("win");
        explain(fen,uci,answer.correct?answer.explanation:"",!answer.correct);
      }else explain(fen,uci,"Reviewing this move…");
      const prefix=line.length?line.slice(0,cursor+1):[next.positions[0]];
      setLine([...prefix,next.positions[1]]);setCursor(prefix.length);setSelected(null);setPromotion([]);
    }catch(e){setError((e as Error).message)}finally{setBusy(false)}
  }
  async function playSuggested(lineChoice:Continuation,upto:number){
    if(!fen||!result?.correct||busy)return;
    setBusy(true);setError("");
    try{
      const played=await post<{positions:Position[]}>("line",{fen,moves:lineChoice.uci.slice(0,upto)});
      const prefix=line.length?line.slice(0,cursor+1):[played.positions[0]];
      setLine([...prefix,...played.positions.slice(1)]);setCursor(prefix.length+upto-1);
      const before=played.positions[upto-1].fen;
      explain(before,lineChoice.uci[upto-1],"Reviewing this move…");
    }catch(e){setError((e as Error).message)}finally{setBusy(false)}
  }
  function move(from:string,to:string){
    const choices=info?.legal.filter(m=>m.uci.slice(0,2)===from&&m.uci.slice(2,4)===to)??[];
    if(choices.length>1)setPromotion(choices.map(c=>c.uci));else if(choices.length)void play(choices[0].uci);
  }
  function select(sq:string){
    if(selected&&info?.legal.some(m=>m.uci.slice(0,2)===selected&&m.uci.slice(2,4)===sq)){move(selected,sq);return}
    setSelected(info?.legal.some(m=>m.uci.slice(0,2)===sq)&&selected!==sq?sq:null);
  }
  function retry(){commentId.current++;setLine([]);setCursor(0);setResult(null);setSelected(null);setComment("");setCommentBusy(false);setError("")}
  function next(){setIndex(index+1);retry();attempt.current=attemptId()}
  function navigate(n:number){commentId.current++;setCommentBusy(false);setComment("");setCursor(Math.max(0,Math.min(line.length-1,n)))}
  useEffect(()=>{
    function key(e:KeyboardEvent){
      if(!result||["INPUT","SELECT","TEXTAREA"].includes((e.target as HTMLElement).tagName))return;
      if(e.key==="ArrowLeft"){e.preventDefault();if(!result.correct)retry();else navigate(cursor-1)}
      if(e.key==="ArrowRight"&&result.correct){e.preventDefault();navigate(cursor+1)}
    }
    window.addEventListener("keydown",key);return ()=>window.removeEventListener("keydown",key);
  });
  useAdvanceShortcut(!!result?.correct&&!busy, next);
  const share=score?.mate!=null?(score.mate>0?100:0):score?.cp!=null?50+50*Math.tanh(score.cp/350):50;
  return <section className="coach-practice practice-workspace">
    <div className="row"><h2>Game practice {tag?"· "+tagName(tag):""}</h2><button onClick={close}>Back to coach</button></div>
    {error&&<p className="error" role="alert">{error}</p>}
    {!items&&!error&&<p>Loading positions…</p>}
    {items&&!item&&<p className="empty">{items.length?"Practice complete.":"No unresolved positions to practise here."}</p>}
    {item&&<>
      <div className="step-progress"><div style={{width:((index+(result?.correct?1:0))/(items?.length||1)*100)+"%"}}/></div>
      <p className="hint">{index+1} / {items?.length} · {item.players}</p>
      <div className="workspace">
        <section className="board-area">
          <div className="board-with-eval">
            <div className="eval-column"><div className="eval-score">{score?evaluation(score.cp,score.mate):"-"}</div>
              <div className={"vertical-eval "+(item.colour==="black"?"flipped":"")}><div className="white-share" style={{height:share+"%"}}/></div></div>
            <div className="puzzle-board-wrap"><Board fen={fen!} info={info} flipped={item.colour==="black"} selected={selected}
              last={line[cursor]?.uci??item.last_uci??null} onSelect={select} onMove={move} free={false} warningArrow={!result?.correct&&!line.length?item.played_uci:null} arrows={result?.correct&&showLines?lines.map(l=>l.uci[0]).filter(Boolean):[]}/>
              {result?.correct&&<PuzzleSuccess label="Position solved"/>}</div>
          </div>
        {!!promotion.length&&<PromotionDialog moves={promotion} fen={fen??""} onChoose={m=>void play(m)} onCancel={()=>setPromotion([])}/>}
          <div className="practice-board-controls">
            <div className="actions"><button aria-label={result&&!result.correct?"Back to retry":"Previous explored move"}
              title={result&&!result.correct?"Back to retry":"Previous move"} disabled={busy||(!cursor&&(!result||result.correct))}
              onClick={()=>{if(result&&!result.correct)retry();else navigate(cursor-1)}}>‹</button>
              <button aria-label="Next explored move" title="Next move" disabled={!result?.correct||cursor>=line.length-1||busy}
                onClick={()=>navigate(cursor+1)}>›</button></div>
            <div className="actions">{result&&!result.correct&&<button disabled={busy} onClick={retry}>Retry</button>}
              <button className="primary" disabled={!result?.correct||busy} onClick={next}>Next position</button></div>
          </div>
        </section>
        <aside className="panels"><section className="card coach-panel"><h2><TeacherIcon/> Coach</h2>
          <h3>{result?.correct?"Position solved":result?"Try again":"Your task"}</h3>
          {!result&&<p data-coach-speech className="coach-task-board">
            {item.label&&<><strong className={"chalk-quality "+quality(item.label)}>{item.label}</strong>
              {item.label==="Miss"?" · You missed an opportunity here.":" · Your original move."} The red arrow shows your original move. </>}
            Find the strongest move for {item.colour}. Look for threats and the opponent's best reply.
          </p>}
          {result&&!result.correct&&<p data-coach-speech>Review the explanation, then retry the position.</p>}
          {result?.correct&&!comment&&<p data-coach-speech>You can explore further moves on the board. I'll explain each move you try.</p>}
          {comment&&<SavedCoachText className="lesson-content" text={comment} complete={!commentBusy}/>}
          {commentBusy&&<p className="hint">Coach is reviewing the move…</p>}
          {result?.correct&&<label className="switch"><input type="checkbox" checked={showLines} onChange={e=>setShowLines(e.target.checked)}/>Show lines</label>}
        </section>
        {result?.correct&&showLines&&<>
          {engineStatus&&<p className="hint" role="status">{engineStatus}</p>}
          <ContinuationLines lines={lines} fen={fen!} onPlay={(l,n)=>void playSuggested(l,n)}/>
        </>}</aside>
      </div>
    </>}
  </section>
}
