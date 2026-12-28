import os
import json

import httpx


class CoachUnavailable(Exception):
    pass


def _payload(messages, max_tokens, reasoning_budget, stream=False, reasoning_effort="medium"):
    return {"identifier": "gambit", "model": os.environ.get("LLM_MODEL", "local-model"), "messages": messages,
            "temperature": 0.2, "max_tokens": max_tokens,
            "reasoning_budget_tokens": reasoning_budget,
            "reasoning_effort": reasoning_effort,
            "chat_template_kwargs": {"enable_thinking": reasoning_effort != "none", "reasoning_effort": reasoning_effort},
            "stream": stream}


def _visible(text, limit=1100):
    text = text.strip()
    if len(text) <= limit:
        return text
    clipped = text[:limit].rsplit(" ", 1)[0].rstrip()
    return clipped + "…"


def complete(messages, max_tokens=1024, reasoning_budget=512, timeout=180, visible_limit=1100, reasoning_effort="medium"):
    base = os.environ.get("LLM_BASE_URL", "http://llm-gateway:8000").rstrip("/")
    model = os.environ.get("LLM_MODEL", "local-model")
    try:
        response = httpx.post(base + "/v1/chat/completions",
                              json=_payload(messages, max_tokens, reasoning_budget, reasoning_effort=reasoning_effort),
                              timeout=httpx.Timeout(timeout, connect=5))
        response.raise_for_status()
        choice = response.json()["choices"][0]
        content = choice["message"]["content"]
        if not isinstance(content, str) or not content.strip() or choice.get("finish_reason") == "length":
            raise ValueError("Incomplete response")
        return _visible(content, visible_limit), model
    except (httpx.HTTPError, ValueError, KeyError, IndexError, TypeError) as exc:
        raise CoachUnavailable("The local coaching model could not finish its answer. Try again later.") from exc


def stream(messages, max_tokens=1024, reasoning_budget=512, timeout=180, visible_limit=1100, reasoning_effort="medium"):
    """Yield only user-facing content deltas. Private reasoning stays server-side."""
    base = os.environ.get("LLM_BASE_URL", "http://llm-gateway:8000").rstrip("/")
    sent = 0
    try:
        with httpx.stream("POST", base + "/v1/chat/completions",
                          json=_payload(messages, max_tokens, reasoning_budget, stream=True, reasoning_effort=reasoning_effort),
                          timeout=httpx.Timeout(timeout, connect=5)) as response:
            response.raise_for_status()
            for line in response.iter_lines():
                if not line.startswith("data:"):
                    continue
                raw = line[5:].strip()
                if raw == "[DONE]":
                    break
                packet = json.loads(raw)
                choices = packet.get("choices") or []
                if not choices:
                    continue
                content = choices[0].get("delta", {}).get("content")
                if not isinstance(content, str) or not content:
                    continue
                remain = visible_limit - sent
                if remain <= 0:
                    break
                chunk = content[:remain]
                sent += len(chunk)
                yield chunk
                if len(chunk) < len(content):
                    break
        if not sent:
            raise CoachUnavailable("The local coaching model returned no visible answer.")
    except (httpx.HTTPError, ValueError, KeyError, IndexError, TypeError) as exc:
        raise CoachUnavailable("The local coaching model could not finish its answer. Try again later.") from exc
