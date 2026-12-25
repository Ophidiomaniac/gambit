import os

import httpx


class CoachUnavailable(Exception):
    pass


def complete(messages, max_tokens=2048, reasoning_budget=1024, timeout=180):
    base = os.environ.get("LLM_BASE_URL", "http://llm-server:8000").rstrip("/")
    model = os.environ.get("LLM_MODEL", "mugiwara-9b")
    try:
        response = httpx.post(base + "/v1/chat/completions", json={
            "model": model, "messages": messages, "temperature": 0.2,
            "max_tokens": max_tokens, "reasoning_budget_tokens": reasoning_budget,
            "chat_template_kwargs": {"enable_thinking": True},
        }, timeout=httpx.Timeout(timeout, connect=5))
        response.raise_for_status()
        choice = response.json()["choices"][0]
        content = choice["message"]["content"]
        if not isinstance(content, str) or not content.strip() or choice.get("finish_reason") == "length":
            raise ValueError("Incomplete response")
        return content.strip(), model
    except (httpx.HTTPError, ValueError, KeyError, IndexError, TypeError) as exc:
        raise CoachUnavailable("The local coaching model could not finish its answer. Try again later.") from exc
