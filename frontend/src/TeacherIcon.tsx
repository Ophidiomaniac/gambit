import React from "react";
const teacher = new URL("./assets/teacher.svg", import.meta.url).href;

export function TeacherIcon(){
  return <img className="teacher-icon" src={teacher} alt="" aria-hidden="true"/>;
}
