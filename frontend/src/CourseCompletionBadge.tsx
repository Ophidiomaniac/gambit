import React from "react";

export function CourseCompletionBadge({complete}:{complete:boolean}){
  if(!complete)return null;
  return <span className="course-completion-badge">
    <svg viewBox="0 0 20 20" aria-hidden="true"><circle cx="10" cy="10" r="8.3"/>
      <path d="m6.3 10 2.5 2.6 5-5.3"/></svg>
    Completed
  </span>;
}
