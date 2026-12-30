export type Position = { fen: string; ply: number; san: string | null; uci: string | null; quality?: string; qualityBest?: string };
export type LegalMove = { uci: string; san: string };
export type BoardInfo = { fen: string; turn: "white" | "black"; legal: LegalMove[]; check: boolean; checkmate: boolean; outcome: string | null };
export type EngineLine = { cp: number | null; mate: number | null; depth: number | null; san: string[]; uci: string[] };
export type Analysis = { engine: string | null; lines: EngineLine[] };
export type Game = { positions: Position[]; headers: Record<string, string> };

export async function post<T>(path: string, body: unknown, signal?: AbortSignal): Promise<T> {
  const response = await fetch("/api/chess/" + path, {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body), signal,
  });
  if(response.status===401)window.dispatchEvent(new Event("gambit-session-expired"));
  if (!response.ok) {
    const data = await response.json().catch(() => ({}));
    throw new Error(typeof data.detail === "string" ? data.detail : "Request failed");
  }
  return response.json();
}
