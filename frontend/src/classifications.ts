export const labels=["Brilliant","Great","Best","Excellent","Good","Book","Inaccuracy","Mistake","Miss","Blunder"];
export const symbols:Record<string,string>={Brilliant:"‼",Great:"!",Best:"★",Excellent:"✓",Good:"●",Book:"▣",Inaccuracy:"?!",Mistake:"?",Miss:"×",Blunder:"??"};
export function quality(label:string){return "quality q-"+label.toLowerCase()}
