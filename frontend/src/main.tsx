import React, { useEffect, useRef, useState } from "react";
import { createRoot } from "react-dom/client";
import { post, type Position, type BoardInfo, type Game, type Analysis } from "./api";
import { Board } from "./Board";
import "./style.css";

const start:Position={fen:"rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1",ply:0,san:null,uci:null};
const sample='[Event "Study"]\n[White "White"]\n[Black "Black"]\n\n1. e4 e5 2. Nf3 Nc6 3. Bb5 a6 4. Ba4 Nf6 5. O-O Be7 6. Re1 b5 7. Bb3 d6 *';
function score(cp:number|null,mate:number|null) {
  return mate!==null ? (mate<0?"−":"+")+"M"+Math.abs(mate) : cp===null?"—":(cp>0?"+":"")+(cp/100).toFixed(2);
}
function App(){
  const [positions,setPositions]=useState<Position[]>([start]);
  const [original,setOriginal]=useState<Position[]>([start]);
  const [headers,setHeaders]=useState<Record<string,string>>({});
  const [index,setIndex]=useState(0);
  const [info,setInfo]=useState<BoardInfo|null>(null);
  const [selected,setSelected]=useState<string|null>(null);
  const [promote,setPromote]=useState<string[]>([]);
  const [flipped,setFlipped]=useState(false);
  const [analysis,setAnalysis]=useState<Analysis|null>(null);
  const [busy,setBusy]=useState(false);
  const [seconds,setSeconds]=useState(1);
  const [error,setError]=useState("");
  const [dialog,setDialog]=useState<"pgn"|"fen"|null>(null);
  const [input,setInput]=useState("");
  const [loading,setLoading]=useState(false);
  const engine=useRef<AbortController|null>(null);
  const fen=positions[index].fen;

  async function load(kind:"pgn"|"fen",value:string){
    setError("");setLoading(true);
    try {
      const g=await post<Game>("load",{[kind]:value});
      setPositions(g.positions);setOriginal(g.positions);setHeaders(g.headers);
      setIndex(g.positions.length-1);setDialog(null);setSelected(null);setPromote([]);
    } catch(e){setError((e as Error).message)} finally {setLoading(false)}
  }
  useEffect(()=>{void load("pgn",sample)},[]);
  useEffect(()=>{
    const c=new AbortController();
    setInfo(null);setSelected(null);setPromote([]);setAnalysis(null);
    engine.current?.abort();setBusy(false);
    post<BoardInfo>("position",{fen},c.signal).then(setInfo).catch(e=>{if(e.name!=="AbortError")setError(e.message)});
    return ()=>c.abort();
  },[fen]);
  function go(i:number){setIndex(Math.max(0,Math.min(positions.length-1,i)));setError("")}
  useEffect(()=>{
    const handler=(e:KeyboardEvent)=>{
      if(dialog||["INPUT","TEXTAREA","SELECT","BUTTON"].includes((e.target as HTMLElement).tagName))return;
      if(e.key==="ArrowLeft"){e.preventDefault();go(index-1)}
      if(e.key==="ArrowRight"){e.preventDefault();go(index+1)}
    };
    window.addEventListener("keydown",handler);
    return ()=>window.removeEventListener("keydown",handler);
  },[index,positions,dialog]);

  async function play(moves:string[]){
    setError("");
    try {
      const r=await post<{positions:Position[]}>("line",{fen,moves});
      const next=r.positions.slice(1).map((p,i)=>({...p,ply:index+i+1}));
      if(!next.length)return;
      setPositions(old=>[...old.slice(0,index+1),...next]);setIndex(index+next.length);
      setSelected(null);setPromote([]);
    }catch(e){setError((e as Error).message)}
  }
  function select(sq:string){
    if(!info)return;
    const choices=info.legal.filter(m=>m.uci.slice(0,2)===selected&&m.uci.slice(2,4)===sq);
    if(choices.length>1){setPromote(choices.map(m=>m.uci));return}
    if(choices.length===1){void play([choices[0].uci]);return}
    setSelected(info.legal.some(m=>m.uci.slice(0,2)===sq)&&sq!==selected?sq:null);
  }
  async function analyse(){
    const c=new AbortController();engine.current?.abort();engine.current=c;
    setBusy(true);setError("");
    try{
      const r=await post<Analysis>("analyse",{fen,seconds,multipv:3},c.signal);
      if(!c.signal.aborted)setAnalysis(r);
    }catch(e){if((e as Error).name!=="AbortError")setError((e as Error).message)}
    finally{if(!c.signal.aborted)setBusy(false)}
  }
  function open(kind:"pgn"|"fen"){setDialog(kind);setInput(kind==="fen"?fen:sample);setError("")}
  const best=analysis?.lines[0];
  const white=best?(best.mate!==null?(best.mate>0?100:0):100/(1+Math.exp(-(best.cp??0)/250))):50;
  const branched=positions.length!==original.length||positions.some((p,i)=>p.fen!==original[i]?.fen);
  return <div className="shell">
    <header className="topbar"><div className="brand"><span className="brand-icon">♞</span>Gambit</div>
      <span className="divider"/><span className="muted">Analysis workspace</span><span className="local">● Local workspace</span>
    </header>
    <main>
      <div className="heading"><div><div className="eyebrow">STUDY / ANALYSIS</div><h1>Position analysis</h1>
        <p>Review games and explore engine variations.</p></div>
        <div className="actions"><button onClick={()=>open("fen")}>Load FEN</button><button className="primary" onClick={()=>open("pgn")}>Load PGN</button></div>
      </div>
      {error&&<div className="error" role="alert">{error}<button onClick={()=>setError("")}>Dismiss</button></div>}
      <div className="workspace">
        <section className="board-area">
          <div className="row"><span className="pill">{info?.turn==="black"?"Black":"White"} to move</span><button onClick={()=>setFlipped(!flipped)}>Flip board</button></div>
          <Board fen={fen} info={info} flipped={flipped} selected={selected} last={positions[index].uci} onSelect={select}/>
          {promote.length>0&&<div className="actions">Promote to {promote.map(m=><button key={m} onClick={()=>void play([m])}>{m[4].toUpperCase()}</button>)}<button onClick={()=>setPromote([])}>Cancel</button></div>}
          <div className="row bottom"><div className="actions">
            <button disabled={!index} title="First" onClick={()=>go(0)}>|‹</button>
            <button disabled={!index} title="Previous" onClick={()=>go(index-1)}>‹</button>
            <button disabled={index===positions.length-1} title="Next" onClick={()=>go(index+1)}>›</button>
            <button disabled={index===positions.length-1} title="Last" onClick={()=>go(positions.length-1)}>›|</button>
          </div><span className="muted">Ply {index} / {positions.length-1}</span></div>
          <p className="hint">Select a piece and a highlighted square to explore. Use arrow keys to navigate.</p>
        </section>
        <aside className="panels">
          <section className="card"><div className="row"><h2>Engine analysis</h2><span className="pill">Stockfish</span></div>
            <div className="controls"><label>Time per position
              <select value={seconds} onChange={e=>setSeconds(Number(e.target.value))}>
                <option value={0.5}>0.5 seconds</option><option value={1}>1 second</option><option value={3}>3 seconds</option><option value={5}>5 seconds</option>
              </select></label><button className="primary" disabled={busy||!info} onClick={()=>void analyse()}>{busy?"Analysing…":"Analyse position"}</button>
            </div>
            {best?<><div className="evaluation"><strong>{score(best.cp,best.mate)}</strong><span className="muted">White perspective · Depth {best.depth}</span></div>
              <div className="track"><div style={{width:white+"%"}}/></div>
              <div className="lines">{analysis?.lines.map((l,i)=><button className="line" key={i} disabled={!l.uci.length} onClick={()=>void play(l.uci)}>
                <b>{score(l.cp,l.mate)}</b><span>{l.san.slice(0,8).join(" ")}</span> ›</button>)}</div>
              <p className="hint">Select a line to play its continuation.</p></>:<p className="empty">{analysis?"No continuation available.":"Run Stockfish to see evaluations and candidate lines."}</p>}
          </section>
          <section className="card"><div className="row"><h2>Move list</h2>{branched&&<button onClick={()=>{setPositions(original);setIndex(original.length-1)}}>Restore game</button>}</div>
            <p className="hint">{headers.White&&headers.Black?headers.White+" vs "+headers.Black:"Custom position"}</p>
            <div className="moves"><button className={!index?"active":""} onClick={()=>go(0)}>Start</button>
              {positions.slice(1).map((p,i)=>{
                const f=positions[i].fen.split(" ");
                return <button key={i} className={index===i+1?"active":""} onClick={()=>go(i+1)}><small>{f[5]}{f[1]==="w"?".":"…"}</small> {p.san}</button>
              })}
            </div>
          </section>
          <section className="card"><div className="row"><h2>Position FEN</h2></div><code>{fen}</code>
            <button onClick={()=>{void navigator.clipboard.writeText(fen).catch(()=>setError("Clipboard unavailable"))}}>Copy FEN</button>
          </section>
        </aside>
      </div>
    </main>
    {dialog&&<div className="overlay"><section className="dialog" role="dialog" aria-modal="true" aria-label={"Load "+dialog}>
      <div className="row"><h2>Load {dialog.toUpperCase()}</h2><button onClick={()=>{setDialog(null);setError("")}}>Close</button></div>
      <textarea autoFocus value={input} onChange={e=>setInput(e.target.value)} rows={dialog==="pgn"?9:3}/>
      {error&&<p role="alert">{error}</p>}
      <div className="actions"><button onClick={()=>{setDialog(null);setError("")}}>Cancel</button>
        <button className="primary" disabled={loading||!input.trim()} onClick={()=>void load(dialog,input)}>Load position</button></div>
    </section></div>}
  </div>
}
createRoot(document.getElementById("root")!).render(<App/>);
