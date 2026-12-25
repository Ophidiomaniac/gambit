import React, { useEffect, useState } from "react";

export function AuthGate({children}:{children:React.ReactNode}){
  const [session,setSession]=useState<boolean|null>(null);
  const [password,setPassword]=useState(""),[error,setError]=useState(""),[busy,setBusy]=useState(false);
  useEffect(()=>{
    fetch("/api/auth/session").then(r=>r.json()).then(d=>setSession(!!d.authenticated))
      .catch(()=>{setSession(false);setError("Unable to reach Gambit.")});
    const expired=()=>{setSession(false);setError("Your session has expired. Please sign in again.")};
    const logout=async()=>{
      await fetch("/api/auth/logout",{method:"POST"}).catch(()=>{});
      setSession(false);setPassword("");setError("");
    };
    window.addEventListener("gambit-session-expired",expired);
    window.addEventListener("gambit-logout",logout);
    return ()=>{window.removeEventListener("gambit-session-expired",expired);window.removeEventListener("gambit-logout",logout)};
  },[]);
  async function login(e:React.FormEvent){
    e.preventDefault();setBusy(true);setError("");
    try{
      const r=await fetch("/api/auth/login",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({password})});
      if(!r.ok){const d=await r.json();throw new Error(d.detail??"Sign in failed")}
      setPassword("");setSession(true);
    }catch(e){setError((e as Error).message)}finally{setBusy(false)}
  }
  if(session===null)return <div className="login-shell">Checking session…</div>;
  if(session)return <>{children}</>;
  return <div className="login-shell"><form className="login-card" onSubmit={login}>
    <div className="brand"><span className="brand-icon">♞</span>Gambit</div>
    <h1>Sign in</h1><p className="muted">Enter your local Gambit password to continue.</p>
    <label>Password<input type="password" autoFocus autoComplete="current-password" value={password}
      onChange={e=>setPassword(e.target.value)} required/></label>
    {error&&<p role="alert" className="error">{error}</p>}
    <button className="primary" disabled={busy||!password}>{busy?"Signing in…":"Sign in"}</button>
  </form></div>
}
