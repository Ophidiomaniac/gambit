import { squares } from "./Board";
import type { Position } from "./api";

export function editFen(fen:string, changes:Record<string,string>, turn?:string){
  const board=squares(fen);
  for(const [sq,piece] of Object.entries(changes)){if(piece)board[sq]=piece;else delete board[sq]}
  const ranks=[];
  for(let r=8;r>=1;r--){
    let s="",empty=0;
    for(const f of "abcdefgh"){
      const p=board[f+r];
      if(!p)empty++;
      else {if(empty){s+=empty;empty=0}s+=p}
    }
    if(empty)s+=empty;ranks.push(s);
  }
  const fields=fen.split(" ");
  return [ranks.join("/"),turn??fields[1],"-","-","0","1"].join(" ");
}
export function pgnFrom(positions:Position[]){
  const start=positions[0].fen;
  const standard="rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1";
  let out='[Event "Gambit analysis"]\n[Result "*"]\n';
  if(start!==standard)out+='[SetUp "1"]\n[FEN "'+start+'"]\n';
  const moves:string[]=[];
  positions.slice(1).forEach((p,i)=>{
    const fields=positions[i].fen.split(" ");
    if(fields[1]==="w")moves.push(fields[5]+".");
    else if(i===0)moves.push(fields[5]+"...");
    moves.push(p.san??"");
  });
  return out+"\n"+moves.join(" ")+" *";
}
export function moveRows(positions:Position[]){
  const rows:{number:string;white?:number;black?:number}[]=[];
  positions.slice(1).forEach((_,i)=>{
    const f=positions[i].fen.split(" "),number=f[5];
    let row=rows[rows.length-1];
    if(!row||row.number!==number){row={number};rows.push(row)}
    if(f[1]==="w")row.white=i+1;else row.black=i+1;
  });
  return rows;
}

let audio:AudioContext|undefined;
export function unlockAudio(){
  try{audio??=new AudioContext();if(audio.state==="suspended")void audio.resume()}catch{/* Audio may be unavailable */}
}
export function sound(kind:"move"|"capture"|"check"|"mate"){
  if(!audio||audio.state!=="running")return;
  const notes=kind==="mate"?[440,330,220]:kind==="check"?[660,880]:kind==="capture"?[260,170]:[420];
  notes.forEach((freq,i)=>{
    const ctx=audio!,t=ctx.currentTime+i*.065,osc=ctx.createOscillator(),gain=ctx.createGain();
    osc.type="triangle";osc.frequency.setValueAtTime(freq,t);
    gain.gain.setValueAtTime(.0001,t);gain.gain.exponentialRampToValueAtTime(.38,t+.008);
    gain.gain.exponentialRampToValueAtTime(.0001,t+.085);
    osc.connect(gain);gain.connect(ctx.destination);osc.start(t);osc.stop(t+.09);
  });
}
export function moveSound(before:string,after:string,check:boolean,checkmate:boolean){
  if(checkmate)return "mate";
  if(check)return "check";
  const a=squares(before),b=squares(after);
  return Object.keys(b).length<Object.keys(a).length?"capture":"move";
}
