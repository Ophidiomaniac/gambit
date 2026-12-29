import os
import json
import logging
import time

import httpx


log = logging.getLogger(__name__)
MAX_ATTEMPTS = 4  # Initial request plus up to three retries.
STREAM_RESET = object()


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


def _complete_once(messages, max_tokens=1024, reasoning_budget=512, timeout=180, visible_limit=1100, reasoning_effort="medium"):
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


def complete(messages, max_tokens=1024, reasoning_budget=512, timeout=180, visible_limit=1100, reasoning_effort="medium"):
    for attempt in range(MAX_ATTEMPTS):
        try:
            return _complete_once(messages, max_tokens, reasoning_budget, timeout, visible_limit, reasoning_effort)
        except CoachUnavailable:
            if attempt == MAX_ATTEMPTS - 1:
                raise
            log.warning("Coach completion failed; retry %s/%s", attempt + 1, MAX_ATTEMPTS - 1)
            time.sleep(min(2 ** attempt * .5, 2))


def _stream_once(messages, max_tokens, reasoning_budget, timeout, visible_limit, reasoning_effort):
    """Drain the upstream response even after the visible limit is reached."""
    base = os.environ.get("LLM_BASE_URL", "http://llm-gateway:8000").rstrip("/")
    sent = 0
    finished = False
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
                    finished = True
                    break
                packet = json.loads(raw)
                choices = packet.get("choices") or []
                if not choices:
                    continue
                choice = choices[0]
                reason = choice.get("finish_reason")
                if reason == "length":
                    raise ValueError("Truncated stream")
                if reason == "stop":
                    finished = True
                content = (choice.get("delta") or {}).get("content")
                if isinstance(content, str) and content and sent < visible_limit:
                    chunk = content[:visible_limit - sent]
                    sent += len(chunk)
                    yield chunk
        if not finished or not sent:
            raise ValueError("Incomplete or empty stream")
    except (httpx.HTTPError, ValueError, KeyError, IndexError, TypeError) as exc:
        raise CoachUnavailable("Coach failed to generate a response. Try again later.") from exc


def stream(messages, max_tokens=1024, reasoning_budget=512, timeout=180, visible_limit=1100, reasoning_effort="medium"):
    """Retry failed streams; reset any partial text before presenting a new attempt."""
    for attempt in range(MAX_ATTEMPTS):
        sent = False
        try:
            for chunk in _stream_once(messages, max_tokens, reasoning_budget, timeout, visible_limit, reasoning_effort):
                sent = True
                yield chunk
            return
        except CoachUnavailable:
            if attempt == MAX_ATTEMPTS - 1:
                raise
            log.warning("Coach stream failed; retry %s/%s", attempt + 1, MAX_ATTEMPTS - 1)
            if sent:
                yield STREAM_RESET
            time.sleep(min(2 ** attempt * .5, 2))
