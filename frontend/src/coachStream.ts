export async function readCoachStream(response: Response, onText: (text: string) => void): Promise<string> {
  if (!response.body) throw new Error("This browser could not open the coach stream.");
  const reader = response.body.getReader(), decoder = new TextDecoder();
  let text = "", pending = "", finished = false;
  function consume(line: string) {
    if (!line.trim()) return;
    const event = JSON.parse(line) as {type: string; text?: string; message?: string};
    if (event.type === "text") { text += event.text ?? ""; onText(text); }
    else if (event.type === "reset") { text = ""; onText(""); }
    else if (event.type === "error") throw new Error(event.message ?? "Coach failed to generate a response.");
    else if (event.type === "done") finished = true;
  }
  try {
    for (;;) {
      const {done, value} = await reader.read();
      pending += decoder.decode(value, {stream: !done});
      let end;
      while ((end = pending.indexOf("\n")) >= 0) { consume(pending.slice(0, end)); pending = pending.slice(end + 1); }
      if (done) break;
    }
    if (pending.trim()) consume(pending);
    if (!finished) throw new Error("Coach connection closed before the response finished. Please try again.");
    return text;
  } finally { reader.releaseLock(); }
}
