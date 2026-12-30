const test=require("node:test");
const assert=require("node:assert/strict");
const fs=require("node:fs");
const vm=require("node:vm");
const ts=require("typescript");

function fixture(){
  let now=0,id=0;
  const timers=new Map(),events=[],utterances=[],storage=new Map();
  const setTimeout=(fn,ms=0)=>{const key=++id;timers.set(key,{fn,at:now+ms});return key};
  const clearTimeout=key=>timers.delete(key);
  function advance(ms){
    const end=now+ms;
    for(;;){
      const next=[...timers].sort((a,b)=>a[1].at-b[1].at)[0];
      if(!next||next[1].at>end)break;
      timers.delete(next[0]);now=next[1].at;next[1].fn();
    }
    now=end;
  }
  class Element{
    constructor(text){this.text=text;this.isConnected=true;this.attrs=new Map()}
    getAttribute(k){return k==="data-coach-source"?this.text:this.attrs.get(k)??null}
    hasAttribute(k){return this.attrs.has(k)}
    setAttribute(k,v){this.attrs.set(k,v)}
    removeAttribute(k){this.attrs.delete(k)}
    closest(){return null}
    getClientRects(){return [1]}
    querySelector(){return null}
  }
  class Event{constructor(type){this.type=type}}
  class CustomEvent extends Event{constructor(type,opts){super(type);this.detail=opts?.detail}}
  const listeners=new Map();
  const win={
    addEventListener(k,f){if(!listeners.has(k))listeners.set(k,new Set());listeners.get(k).add(f)},
    removeEventListener(k,f){listeners.get(k)?.delete(f)},
    dispatchEvent(e){events.push(e);for(const f of listeners.get(e.type)??[])f(e)},
  };
  let current;
  const synth={getVoices:()=>[],addEventListener(){},removeEventListener(){},
    speak(u){current=u;utterances.push(u)},
    cancel(){const u=current;current=null;u?.onerror?.()}};
  win.speechSynthesis=synth;
  class Utterance{constructor(text){this.text=text}}
  win.SpeechSynthesisUtterance=Utterance;
  const elements=[new Element("White develops a knight! It attacks the pawn on e5.")];
  const document={body:{classList:{add(){},remove(){}}},querySelectorAll:()=>elements};
  class Observer{observe(){} disconnect(){}}
  const ctx={exports:{},require:(name)=>name.includes("coachProsody")?
    {coachProsody:()=>({rate:1,pitch:1,volume:1})}:{},window:win,document,Element,
    Node:{TEXT_NODE:3},CustomEvent,Event,SpeechSynthesisUtterance:Utterance,
    MutationObserver:Observer,performance:{now:()=>now},
    Date:{now:()=>now},setTimeout,clearTimeout,
    localStorage:{getItem:k=>storage.get(k)??null,setItem:(k,v)=>storage.set(k,v)}};
  const src=fs.readFileSync("src/CoachVoice.tsx","utf8")+"\nexport {installNarrator};";
  const js=ts.transpileModule(src,{compilerOptions:{module:ts.ModuleKind.CommonJS,jsx:ts.JsxEmit.React}}).outputText;
  vm.runInNewContext(js,ctx);
  const dispose=ctx.exports.installNarrator();
  return {advance,win,events,utterances,elements,storage,dispose};
}
test("speech error does not mark a passage spoken or instantly complete it",()=>{
  const f=fixture();f.advance(1000);
  assert.equal(f.utterances.length,1);
  f.utterances[0].onerror();
  f.advance(1000);
  assert.ok(f.events.some(e=>e.type==="gambit-coach-speech-unavailable"));
  assert.ok(!f.events.some(e=>e.type==="gambit-coach-narration-complete"&&e.detail.spoken));
  assert.equal(f.utterances.length,1);
  assert.equal(f.storage.has("gambit-coach-spoken"),false);
  f.dispose();
});
test("an immediate end is a speech failure, not successful narration",()=>{
  const f=fixture();f.advance(1000);
  f.utterances[0].onstart();f.utterances[0].onend();
  assert.ok(f.events.some(e=>e.type==="gambit-coach-speech-unavailable"));
  assert.ok(!f.events.some(e=>e.type==="gambit-coach-narration-complete"&&e.detail.spoken));
  f.dispose();
});
test("navigation invalidates synchronous cancel callbacks before new speech",()=>{
  const f=fixture();f.advance(1000);
  const old=f.utterances[0];old.onstart();
  f.win.dispatchEvent({type:"gambit-coach-interrupt",detail:{reason:"position",targets:[]}});
  assert.ok(f.events.some(e=>e.type==="gambit-coach-narration-complete"&&e.detail.interrupted));
  assert.ok(!f.events.some(e=>e.type==="gambit-coach-speech-unavailable"));
  f.elements.splice(0,1,{...f.elements[0]});
  f.dispose();
});

test("successful speech completes only after the final utterance",()=>{
  const f=fixture();f.advance(1000);
  f.utterances[0].onstart();f.advance(1000);f.utterances[0].onend();
  assert.ok(!f.events.some(e=>e.type==="gambit-coach-narration-complete"&&e.detail.spoken));
  f.advance(1000);
  assert.equal(f.utterances.length,2);
  f.utterances[1].onstart();f.advance(1000);f.utterances[1].onend();f.advance(1000);
  assert.ok(f.events.some(e=>e.type==="gambit-coach-narration-complete"&&e.detail.spoken));
  f.dispose();
});

test("a replaced passage is not remembered as interrupted and the replacement speaks",()=>{
  const f=fixture();f.advance(1000);
  const old=f.elements[0];f.utterances[0].onstart();
  old.isConnected=false;
  f.elements[0]=new old.constructor(old.text);
  f.win.dispatchEvent({type:"gambit-voice-change"});f.advance(1000);
  assert.equal(f.utterances.length,2);
  assert.equal(f.storage.has("gambit-coach-spoken"),false);
  assert.ok(!f.events.some(e=>e.type==="gambit-coach-narration-complete"&&e.detail.interrupted));
  f.dispose();
});

test("a changed passage on the same element is not marked as read",()=>{
  const f=fixture();f.advance(1000);
  f.utterances[0].onstart();
  f.elements[0].text="Black played cxd4. The pawn captures on d4.";
  f.win.dispatchEvent({type:"gambit-voice-change"});f.advance(1000);
  assert.equal(f.utterances.length,2);
  assert.match(f.utterances[1].text,/Black played/);
  assert.equal(f.storage.has("gambit-coach-spoken"),false);
  f.dispose();
});
