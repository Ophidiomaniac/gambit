import React, { useEffect, useState } from "react";
import { coachRequest } from "./coachApi";

type Status={available:boolean;installed:boolean;checkpoint:boolean};
type HumanMove={uci:string;san:string;games?:number};
type Prediction={moves:HumanMove[];model:string};
type Masters={moves:HumanMove[];games:{id:string;white:string;black:string;year:number|null}[]};
export function HumanContext({fen,explore}:{fen:string;explore:(uci:string)=>void}){
  const [status,setStatus]=useState<Status|null>(null),[self,setSelf]=useState(1500),[opponent,setOpponent]=useState(1500);
  const [prediction,setPrediction]=useState<Prediction|null>(null),[masters,setMasters]=useState<Masters|null>(null);
  const [busy,setBusy]=useState(false),[error,setError]=useState("");
  useEffect(()=>{coachRequest<Status>("maia/status").then(setStatus).catch(()=>setStatus(null))},[]);
  useEffect(()=>{setPrediction(null);setMasters(null);setError("")},[fen,self,opponent]);
  async function load(kind:"maia"|"masters"){
    setBusy(true);setError("");
    try{
      if(kind==="maia")setPrediction(await coachRequest<Prediction>("maia/position",{fen,self_elo:self,opponent_elo:opponent}));
      else setMasters(await coachRequest<Masters>("masters",{fen}));
    }catch(e){setError((e as Error).message)}finally{setBusy(false)}
  }
  return <section className="card human-context"><h2>Human context</h2>
    <p className="hint">Compare likely human choices with the engine. Ratings refer to the side to move and its opponent.</p>
    <div className="actions"><label>Side to move <input type="number" min="600" max="2600" step="50" value={self} onChange={e=>setSelf(Number(e.target.value))}/></label>
      <label>Opponent <input type="number" min="600" max="2600" step="50" value={opponent} onChange={e=>setOpponent(Number(e.target.value))}/></label></div>
    <div className="actions"><button disabled={busy||!status?.available||self<600||self>2600||opponent<600||opponent>2600} onClick={()=>void load("maia")}>Compare Maia moves</button>
      <button disabled={busy} onClick={()=>void load("masters")}>Find master examples</button></div>
    {status&&!status.available&&<p className="hint">Maia requires the optional model setup described in the project guide.</p>}
    {error&&<p className="error" role="alert">{error}</p>}
    {prediction&&<div><h3>Maia suggestions</h3><div className="actions">{prediction.moves.map(m=><button key={m.uci} onClick={()=>explore(m.uci)}>{m.san}</button>)}</div></div>}
    {masters&&<div><h3>Lichess Masters</h3><div className="actions">{masters.moves.map(m=><button key={m.uci} onClick={()=>explore(m.uci)}>{m.san} · {m.games}</button>)}</div>
      {masters.games.map(g=><p key={g.id}><a href={"https://lichess.org/"+g.id} target="_blank" rel="noreferrer">{g.white} vs {g.black} {g.year??""}</a></p>)}</div>}
    <p className="hint">Master lookup sends this position to Lichess when selected.</p>
  </section>
}
