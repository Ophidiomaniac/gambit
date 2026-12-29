import type { BoardInfo } from "./api";

export type NarrationCue = { squares: string[]; arrow: string | null };

// Only draw an arrow when the move has an unambiguous source in the
// displayed position, or when the text explicitly supplies both squares.
export function narrationCue(text: string, info: BoardInfo | null, last: string | null, fen: string): NarrationCue {
  const squares = new Set<string>();
  for (const m of text.matchAll(/\b[a-h][1-8]\b/g)) squares.add(m[0]);
  let arrow: string | null = null;
  const explicit = /\b(?:from\s+)?([a-h][1-8])\s*(?:to|→|[-\u2013])\s*([a-h][1-8])\b/i.exec(text);
  if (explicit && explicit[1] !== explicit[2]) arrow = explicit[1] + explicit[2];
  const direct = /\b([a-h][1-8])([a-h][1-8])\b/.exec(text);
  if (!arrow && direct && direct[1] !== direct[2]) arrow = direct[1] + direct[2];
  const tokens = [...text.matchAll(/\b(?:O-O-O|O-O|[KQRBN][a-h1-8]{0,2}x?[a-h][1-8](?:=[QRBN])?[+#]?|[a-h]x[a-h][1-8](?:=[QRBN])?[+#]?)\b/g)];
  const mentionsMove = /\b(play(?:s|ed)?|move(?:s|d)?|reply|replies|captures?|castle|then|with)\b/i.test(text);
  for (const token of tokens) {
    const san = token[0];
    const legal = info?.legal.filter(m => m.san.replace(/[+#]$/,"") === san.replace(/[+#]$/,"")) ?? [];
    if (!arrow && legal.length === 1 && mentionsMove) arrow = legal[0].uci;
    const dest = /([a-h][1-8])(?:=[QRBN])?[+#]?$/.exec(san)?.[1];
    if (dest) squares.add(dest);
  }
  if (!arrow && last && mentionsMove && squares.has(last.slice(2,4)) &&
      /\b(?:to|from|moving|plays|played)\b/i.test(text)) arrow = last;
  if (arrow) { squares.add(arrow.slice(0,2)); squares.add(arrow.slice(2,4)); }
  const board: Record<string,string> = {};
  fen.split(" ")[0].split("/").forEach((rank,row)=>{
    let file=0; for(const c of rank) {
      if(/\d/.test(c)) file+=Number(c);
      else board["abcdefgh"[file++]+(8-row)]=c;
    }
  });
  const names: Record<string,string> = {king:"k",queen:"q",rook:"r",bishop:"b",knight:"n",pawn:"p"};
  for (const match of text.matchAll(/\b(white |black )?(king|queen|rook|bishop|knight|pawn)s?\b(?!\s+(?:on\s+)?[a-h][1-8]\b)/gi)) {
    const name=match[2].toLowerCase(), colour=match[1]?.trim().toLowerCase();
    const found=Object.entries(board).filter(([,p])=>p.toLowerCase()===names[name] &&
      (!colour || (p===p.toUpperCase())===(colour==="white")));
    // A single matching piece can be identified safely without guessing.
    if(found.length===1) squares.add(found[0][0]);
  }
  return { squares:[...squares], arrow };
}
