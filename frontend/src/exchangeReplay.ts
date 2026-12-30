import type {InsightCue} from "./Board";

type Arrow=InsightCue["arrows"][number];
const files="abcdefgh";

// Replay only numbered, already validated exchange arrows. These positions
// are visual previews and never replace the actual game position.
export function exchangeFrames(fen:string, arrows:Arrow[], currentMove?:string, text=""){
  const ordered=arrows.filter(a=>/^\d+$/.test(a.label??""))
    .sort((a,b)=>Number(a.label)-Number(b.label));
  if(ordered.length<2||new Set(ordered.map(a=>a.label)).size!==ordered.length)return [];
  const moves=ordered[0].from+ordered[0].to===currentMove?ordered.slice(1):ordered;
  const [placement,turn]=fen.split(" ");
  const board:Record<string,string>={};
  placement.split("/").forEach((rank,row)=>{
    let col=0;
    for(const c of rank){if(/\d/.test(c))col+=Number(c);else board[files[col++]+(8-row)]=c}
  });
  const frames:{fen:string;arrow:Arrow}[]=[];
  let side=turn;
  for(const arrow of moves){
    const piece=board[arrow.from],target=board[arrow.to];
    if(!piece||arrow.from===arrow.to||target&&((piece===piece.toUpperCase())===(target===target.toUpperCase())))return [];
    let placed=piece;
    if(piece.toLowerCase()==="p"&&/[18]$/.test(arrow.to)){
      const promotion=new RegExp(arrow.to+"=([QRBN])").exec(text)?.[1];
      if(!promotion)return [];
      placed=piece==="P"?promotion:promotion.toLowerCase();
    }
    if(piece.toLowerCase()==="p"&&!target&&arrow.from[0]!==arrow.to[0]){
      const captured=arrow.to[0]+arrow.from[1],pawn=board[captured];
      if(pawn!==(piece==="P"?"p":"P"))return [];
      delete board[captured];
    }
    delete board[arrow.from];board[arrow.to]=placed;
    const ranks=[];
    for(let rank=8;rank>=1;rank--){
      let line="",empty=0;
      for(const file of files){
        const p=board[file+rank];
        if(!p)empty++;
        else{if(empty){line+=empty;empty=0}line+=p}
      }
      if(empty)line+=empty;
      ranks.push(line);
    }
    side=side==="w"?"b":"w";
    frames.push({fen:ranks.join("/")+" "+side+" - - 0 1",arrow});
  }
  return frames;
}
