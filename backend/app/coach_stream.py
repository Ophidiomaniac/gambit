"""JSON-lines events for retryable coach streams."""
import json
from ml.coaching.llm import CoachUnavailable, STREAM_RESET


def events(chunks):
    try:
        for chunk in chunks:
            event = {"type": "reset"} if chunk is STREAM_RESET else {"type": "text", "text": chunk}
            yield json.dumps(event) + "\n"
        yield json.dumps({"type": "done"}) + "\n"
    except CoachUnavailable as exc:
        yield json.dumps({"type": "error", "message": str(exc)}) + "\n"
