import { CoachModeSelect, readCoachMode, type CoachMode } from "./CoachMode";
import { useTabState } from "./tabState";
import React, { useEffect, useRef, useState } from "react";
import { reviewRequest } from "./reviewApi";
import { libraryRequest, type Account, type Job, type LibraryGame } from "./libraryApi";
import "./library.css";

const pageSize = 30;
const sourceNames: Record<string, string> = {chesscom:"Chess.com", bot:"Gambit bot", pgn:"PGN"};
const resultNames: Record<string, string> = {win:"Win", loss:"Loss", draw:"Draw"};

export function GameLibrary({openGame,active}:{openGame:(id:number)=>void;active:boolean}){
  const [accounts,setAccounts]=useState<Account[]>([]),[username,setUsername]=useState("");
  const [job,setJob]=useState<Job|null>(null),[working,setWorking]=useState(false),[error,setError]=useState("");
  const [games,setGames]=useState<LibraryGame[]>([]),[total,setTotal]=useState(0),[offset,setOffset]=useTabState<number>("library-offset",0);
  const [colour,setColour]=useTabState<string>("library-colour",""),[outcome,setOutcome]=useTabState<string>("library-outcome","");
  const [search,setSearch]=useTabState<string>("library-search",""),[revision,setRevision]=useState(0);
  const [loading,setLoading]=useState(false);
  const [coachMode,setCoachMode]=useState<CoachMode>(readCoachMode);
  const [analysisDepth,setAnalysisDepth]=useState(()=>{
    try{const current=localStorage.getItem("gambit-library-depth-v2");const n=Number(current??localStorage.getItem("gambit-library-depth"));return n>=18&&n<=32&&Number.isInteger(n)&&(current!==null||n!==23)?n:20}
    catch{return 20}
  });
  useEffect(()=>{
    try{localStorage.setItem("gambit-library-depth-v2",String(analysisDepth))}catch{}
  },[analysisDepth]);
  const [source,setSource]=useState(""),[pgn,setPgn]=useState(""),[pgnColour,setPgnColour]=useState("white");
  const listTop=useRef<HTMLDivElement>(null);
  useEffect(()=>{
    libraryRequest<Account[]>("accounts").then(setAccounts).catch(e=>setError(e.message));
  },[revision]);
  useEffect(()=>{
    const q=new URLSearchParams({offset:String(offset),limit:String(pageSize)});
    for(const [k,v] of Object.entries({colour,outcome,search,source}))if(v)q.set(k,v);
    let live=true;
    setLoading(true);
    const timer=setTimeout(()=>{
      libraryRequest<{games:LibraryGame[];total:number}>("games?"+q).then(r=>{
        if(live){setGames(r.games);setTotal(r.total)}
      }).catch(e=>{if(live)setError(e.message)}).finally(()=>{if(live)setLoading(false)});
    },220);
    return ()=>{live=false;clearTimeout(timer)};
  },[colour,outcome,search,source,offset,revision,active]);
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
  useEffect(()=>{
    if(!active||!games.some(g=>["pending","running"].includes(g.analysis_status??"")))return;
    let live=true,timer:ReturnType<typeof setTimeout>;
    async function poll(){
      try{
        const ids=games.map(g=>g.id).join(",");
        const statuses=await reviewRequest<Record<string,{status:string;ready:boolean}>>("statuses?ids="+ids);
        if(!live)return;
        let changed=false,refresh=false;
        const next=games.map(g=>{
          const st=statuses[String(g.id)];
          if(!st||st.status===g.analysis_status&&st.ready===g.analysis_ready)return g;
          changed=true;
          if(st.ready!==g.analysis_ready||st.status==="complete")refresh=true;
          return {...g,analysis_status:st.status,analysis_ready:st.ready};
        });
        if(changed){setGames(next);if(refresh)setRevision(r=>r+1);return}
      }catch{/* Retry on the next poll. */}
      if(live)timer=setTimeout(()=>void poll(),2500);
    }
    timer=setTimeout(()=>void poll(),2500);
    return ()=>{live=false;clearTimeout(timer)};
  },[active,games]);
  async function openOrAnalyze(g:LibraryGame){
    if(g.analysis_status==="complete"||g.analysis_ready||["pending","running"].includes(g.analysis_status??"")){openGame(g.id);return}
    try{
      await reviewRequest("games/"+g.id,{mode:"deep",depth:analysisDepth,coach_mode:coachMode});
      setRevision(r=>r+1);openGame(g.id);
    }catch(e){setError((e as Error).message)}
  }
  function filter(set:(v:string)=>void,value:string){set(value);setOffset(0)}
  function ratingChange(game:LibraryGame){
    const n=game.rating_delta;
    return <span className={n==null?"rating-change unknown":n>0?"rating-change gain":n<0?"rating-change loss":"rating-change"}
      title={game.rating_delta_source??"Rating change unavailable"}>{n==null?"-":n>0?"+"+n:n<0?"-"+Math.abs(n):"0"}</span>;
  }
  function changePage(direction:number,fromBottom:boolean){
    setLoading(true);
    setOffset(offset+direction*pageSize);
    if(fromBottom){
      listTop.current?.focus({preventScroll:true});
      listTop.current?.scrollIntoView({block:"start"});
    }
  }
  function pagination(fromBottom:boolean){
    return <nav className="pagination library-pagination" aria-label={fromBottom?"Saved games pages, bottom":"Saved games pages, top"}>
      <button type="button" disabled={loading||offset===0} onClick={()=>changePage(-1,fromBottom)}>Previous</button>
      <span className="muted" aria-live={fromBottom?"off":"polite"}>{loading?"Loading…":total?(`${offset+1}-${Math.min(offset+games.length,total)} of ${total}`):"0 games"}</span>
      <button type="button" disabled={loading||offset+pageSize>=total} onClick={()=>changePage(1,fromBottom)}>Next</button>
    </nav>
  }
  function gameAction(game:LibraryGame){
    const analyzing=["pending","running"].includes(game.analysis_status??"");
    const reviewed=game.analysis_status==="complete";
    const ready=!!game.analysis_ready&&!reviewed;
    return <button className={"library-game-action "+(reviewed?"is-review":ready?"is-classification-ready":analyzing?"is-analyzing":"is-analyze")}
      onClick={()=>void openOrAnalyze(game)}>
      {reviewed?"Review":ready?"Classification ready":analyzing?"Analyzing…":"Analyze"}
    </button>;
  }
  const entries=games.map(game=>({
    game,
    key:`${game.id}:${game.account_id??"local"}`,
    opponent:game.colour==="white"?game.black:game.white,
    rating:game.source==="pgn"?0:(game.colour==="white"?game.black_rating:game.white_rating)??0,
    date:game.played_at.slice(0,10),
    sourceName:sourceNames[game.source]??game.source,
  }));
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
      <div className="library-analysis-depth">
        <div><label htmlFor="library-depth">Default analysis depth</label>
          <p>Used for new analyses. Higher depths take longer, and critical positions may be checked deeper.</p></div>
        <select id="library-depth" value={analysisDepth} onChange={e=>setAnalysisDepth(Number(e.target.value))}>
          {Array.from({length:15},(_,i)=>i+18).map(d=><option key={d} value={d}>Depth {d}</option>)}
        </select>
      </div>
      <CoachModeSelect value={coachMode} onChange={setCoachMode}/>
      <div className="filters">
        <label>Search<input placeholder="Player or opening" value={search} onChange={e=>filter(setSearch,e.target.value)}/></label>
        <label>Source<select value={source} onChange={e=>filter(setSource,e.target.value)}><option value="">All</option>
          <option value="chesscom">Chess.com</option><option value="pgn">PGN</option><option value="bot">Gambit bots</option></select></label>
        <label>Colour<select value={colour} onChange={e=>filter(setColour,e.target.value)}><option value="">Both</option><option value="white">White</option><option value="black">Black</option></select></label>
        <label>Result<select value={outcome} onChange={e=>filter(setOutcome,e.target.value)}><option value="">All</option><option value="win">Win</option><option value="loss">Loss</option><option value="draw">Draw</option></select></label>
      </div>
      <p className="hint library-sort-note">Newest games first. Rating change uses the recorded change or the previous imported Rapid rating when available.</p>
      <div className="library-list-start" ref={listTop} tabIndex={-1}>{pagination(false)}</div>
      <div aria-busy={loading}>
        {!!entries.length&&<div className="library-table-wrap"><table className="library-table"><thead><tr>
          <th scope="col">Date</th><th scope="col">Opponent</th><th scope="col">Colour</th><th scope="col">Result</th>
          <th scope="col" title="Full moves, including a final unpaired move">Moves</th><th scope="col">Rating Δ</th><th scope="col">Your accuracy</th><th scope="col">Opening</th><th scope="col">Review</th>
        </tr></thead><tbody>
          {entries.map(({game,key,opponent,rating,date,sourceName})=><tr key={key}>
            <td><time dateTime={date}>{date}</time></td>
            <td>{opponent} <small className="muted">({rating})</small></td>
            <td className="game-colour">{game.colour??"-"}</td>
            <td><span className={"result "+game.outcome}>{resultNames[game.outcome]??"-"}</span></td>
            <td>{game.full_moves??"-"}</td><td>{ratingChange(game)}</td><td>{game.accuracy==null?"":game.accuracy.toFixed(1)+"%"}</td>
            <td>{game.opening??"-"}<br/><small className="muted">{sourceName}</small></td>
            <td>{gameAction(game)}</td>
          </tr>)}
        </tbody></table></div>}
        {!!entries.length&&<ul className="mobile-game-list" role="list">
          {entries.map(({game,key,opponent,rating,date,sourceName})=><li className="mobile-game-card" key={key}>
            <div className="mobile-game-heading">
              <div className="mobile-game-opponent">
                <strong>{opponent}</strong>
                <span className="mobile-game-rating" aria-label={`Opponent rating ${rating}`}>{rating}</span>
              </div>
              <span className={"result "+game.outcome}>{resultNames[game.outcome]??"-"}</span>
            </div>
            {game.opening&&<p className="mobile-game-opening" title={game.opening}>{game.opening}</p>}
            <div className={"mobile-game-stats "+(game.accuracy!=null?"has-accuracy":"")}>
              <span><small>Colour</small><b className="game-colour">{game.colour??"-"}</b></span>
              <span><small>Moves</small><b>{game.full_moves??"-"}</b></span>
              <span><small>Rating Δ</small><b>{ratingChange(game)}</b></span>
              {game.accuracy!=null&&<span><small>Your accuracy</small><b>{game.accuracy.toFixed(1)}%</b></span>}
            </div>
            <div className="mobile-game-footer">
              <div className="mobile-game-meta"><span>{sourceName}</span><time dateTime={date}>{date}</time></div>
              {gameAction(game)}
            </div>
          </li>)}
        </ul>}
        {!entries.length&&<p className="empty">{loading?"Loading games…":"No games match these filters."}</p>}
      </div>
      {total>pageSize&&pagination(true)}
    </section>
  </div>
}
