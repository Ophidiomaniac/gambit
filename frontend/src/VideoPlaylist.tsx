import { useState } from "react";

export type LessonVideo={title:string;id:string};

export function VideoPlaylist({videos}:{videos:LessonVideo[]}){
  const [active,setActive]=useState(0);
  if(!videos.length)return <p className="hint">No videos are attached to this course yet.</p>;
  const selected=videos[Math.min(active,videos.length-1)];
  return <div className="lesson-video-playlist">
    <div className="lesson-video-player">
      <iframe title={selected.title} src={`https://www.youtube.com/embed/${selected.id}?rel=0&playsinline=1`}
        allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture; web-share"
        referrerPolicy="strict-origin-when-cross-origin" allowFullScreen/>
    </div>
    <div className="lesson-video-now"><strong>{selected.title}</strong>
      <a href={`https://www.youtube.com/watch?v=${selected.id}`} target="_blank" rel="noreferrer">Open in YouTube ↗</a></div>
    <ol className="lesson-video-list" aria-label="Course videos">
      {videos.map((video,index)=><li key={`${video.id}-${index}`}>
        <button type="button" className={index===active?"active":""} onClick={()=>setActive(index)}>
          <span>{String(index+1).padStart(2,"0")}</span><span>{video.title}</span>{index===active&&<i aria-hidden="true">Playing</i>}
        </button>
      </li>)}
    </ol>
    <p className="hint">YouTube controls are available in the player. The browser may use your signed-in YouTube session. Open in YouTube if you need account or Premium-specific controls.</p>
  </div>;
}
