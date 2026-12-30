import test from "node:test";
import assert from "node:assert/strict";
import {resolveMateStep} from "../src/matePlans.ts";

globalThis.sessionStorage={getItem:()=>null,setItem:()=>{}};
function step(moves){
  const frames=moves.map((m,i)=>({uci:m,san:m,fen:"8/8/8/8/8/8/8/8 "+(i%2?"b":"w")+" - - 0 1",kind:"move"}));
  const plan={side:"black",distance:moves.length,moves:moves.map(uci=>({uci,san:uci})),frames};
  return {type:"move",text:"Line.",frames:[],parts:[{text:"Line.",squares:[],arrows:[],mate_plan:plan}]};
}
test("matching mating suffixes reuse up to five previous patterns",()=>{
  const initial=resolveMateStep(step(["a1a2","a2a3","a3a4"]),"review:101:1");
  assert.ok(initial.parts[0].mate_plan);
  const suffix=resolveMateStep(step(["a2a3","a3a4"]),"review:101:2");
  assert.match(suffix.text,/previously described/);
  assert.equal(suffix.parts[0].mate_plan,undefined);
  const changed=resolveMateStep(step(["b1b2","a2a3","a3a4"]),"review:101:3");
  assert.match(changed.text,/line starts/);
  assert.ok(changed.parts[0].mate_plan.frames.length);
  const final=resolveMateStep(step(["a3a4"]),"review:101:4");
  assert.ok(final.parts[0].mate_plan);
  const other=resolveMateStep(step(["a2a3","a3a4"]),"review:102:1");
  assert.ok(other.parts[0].mate_plan);
});
