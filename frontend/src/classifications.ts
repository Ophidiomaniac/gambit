export const labels=["Brilliant","Great","Best","Excellent","Good","Book","Tricky","Inaccuracy","Mistake","Miss","Blunder"];
export const symbols:Record<string,string>={Brilliant:"!!",Great:"!",Best:"★",Excellent:"✓✓",Good:"✓",Tricky:"!?",Book:"▣",Inaccuracy:"?!",Mistake:"?",Miss:"×",Blunder:"??"};
export function quality(label:string){return "quality q-"+label.toLowerCase()}
