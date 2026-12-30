export type CoachMood = "natural" | "calm" | "animated";
export type SpeechContext = { tone?: string; markers?: string[]; moveClass?: string; position?: number };

const presets = {
  natural: { rate: 0.88, pitch: 1.00 },
  calm: { rate: 0.84, pitch: 0.96 },
  animated: { rate: 0.93, pitch: 1.04 },
};
const styles = {
  mate: { rate: -0.035, pitch: 0.055, volume: 1 },
  brilliant: { rate: -0.025, pitch: 0.045, volume: 1 },
  concern: { rate: -0.025, pitch: -0.035, volume: 0.97 },
  tactical: { rate: -0.015, pitch: 0.025, volume: 1 },
  good: { rate: 0.008, pitch: 0.018, volume: 1 },
  question: { rate: -0.018, pitch: 0.018, volume: 1 },
  transition: { rate: 0.018, pitch: 0.008, volume: 1 },
  neutral: { rate: 0, pitch: 0, volume: 1 },
};

export function speechIntent(text: string, context: SpeechContext = {}): keyof typeof styles {
  const t = text.toLowerCase();
  const label = context.moveClass?.toLowerCase() ?? "";
  const markers = context.markers ?? [];
  if (["blunder", "mistake", "inaccuracy", "miss"].includes(label) || context.tone === "negative") return "concern";
  if (markers.includes("checkmate") || /\b(checkmate|checkmated|forced mate|mate in)\b|#[!?]?(?:\s|$)/i.test(text)) return "mate";
  if (label === "brilliant" || label === "great" || /\b(brilliant|sound sacrifice)\b/i.test(text)) return "brilliant";
  if (/\b(blunder|mistake|inaccuracy|hanging|loses|lost control|exposed|cannot defend)\b/i.test(text)) return "concern";
  if (text.trim().endsWith("?")) return "question";
  if (markers.some(m => ["fork", "pin", "skewer", "discovered"].includes(m)) ||
      /\b(forks?|pins?|skewers?|check|captures?|recaptures?)\b/i.test(t)) return "tactical";
  if (label === "good" || label === "excellent" || label === "best" || context.tone === "positive") return "good";
  if (/\b(let.s (look|compare|continue)|next (position|example|line)|now consider)\b/i.test(text)) return "transition";
  return "neutral";
}

export function coachProsody(text: string, mood: CoachMood, expression: number, context: SpeechContext = {}) {
  const strength = Math.max(0, Math.min(100, Number.isFinite(expression) ? expression : 0)) / 100;
  const base = presets[mood] ?? presets.natural;
  const style = styles[speechIntent(text, context)];
  // A tiny, repeatable variation keeps neighbouring phrases from sounding identical.
  let hash = 0;
  for (const ch of text) hash = (Math.imul(hash, 31) + ch.charCodeAt(0)) >>> 0;
  const variation = ((hash % 9) - 4) / 4;
  const clamp = (v: number, min: number, max: number) => Math.max(min, Math.min(max, v));
  return {
    rate: clamp(base.rate + strength * (style.rate + variation * 0.006), 0.80, 1.00),
    pitch: clamp(base.pitch + strength * (style.pitch + variation * 0.012), 0.91, 1.14),
    volume: clamp(1 + strength * (style.volume - 1), 0.95, 1),
  };
}
