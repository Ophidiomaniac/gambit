import test from "node:test";
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import ts from "typescript";

const source = readFileSync(new URL("../src/coachProsody.ts", import.meta.url), "utf8");
const js = ts.transpileModule(source, {compilerOptions: {module: ts.ModuleKind.ESNext}}).outputText;
const {speechIntent, coachProsody} = await import("data:text/javascript;base64," + Buffer.from(js).toString("base64"));

test("uses move context and distinguishes mistakes from mating wins", () => {
  assert.equal(speechIntent("Black has forced mate in two.", {moveClass:"Blunder"}), "concern");
  assert.equal(speechIntent("White has forced mate in two."), "mate");
  assert.equal(speechIntent("A sound sacrifice.", {moveClass:"Brilliant"}), "brilliant");
  assert.equal(speechIntent("The knight forks the rooks."), "tactical");
  assert.equal(speechIntent("What is the plan?"), "question");
  assert.equal(speechIntent("Let's look at the next line."), "transition");
  assert.equal(speechIntent("White played e4."), "neutral");
});
test("expression is bounded, deterministic and can be disabled", () => {
  for (const mood of ["natural", "calm", "animated"]) {
    assert.deepEqual(coachProsody("Checkmate", mood, 0), coachProsody("White played e4.", mood, 0));
    for (const text of ["Checkmate", "A blunder", "A fork", "What now?", "Let's look at this line."]) {
      const p = coachProsody(text, mood, 100);
      assert.ok(p.rate >= .8 && p.rate <= 1 && p.pitch >= .91 && p.pitch <= 1.14 && p.volume >= .95 && p.volume <= 1);
      assert.deepEqual(p, coachProsody(text, mood, 100));
    }
  }
});
