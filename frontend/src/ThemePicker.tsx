import React, { useEffect, useId, useRef, useState } from "react";

type Props = { themes: string[]; value: string; onChange: (value: string) => void; disabled?: boolean };

export function ThemePicker({themes,value,onChange,disabled}:Props){
  const id=useId(),root=useRef<HTMLDivElement>(null),trigger=useRef<HTMLButtonElement>(null);
  const search=useRef<HTMLInputElement>(null),list=useRef<HTMLDivElement>(null);
  const [open,setOpen]=useState(false),[query,setQuery]=useState(""),[active,setActive]=useState(0);
  const options=[{value:"",label:"Mixed themes"},...themes.map(t=>({value:t,label:t}))]
    .filter(t=>t.label.toLowerCase().includes(query.trim().toLowerCase()));
  function close(focus=false){setOpen(false);setQuery("");if(focus)trigger.current?.focus()}
  function choose(i:number){if(options[i]){onChange(options[i].value);close(true)}}
  function show(){
    setQuery("");setActive(Math.max(0,["",...themes].indexOf(value)));setOpen(true);
  }
  useEffect(()=>{
    if(!open)return;
    search.current?.focus();
    function outside(e:PointerEvent){if(!root.current?.contains(e.target as Node))close()}
    document.addEventListener("pointerdown",outside);
    return ()=>document.removeEventListener("pointerdown",outside);
  },[open]);
  useEffect(()=>{
    if(!open||!list.current)return;
    const item=document.getElementById(id+"-option-"+active),box=list.current;
    if(item){if(item.offsetTop<box.scrollTop)box.scrollTop=item.offsetTop;
      else if(item.offsetTop+item.offsetHeight>box.scrollTop+box.clientHeight)
        box.scrollTop=item.offsetTop+item.offsetHeight-box.clientHeight;}
  },[open,active,query,id]);
  return <div className="theme-select" ref={root}>
    <span id={id+"-label"} className="theme-select-label">Practice a theme</span>
    <button ref={trigger} type="button" className="theme-select-trigger" disabled={disabled}
      aria-labelledby={id+"-label "+id+"-value"} aria-haspopup="listbox" aria-expanded={open}
      onClick={()=>open?close():show()}>
      <span id={id+"-value"}>{value||"Mixed themes"}</span><span aria-hidden="true">⌄</span>
    </button>
    {open&&<div className="theme-select-popover" onBlur={e=>{
      if(!e.currentTarget.parentElement?.contains(e.relatedTarget as Node))close();
    }}>
      <input ref={search} role="combobox" aria-label="Search themes" aria-expanded="true"
        aria-controls={id+"-list"} aria-autocomplete="list" aria-activedescendant={options.length?id+"-option-"+active:undefined}
        placeholder="Search themes" value={query} onChange={e=>{setQuery(e.target.value);setActive(0)}}
        onKeyDown={e=>{
          if(e.key==="Escape"){e.preventDefault();close(true)}
          else if(e.key==="ArrowDown"||e.key==="ArrowUp"){
            e.preventDefault();setActive(i=>Math.max(0,Math.min(options.length-1,i+(e.key==="ArrowDown"?1:-1))));
          }else if(e.key==="Enter"){e.preventDefault();choose(active)}
        }}/>
      <div ref={list} id={id+"-list"} role="listbox" aria-label="Puzzle themes" className="theme-select-options">
        {options.map((t,i)=><button type="button" key={t.value} id={id+"-option-"+i} role="option"
          aria-selected={t.value===value} tabIndex={-1} className={i===active?"highlighted":""}
          onMouseEnter={()=>setActive(i)} onMouseDown={e=>e.preventDefault()} onClick={()=>choose(i)}>
          {t.label}{t.value===value&&<span aria-hidden="true">✓</span>}
        </button>)}
        {!options.length&&<p>No themes found</p>}
      </div>
    </div>}
  </div>;
}
