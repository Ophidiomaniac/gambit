/** Remove section numbering from the coach's spoken and written headings. */
export function lessonTitle(title:string){
  return title.replace(/^\s*\d+\s*[.·):\-]\s*/, "");
}
