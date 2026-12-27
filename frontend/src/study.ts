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
  try{audio??=new AudioContext();if(audio.state==="suspended")void audio.resume()}catch{/* Audio unavailable */}
}

// Short, damped wooden transients. Captures use a second contact.
function tap(offset:number, pitch:number, volume:number){
  const ctx=audio;
  if(!ctx||ctx.state!=="running")return;
  const t=ctx.currentTime+offset,rate=ctx.sampleRate,len=Math.floor(rate*.035);
  const buffer=ctx.createBuffer(1,len,rate),data=buffer.getChannelData(0);
  for(let i=0;i<len;i++)data[i]=(Math.random()*2-1)*Math.exp(-i/(rate*.006));
  const noise=ctx.createBufferSource(),filter=ctx.createBiquadFilter(),gain=ctx.createGain();
  noise.buffer=buffer;filter.type="bandpass";filter.frequency.value=pitch*1.7;filter.Q.value=.8;
  gain.gain.setValueAtTime(volume,t);gain.gain.exponentialRampToValueAtTime(.001,t+.035);
  noise.connect(filter);filter.connect(gain);gain.connect(ctx.destination);noise.start(t);noise.stop(t+.036);
  for(const ratio of [1,1.91]){
    const osc=ctx.createOscillator(),g=ctx.createGain();
    osc.type="sine";osc.frequency.value=pitch*ratio;
    g.gain.setValueAtTime(.001,t);g.gain.exponentialRampToValueAtTime(volume*(ratio===1?.34:.13),t+.002);
    g.gain.exponentialRampToValueAtTime(.001,t+.045);
    osc.connect(g);g.connect(ctx.destination);osc.start(t);osc.stop(t+.046);
  }
}
function winSound(){
  const ctx=audio;
  if(!ctx||ctx.state!=="running")return;
  const start=ctx.currentTime;
  [523.25,659.25,783.99,1046.5].forEach((frequency,i)=>{
    const t=start+i*.095, osc=ctx.createOscillator(), gain=ctx.createGain();
    osc.type="sine";osc.frequency.value=frequency;
    gain.gain.setValueAtTime(.001,t);
    gain.gain.exponentialRampToValueAtTime(.14,t+.015);
    gain.gain.exponentialRampToValueAtTime(.001,t+.23);
    osc.connect(gain);gain.connect(ctx.destination);osc.start(t);osc.stop(t+.24);
  });
}
export function sound(kind:"move"|"capture"|"check"|"mate"|"win"){
  if(kind==="win"){winSound();return}
  if(kind==="move"){tap(0,720,1.1);return}
  if(kind==="capture"){tap(0,520,1.25);tap(.045,810,.85);return}
  if(kind==="check"){tap(0,850,1.1);tap(.075,1050,.8);return}
  tap(0,780,1.2);tap(.085,620,1);tap(.17,440,.9);
}
export function moveSound(before:string,after:string,check:boolean,checkmate:boolean){
  if(checkmate)return "mate";
  if(check)return "check";
  const a=squares(before),b=squares(after);
  return Object.keys(b).length<Object.keys(a).length?"capture":"move";
}
