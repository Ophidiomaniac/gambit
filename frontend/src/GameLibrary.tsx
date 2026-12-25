import React, { useEffect, useState } from "react";
import { reviewRequest } from "./reviewApi";
import { libraryRequest, type Account, type Job, type LibraryGame } from "./libraryApi";

export function GameLibrary({openGame,active}:{openGame:(id:number)=>void;active:boolean}){
  const [accounts,setAccounts]=useState<Account[]>([]),[username,setUsername]=useState("");
  const [job,setJob]=useState<Job|null>(null),[working,setWorking]=useState(false),[error,setError]=useState("");
  const [games,setGames]=useState<LibraryGame[]>([]),[total,setTotal]=useState(0),[offset,setOffset]=useState(0);
  const [account,setAccount]=useState(""),[colour,setColour]=useState(""),[outcome,setOutcome]=useState("");
  const [search,setSearch]=useState(""),[after,setAfter]=useState(""),[before,setBefore]=useState("");
  const [min,setMin]=useState(""),[max,setMax]=useState(""),[revision,setRevision]=useState(0);
  const [loading,setLoading]=useState(false);
  const [source,setSource]=useState(""),[pgn,setPgn]=useState(""),[pgnColour,setPgnColour]=useState("white");
  useEffect(()=>{
    libraryRequest<Account[]>("accounts").then(setAccounts).catch(e=>setError(e.message));
  },[revision]);
  useEffect(()=>{
    const q=new URLSearchParams({offset:String(offset),limit:"30"});
    for(const [k,v] of Object.entries({account_id:account,colour,outcome,search,after,before,min_rating:min,max_rating:max,source}))if(v)q.set(k,v);
    let live=true;const timer=setTimeout(()=>{
      setLoading(true);
      libraryRequest<{games:LibraryGame[];total:number}>("games?"+q).then(r=>{
        if(live){setGames(r.games);setTotal(r.total)}
      }).catch(e=>{if(live)setError(e.message)}).finally(()=>{if(live)setLoading(false)});
    },220);
    return ()=>{live=false;clearTimeout(timer)};
  },[account,colour,outcome,search,after,before,min,max,source,offset,revision,active]);
  useEffect(()=>{
    if(!job||!["pending","running"].includes(job.status))return;
    const timer=setTimeout(()=>{
      libraryRequest<Job>("imports/"+job.id).then(next=>{
        setJob(next);
        if(!["pending","running"].includes(next.status)){setWorking(false);setRevision(r=>r+1)}
      }).catch(e=>{setError(e.message);setWorking(false);setJob(null)});
    },800);
    return ()=>clearTimeout(timer);
  },[job]);
  async function importGames(name:string){
    if(!name.trim()||working)return;
    setWorking(true);setError("");setJob(null);
    try{
      const profile=await libraryRequest<{username:string}>("accounts/lookup/"+encodeURIComponent(name.trim()));
      const next=await libraryRequest<Job>("imports",{username:profile.username});
      setJob(next);setUsername("");setOffset(0);
    }catch(e){setError((e as Error).message);setWorking(false)}
  }
  async function importPgn(){
    setError("");
    try{
      await libraryRequest("games/import-pgn",{pgn,colour:pgnColour});
      setPgn("");setRevision(r=>r+1);setOffset(0);
    }catch(e){setError((e as Error).message)}
  }
  async function openOrAnalyze(g:LibraryGame){
    if(g.analysis_status==="complete"){openGame(g.id);return}
    try{
      await reviewRequest("games/"+g.id,{mode:"standard"});
      setRevision(r=>r+1);openGame(g.id);
    }catch(e){setError((e as Error).message)}
  }
  function filter(set:(v:string)=>void,value:string){set(value);setOffset(0)}
  return <div className="library-view">
    <div className="heading"><div><div className="eyebrow">LIBRARY / CHESS.COM</div><h1>Game library</h1>
      <p>Import and review your public Rapid games.</p></div></div>
    {error&&<div className="error" role="alert">{error}<button onClick={()=>setError("")}>Dismiss</button></div>}
    <section className="card import-card"><h2>Import from Chess.com</h2><p className="hint">Fetch your Rapid games and refresh the archive for new games.</p>
      <form className="import-form" onSubmit={e=>{e.preventDefault();void importGames(username)}}>
        <label>Chess.com username<input value={username} onChange={e=>setUsername(e.target.value)} placeholder="Username" maxLength={64}/></label>
        <button className="primary" disabled={working||!username.trim()}>{working?"Importing…":"Import Rapid games"}</button>
      </form>
      {accounts.length>0&&<div className="account-list">{accounts.map(a=><button key={a.id} disabled={working}
        onClick={()=>void importGames(a.username)}>Refresh {a.username}</button>)}</div>}
      {job&&<div className="job-status" role="status"><b>{job.status}</b> · {job.completed}/{job.total} archives · {job.imported} imported · {job.skipped} skipped
        {job.error&&<p className="error">{job.error}</p>}</div>}
    </section>
    <section className="card import-card"><h2>Import a PGN</h2><p className="hint">Save a game from another source by pasting its PGN.</p>
      <div className="pgn-import"><textarea value={pgn} onChange={e=>setPgn(e.target.value)} placeholder="Paste one game PGN" rows={4}/>
        <label>Your colour <select value={pgnColour} onChange={e=>setPgnColour(e.target.value)}>
          <option value="white">White</option><option value="black">Black</option></select></label>
        <button className="primary" disabled={!pgn.trim()} onClick={()=>void importPgn()}>Save game</button></div>
    </section>
    <section className="card library-card"><div className="row"><h2>Saved games</h2><span className="pill">{total} games</span></div>
      <p className="hint">Filter saved games and open them for analysis or review.</p>
      <div className="filters">
        <label>Search<input placeholder="Player or opening" value={search} onChange={e=>filter(setSearch,e.target.value)}/></label>
        <label>Source<select value={source} onChange={e=>filter(setSource,e.target.value)}><option value="">All</option>
          <option value="chesscom">Chess.com</option><option value="pgn">PGN</option><option value="bot">Gambit bots</option></select></label>
        <label>Account<select value={account} onChange={e=>filter(setAccount,e.target.value)}><option value="">All</option>
          {accounts.map(a=><option key={a.id} value={a.id}>{a.username}</option>)}</select></label>
        <label>Colour<select value={colour} onChange={e=>filter(setColour,e.target.value)}><option value="">Both</option><option value="white">White</option><option value="black">Black</option></select></label>
        <label>Result<select value={outcome} onChange={e=>filter(setOutcome,e.target.value)}><option value="">All</option><option value="win">Win</option><option value="loss">Loss</option><option value="draw">Draw</option></select></label>
        <label>From<input type="date" value={after} onChange={e=>filter(setAfter,e.target.value)}/></label>
        <label>To<input type="date" value={before} onChange={e=>filter(setBefore,e.target.value)}/></label>
        <label>Min rating<input type="number" min="0" value={min} onChange={e=>filter(setMin,e.target.value)}/></label>
        <label>Max rating<input type="number" min="0" value={max} onChange={e=>filter(setMax,e.target.value)}/></label>
      </div>
      <div className="library-table-wrap"><table className="library-table"><thead><tr>
        <th>Date</th><th>You</th><th>Opponent</th><th>Result</th><th>Opening</th><th></th></tr></thead><tbody>
        {games.map(g=><tr key={g.id+":"+(g.account_id??"local")}>
          <td data-label="Date">{g.played_at.slice(0,10)}</td>
          <td data-label="You">{g.colour==="white"?g.white:g.black}<br/><small className="muted">
            {g.source==="chesscom"?(g.colour==="white"?g.white_rating:g.black_rating)??"—":"Gambit unrated"}</small></td>
          <td data-label="Opponent">{g.colour==="white"?g.black:g.white}<br/><small className="muted">
            {g.source==="chesscom"?(g.colour==="white"?g.black_rating:g.white_rating)??0:g.source==="bot"?((g.colour==="white"?g.black_rating:g.white_rating)??0):0}</small></td>
          <td data-label="Result"><span className={"result "+g.outcome}>{g.outcome}</span><br/><small className="muted">{g.colour}</small></td>
          <td data-label="Opening">{g.opening??"—"}<br/><small className="muted">{g.source}</small></td><td data-label="Action"><button disabled={g.analysis_status==="pending"||g.analysis_status==="running"} onClick={()=>void openOrAnalyze(g)}>{g.analysis_status==="complete"?"Review":["pending","running"].includes(g.analysis_status??"")?"Analyzing…":"Analyze"}</button></td>
        </tr>)}
      </tbody></table></div>
      {!games.length&&<p className="empty">{loading?"Loading games…":"No games found. Import a Chess.com account to get started."}</p>}
      <div className="pagination"><button disabled={!offset} onClick={()=>setOffset(Math.max(0,offset-30))}>Previous</button>
        <span className="muted">{total?offset+1:0}–{Math.min(offset+30,total)} of {total}</span>
        <button disabled={offset+30>=total} onClick={()=>setOffset(offset+30)}>Next</button></div>
    </section>
  </div>
}
