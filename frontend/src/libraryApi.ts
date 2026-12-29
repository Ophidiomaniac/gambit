export type Account={id:number;username:string;last_import_at:string|null};
export type LibraryGame={id:number;analysis_status:string|null;analysis_ready?:boolean;account_id:number|null;username:string|null;source:string;played_at:string;white:string;black:string;
  white_rating:number|null;black_rating:number|null;colour:string;outcome:string;opening:string|null;rated:boolean;time_control:string;url:string|null;
  full_moves:number|null;accuracy:number|null;rating_delta:number|null;rating_delta_source:string|null};
export type Job={id:number;status:string;total:number;completed:number;imported:number;skipped:number;error:string|null};

export async function libraryRequest<T>(path:string,body?:unknown):Promise<T>{
  const response=await fetch("/api/library/"+path,body===undefined?undefined:{
    method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(body)
  });
  if(response.status===401)window.dispatchEvent(new Event("gambit-session-expired"));
  const data=await response.json();
  if(!response.ok)throw new Error(typeof data.detail==="string"?data.detail:"Library request failed");
  return data as T;
}
export function recordAnalysis(){
  if(sessionStorage.getItem("gambit-analysis-recorded"))return;
  const bytes=new Uint8Array(16);crypto.getRandomValues(bytes);
  const hex=Array.from(bytes,b=>b.toString(16).padStart(2,"0")).join("");
  const id=[hex.slice(0,8),hex.slice(8,12),hex.slice(12,16),hex.slice(16,20),hex.slice(20)].join("-");
  sessionStorage.setItem("gambit-analysis-recorded","pending");
  void libraryRequest("activity",{kind:"analysis",session_id:id}).then(()=>sessionStorage.setItem("gambit-analysis-recorded","yes"))
    .catch(()=>sessionStorage.removeItem("gambit-analysis-recorded"));
}
