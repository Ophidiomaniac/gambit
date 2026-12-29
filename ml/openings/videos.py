"""Optional video playlists from the shared catalogue."""
from ml.curriculum.content import CONTENT

VIDEOS = CONTENT["openings"]["videos"]
BISHOP_PIN_VIDEOS = CONTENT["openings"]["bishop_pin_videos"]


def playlist(lesson_id):
    return [{"title": title, "id": video_id} for title, video_id in VIDEOS.get(lesson_id, [])]
