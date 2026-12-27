import React, { useEffect, useState } from "react";

export function AuthGate({children}:{children:React.ReactNode}){
  const [session,setSession]=useState<boolean|null>(null);
  const [sessionError,setSessionError]=useState(""),[checkAttempt,setCheckAttempt]=useState(0);
  const [signup,setSignup]=useState(false),[username,setUsername]=useState(""),[available,setAvailable]=useState(false);
  const [password,setPassword]=useState(""),[error,setError]=useState(""),[busy,setBusy]=useState(false);
  useEffect(()=>{
    const controller=new AbortController();let live=true;
    const timeout=window.setTimeout(()=>controller.abort(),8000);
    fetch("/api/auth/session",{signal:controller.signal}).then(r=>{
      if(!r.ok)throw new Error("Session check failed");
      return r.json();
    }).then(d=>{if(live){setSession(!!d.authenticated);setAvailable(!!d.signup_available);setSignup(!!d.signup_available)}})
      .catch(()=>{if(live)setSessionError("Unable to reach Gambit. Check the connection and retry.")})
      .finally(()=>window.clearTimeout(timeout));
    const expired=()=>{setSession(false);setError("Your session has expired. Please sign in again.")};
    const logout=async()=>{
      await fetch("/api/auth/logout",{method:"POST"}).catch(()=>{});
      setSession(false);setSignup(false);setPassword("");setError("");
    };
    window.addEventListener("gambit-session-expired",expired);
    window.addEventListener("gambit-logout",logout);
    return ()=>{live=false;controller.abort();window.clearTimeout(timeout);window.removeEventListener("gambit-session-expired",expired);window.removeEventListener("gambit-logout",logout)};
  },[checkAttempt]);
  async function login(e:React.FormEvent){
    e.preventDefault();setBusy(true);setError("");
    try{
      const r=await fetch("/api/auth/"+(signup?"signup":"login"),{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({username,password})});
      if(!r.ok){const d=await r.json();throw new Error(d.detail??"Sign in failed")}
      setPassword("");setSession(true);setAvailable(false);setSignup(false);
    }catch(e){setError((e as Error).message)}finally{setBusy(false)}
  }
  if(session===null)return <div className="login-shell">{sessionError?<div className="login-card">
    <p role="alert">{sessionError}</p><button className="primary" onClick={()=>{setSessionError("");setCheckAttempt(n=>n+1)}}>Retry connection</button>
  </div>:"Checking session…"}</div>;
  if(session)return <>{children}</>;
  return <div className="login-shell"><form className="login-card" onSubmit={login}>
    <div className="brand"><span className="brand-icon">♞</span>Gambit</div>
    <h1>{signup?"Create account":"Sign in"}</h1><p className="muted">{signup?"Create the owner account for this Gambit installation.":"Sign in to your local Gambit workspace."}</p>
    <label>Username<input autoFocus autoComplete="username" value={username} onChange={e=>setUsername(e.target.value)} minLength={3} maxLength={32} required/></label>
    <label>Password<input type="password" minLength={10} maxLength={128} autoComplete={signup?"new-password":"current-password"} value={password}
      onChange={e=>setPassword(e.target.value)} required/></label>
    {error&&<p role="alert" className="error">{error}</p>}
    <button className="primary" disabled={busy||!password||!username}>{busy?"Please wait…":signup?"Create account":"Sign in"}</button>
    {available&&<button type="button" onClick={()=>{setSignup(!signup);setError("")}}>{signup?"Use sign in":"Create account"}</button>}
  </form></div>
}
