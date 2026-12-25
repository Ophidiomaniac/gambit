import os

import httpx


class CoachUnavailable(Exception):
    pass


def complete(messages):
    base = os.environ.get("LLM_BASE_URL", "http://llm-server:8000").rstrip("/")
    model = os.environ.get("LLM_MODEL", "mugiwara-9b")
    try:
        response = httpx.post(base + "/v1/chat/completions", json={
            "model": model, "messages": messages, "temperature": 0.2,
            "max_tokens": 450, "chat_template_kwargs": {"enable_thinking": False},
        }, timeout=httpx.Timeout(120, connect=5))
        response.raise_for_status()
        content = response.json()["choices"][0]["message"]["content"]
        if not isinstance(content, str) or not content.strip():
            raise ValueError("Empty response")
        return content.strip(), model
    except (httpx.HTTPError, ValueError, KeyError, IndexError, TypeError) as exc:
        raise CoachUnavailable("The local coaching model is unavailable. Try again later.") from exc
