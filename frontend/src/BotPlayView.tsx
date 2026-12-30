import { PromotionDialog } from "./PromotionDialog";
import React, { useEffect, useState } from "react";
import { Board } from "./Board";
import { post, type BoardInfo, type Position } from "./api";
import { progressRequest } from "./progressApi";
import { moveSound, sound, unlockAudio } from "./study";
import { Icon } from "./Icon";

type BotGame={id:number;colour:"white"|"black";engine:"maia"|"stockfish";rating:number;outcome:"playing"|"win"|"loss"|"draw";positions:Position[]};
type Colour="random"|"white"|"black";
const botThinkTime=()=>2000+Math.random()*3000;
async function waitUntil(start:number,duration:number){
  const remaining=duration-(performance.now()-start);
  if(remaining>0)await new Promise<void>(resolve=>setTimeout(resolve,remaining));
}

async function request<T>(path:string,body?:unknown):Promise<T>{
  const r=await fetch("/api/bots"+path,body===undefined?undefined:{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(body)});
  if(r.status===401)window.dispatchEvent(new Event("gambit-session-expired"));
  const data=await r.json().catch(()=>({}));
  if(!r.ok)throw new Error(typeof data.detail==="string"?data.detail:"Bot request failed");
  return data as T;
}
export function BotPlayView(){
  const [colour,setColour]=useState<Colour>("random"),[engine,setEngine]=useState<"maia"|"stockfish">("maia"),[rating,setRating]=useState(1200);
  const [game,setGame]=useState<BotGame|null>(null),[cursor,setCursor]=useState(0),[info,setInfo]=useState<BoardInfo|null>(null);
  const [selected,setSelected]=useState<string|null>(null),[promotion,setPromotion]=useState<string[]>([]);
  const [busy,setBusy]=useState(false),[loading,setLoading]=useState(true),[error,setError]=useState(""),[confirm,setConfirm]=useState(false);
  const [muted,setMuted]=useState(false);
  const muteRef=React.useRef(false);
  muteRef.current=muted;
  function playMoveSound(before:string,after:Position){
    if(muteRef.current)return;
    const san=after.san??"";
    sound(moveSound(before,after.fen,san.includes("+"),san.includes("#")));
  }
  useEffect(()=>{
    const unlock=()=>unlockAudio();
    window.addEventListener("pointerdown",unlock);window.addEventListener("keydown",unlock);
    return ()=>{window.removeEventListener("pointerdown",unlock);window.removeEventListener("keydown",unlock)};
  },[]);
  const position=game?.positions[cursor],fen=position?.fen;
  useEffect(()=>{
    let live=true;
    Promise.all([request<BotGame[]>("/active"),progressRequest().catch(()=>null)]).then(([g,report])=>{
      if(!live)return;
      if(g.length){setGame(g[0]);setCursor(g[0].positions.length-1)}
      const points=report?.ratings.gambit??[];
      const latest=[...points].sort((a,b)=>Date.parse(b.date)-Date.parse(a.date))[0]?.rating;
      if(latest!=null)setRating(Math.max(600,Math.min(2600,latest)));
    }).catch(e=>{if(live)setError(e.message)}).finally(()=>{if(live)setLoading(false)});
    return ()=>{live=false};
  },[]);
  useEffect(()=>{
    setInfo(null);setSelected(null);setPromotion([]);
    if(!fen)return;
    const c=new AbortController();
    post<BoardInfo>("position",{fen},c.signal).then(setInfo).catch(e=>{if(e.name!=="AbortError")setError(e.message)});
    return ()=>c.abort();
  },[fen]);
  function receive(g:BotGame){setGame(g);setCursor(g.positions.length-1)}
  async function start(){
    setBusy(true);setError("");
    try{
      const startTime=performance.now(), delay=botThinkTime();
      const started=await request<BotGame>("",{colour,engine,rating});
      if(started.positions.length>1)await waitUntil(startTime,delay);
      receive(started);
      if(started.positions.length>1)playMoveSound(started.positions[0].fen,started.positions[1]);
    }
    catch(e){setError((e as Error).message)}finally{setBusy(false)}
  }
  async function play(uci:string){
    if(!game||!fen||busy||game.outcome!=="playing"||cursor!==game.positions.length-1)return;
    const previous=game,ply=game.positions.length-1;
    setBusy(true);setError("");setSelected(null);setPromotion([]);
    try{
      const local=await post<{positions:Position[]}>("line",{fen,moves:[uci]});
      const played={...local.positions[1],ply:ply+1};
      setGame({...game,positions:[...game.positions,played]});setCursor(ply+1);
      playMoveSound(fen,played);
      const startTime=performance.now(), delay=botThinkTime();
      const next=await request<BotGame>("/"+game.id+"/move",{uci,ply});
      const reply=next.positions[ply+2];
      if(reply){
        await waitUntil(startTime,delay);
        playMoveSound(played.fen,reply);
      }
      receive(next);
    }catch(e){
      receive(previous);setError((e as Error).message);
      try{receive(await request<BotGame>("/"+previous.id))}catch{}
    }finally{setBusy(false)}
  }
  function move(from:string,to:string){
    if(!game||game.outcome!=="playing"||cursor!==game.positions.length-1||busy)return;
    const choices=info?.legal.filter(m=>m.uci.slice(0,2)===from&&m.uci.slice(2,4)===to)??[];
    if(choices.length>1)setPromotion(choices.map(m=>m.uci));else if(choices.length)void play(choices[0].uci);
  }
  function select(sq:string){
    if(!game||game.outcome!=="playing"||cursor!==game.positions.length-1||busy)return;
    if(selected&&info?.legal.some(m=>m.uci.slice(0,2)===selected&&m.uci.slice(2,4)===sq)){move(selected,sq);return}
    setSelected(info?.legal.some(m=>m.uci.slice(0,2)===sq)&&selected!==sq?sq:null);
  }
  async function resign(){
    if(!game)return;
    setBusy(true);setError("");
    try{receive(await request<BotGame>("/"+game.id+"/resign",{}));setConfirm(false)}
    catch(e){setError((e as Error).message)}finally{setBusy(false)}
  }
  function navigate(n:number){
    if(!game||busy)return;
    const target=Math.max(0,Math.min(game.positions.length-1,n));
    if(target!==cursor)playMoveSound(game.positions[cursor].fen,game.positions[target]);
    setCursor(target);
  }
  useEffect(()=>{
    function key(e:KeyboardEvent){
      if(!game||["INPUT","SELECT","TEXTAREA"].includes((e.target as HTMLElement).tagName))return;
      if(e.key==="ArrowLeft"||e.key==="ArrowRight"){e.preventDefault();navigate(cursor+(e.key==="ArrowLeft"?-1:1))}
    }
    window.addEventListener("keydown",key);return ()=>window.removeEventListener("keydown",key);
  });
  return <div className="bot-view"><div className="heading"><div><div className="eyebrow">PLAY / BOT</div><h1>Play bot</h1>
    <p>Play a saved game against a local opponent.</p></div></div>
    {error&&<p className="error" role="alert">{error}</p>}
    {loading?<p className="hint">Loading your game…</p>:!game?<section className="bot-setup">
      <div className="bot-setup-head"><div className="bot-setup-icon" aria-hidden="true">♞</div><div><div className="eyebrow">NEW MATCH</div>
        <h2>Set up a game</h2><p>Choose your opponent and playing side.</p></div></div>
      <div className="bot-setup-body">
        <div className="bot-setting"><div className="bot-label">Opponent</div><div className="bot-segments">
          {(["maia","stockfish"] as const).map(e=><button key={e} aria-pressed={engine===e} className={engine===e?"chosen":""} onClick={()=>{setEngine(e);if(e==="stockfish")setRating(Math.max(1320,rating))}}>
            {e==="maia"?"Maia":"Stockfish"}</button>)}</div>
          <p>{engine==="maia"?"Human-style play at your chosen rating.":"Strength-limited engine play."}</p></div>
        <div className="bot-setting"><div className="bot-label"><label htmlFor="bot-rating">Opponent rating</label><strong>{rating}</strong></div>
          <input id="bot-rating" style={{"--range-progress":((rating-(engine==="maia"?600:1320))/(2600-(engine==="maia"?600:1320))*100)+"%"} as React.CSSProperties}
            type="range" min={engine==="maia"?600:1320} max={2600} step={1} value={rating} onChange={e=>setRating(Number(e.target.value))}/>
          <div className="bot-range-labels"><span>{engine==="maia"?600:1320}</span><span>2600</span></div>
          {engine==="maia"&&<p>Target blunder chance · {(15*Math.max(0,Math.min(1,(2500-rating)/1900))).toFixed(1)}% per move</p>}</div>
        <div className="bot-setting"><div className="bot-label">Your colour</div><div className="bot-segments">
          {(["random","white","black"] as const).map(c=><button key={c} aria-pressed={colour===c} className={colour===c?"chosen":""} onClick={()=>setColour(c)}>
            <span aria-hidden="true" className={"colour-mark "+c}>{c==="random"?"◐":c==="white"?"○":"●"}</span>{c[0].toUpperCase()+c.slice(1)}</button>)}</div></div>
      </div>
      <div className="bot-setup-footer"><span>Games are saved to your library.</span>
        <button className="primary" disabled={busy} onClick={()=>void start()}>{busy?"Starting…":"Start game →"}</button></div>
    </section>:<div className="workspace bot-workspace">
      <section className="board-area"><Board fen={fen!} info={info} flipped={game.colour==="black"} selected={selected} last={position?.uci??null}
        onSelect={select} onMove={move} arrows={[]} free={false}/>
        {!!promotion.length&&<PromotionDialog moves={promotion} fen={fen??""} onChoose={m=>void play(m)} onCancel={()=>setPromotion([])}/>}
        <div className="actions practice-board-controls bot-board-controls"><button disabled={busy||cursor===0} onClick={()=>navigate(cursor-1)}>‹</button>
          <button disabled={busy||cursor===game.positions.length-1} onClick={()=>navigate(cursor+1)}>›</button>
          <button className="icon-control" aria-label={muted?"Enable sound":"Mute sound"} title={muted?"Sound off":"Sound on"} onClick={()=>{setMuted(!muted);unlockAudio()}}>
            <Icon name={muted?"muted":"sound"}/></button></div>
      </section>
      <aside className="panels"><section className="card"><h2>{game.engine==="maia"?"Maia":"Stockfish"} · {game.rating}</h2>
        <p className="hint">You play {game.colour}. {busy?"Opponent is thinking…":game.outcome==="playing"?"Game in progress.":"Result saved."}</p>
        {game.outcome!=="playing"&&<p className="bot-result">{game.outcome==="win"?"You won":game.outcome==="loss"?"You lost":"Draw"}</p>}
        {game.outcome==="playing"&&!confirm&&<button onClick={()=>setConfirm(true)}>Resign</button>}
        {confirm&&<div className="bot-confirm"><p>Resign this game?</p><button disabled={busy} onClick={()=>void resign()}>Confirm resign</button> <button onClick={()=>setConfirm(false)}>Cancel</button></div>}
        {game.outcome!=="playing"&&<button className="primary" onClick={()=>{setGame(null);setConfirm(false);setError("")}}>New game</button>}
      </section><section className="card"><h2>Move history</h2><div className="bot-moves">
        {game.positions.slice(1).map((p,i)=><button key={i} className={cursor===i+1?"chosen":""} onClick={()=>navigate(i+1)}>{i%2===0?Math.floor(i/2)+1+". ":""}{p.san}</button>)}
      </div></section></aside>
    </div>}
  </div>
}
