"""Two-stage coaching: evidence-grounded inference followed by presentation."""
import json
import os
import re
import time
import logging
from threading import BoundedSemaphore
from functools import lru_cache
from pathlib import Path

import yaml

from ml.coaching import llm, compact

_format_slots = BoundedSemaphore(max(1, min(24, int(os.environ.get("GAMBIT_FORMAT_WORKERS", "4")))))

PROMPT_FILE = Path(__file__).with_name("coach_prompts.yaml")


@lru_cache(maxsize=1)
def configuration():
    return yaml.safe_load(PROMPT_FILE.read_text(encoding="utf-8"))


def system_prompt(stage, task):
    config = configuration()
    parts = config[stage]
    extra = []
    if task in ("review", "exploration", "opening", "human") and (stage == "format" or task == "review"):
        extra.append("## Chess examples\n" + config["examples"][stage].strip())
    if task in ("review", "exploration") and stage == "inference":
        extra.append("## Position evidence guide\n" + config["review_evidence_guide"].strip())
    return "\n\n".join(
        [parts["role"].strip()] +
        [f"## {name.title()}\n{parts[name].strip()}" for name in
         ("inputs", "method", "rules", "output") if name in parts] +
        [f"## Task: {task}\n{config['tasks'][task][stage].strip()}"] + extra
    )


def sources_for(data):
    """Assign precise source IDs to fields while keeping square lists together."""
    result = {}

    def visit(path, value):
        if isinstance(value, dict) and value:
            for key, item in value.items():
                visit(f"{path}.{key}" if path else str(key), item)
        elif isinstance(value, list) and value and all(isinstance(item, dict) for item in value):
            for index, item in enumerate(value):
                if path.endswith(("legal_opponent_candidates", "events", "mover_motif_candidates",
                                  "motif_candidates", "new_ray_motif_candidates", "attacks", "protects")):
                    result[f"{path}.{index}"] = item
                else:
                    visit(f"{path}.{index}", item)
        else:
            result[path] = value

    visit("", data)
    return result


def parse_object(text):
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end < start:
        raise ValueError("Missing JSON object")
    value = json.loads(text[start:end + 1])
    if not isinstance(value, dict):
        raise ValueError("Expected an object")
    return value


def core_observations(task, data, sources):
    """Keep the played move and first supported reply in the formatter input."""
    if task not in ("review", "exploration"):
        return []
    played = data.get("played") or {}
    refs = ["played.colour", "played.san"]
    if not all(ref in sources for ref in refs):
        return []
    result = [{"inference": f"{played['colour'].title()} played {played['san']}.", "evidence": refs}]
    if task == "review":
        moves = (data.get("hypothetical_reply_from_after") or {}).get("moves", [])
        if moves:
            first = moves[0]
            refs = ["hypothetical_reply_from_after.moves.0.colour",
                    "hypothetical_reply_from_after.moves.0.san"]
            if all(ref in sources for ref in refs):
                result.append({"inference": f"{first['colour'].title()} can reply with {first['san']} in the engine line.",
                               "evidence": refs})
    else:
        reply = data.get("top_response") or {}
        refs = ["top_response.colour", "top_response.san"]
        if all(ref in sources for ref in refs):
            result.append({"inference": f"{reply['colour'].title()} can reply with {reply['san']} in the engine line.",
                           "evidence": refs})
    if task == "review":
        delta = data.get("move_delta") or {}
        for index, motif in enumerate(delta.get("mover_motif_candidates", [])):
            ref = f"move_delta.mover_motif_candidates.{index}"
            attacker = motif.get("attacker") or {}
            targets = motif.get("targets", [])
            if ref in sources and motif.get("kind") == "fork_candidate" and len(targets) >= 2:
                names = " and ".join(f"the {t['piece']} on {t['square']}" for t in targets)
                result.append({"inference": f"{attacker['colour'].title()}'s {attacker['piece']} on {attacker['square']} "
                               f"attacks {names} in a fork.", "evidence": [ref]})
        reply = data.get("hypothetical_reply_from_after") or {}
        events = reply.get("events", [])
        if len(events) >= 2 and events[1].get("capture"):
            first, second = events[:2]
            refs = ["hypothetical_reply_from_after.events.0", "hypothetical_reply_from_after.events.1"]
            if all(ref in sources for ref in refs):
                result.append({"inference": f"In the suggested line, {first['colour'].title()} can play "
                    f"{first['san']}, then {second['colour'].title()} can capture the {second['captured_piece']} "
                    f"on {second['to']} with {second['san']}.", "evidence": refs})
    return result


def position_observations(task, data):
    """Preserve concrete moves and available replies in formatter input."""
    if task == "opening":
        move = data.get("move made now")
        side = data.get("current move made by")
        if not isinstance(move, dict) or not side:
            return []
        items = [{"inference": f"{side.title()} played {move['notation']}.",
                  "evidence": ["move made now", "current move made by"]}]
        replies = data.get("opponent reply") or []
        if replies:
            other = "black" if side == "white" else "white"
            items.append({"inference": f"{other.title()} can reply with {replies[0]['notation']} in the engine line.",
                          "evidence": ["opponent reply"]})
        return items
    if task == "human":
        items = []
        for index, line in enumerate(data.get("lines", [])):
            moves = line.get("moves") or []
            if not moves:
                continue
            first = moves[0]
            statement = f"{first['by'].title()} could play {first['notation']}"
            if len(moves) > 1:
                statement += f", with {moves[1]['by']} able to reply {moves[1]['notation']}"
            items.append({"inference": statement + ".", "evidence": ["lines"], "section": index})
        return items
    return []


def inference_payload(task, data):
    if task == "review" and isinstance(data.get("before"), dict) and isinstance(data.get("played"), dict):
        return {"task": task, "evidence": compact.review_evidence(data)}
    if task == "exploration" and isinstance(data.get("position_before"), dict) and isinstance(data.get("played"), dict):
        return {"task": task, "evidence": compact.exploration_evidence(data)}
    return {"task": task, "evidence": compact.other_evidence(task, data)}


def evidence_sources(task, data):
    return inference_payload(task, data)["evidence"]


def inference_messages(task, data):
    return [
        {"role": "system", "content": system_prompt("inference", task)},
        {"role": "user", "content": json.dumps(inference_payload(task, data), separators=(",", ":"))},
    ]


class InvalidInference(llm.CoachUnavailable):
    """The request succeeded but its evidence output failed validation."""


def _infer_once(task, data, retry=False):
    sources = evidence_sources(task, data)
    messages = inference_messages(task, data)
    if retry:
        messages.append({"role": "user", "content":
            "The previous output failed validation. Return only a complete JSON object with an inferences list. "
            "Each inference must contain a concise inference string and valid evidence source IDs from the input."})
    try:
        offline = task in ("review", "lesson")
        # llama.cpp's reasoning budget is a hint. Some supported chat templates
        # continue private reasoning beyond it, so reserve extra headroom before
        # the required JSON inference can finish.
        tokens = 8192 if task == "lesson" else 1536 if task == "review" else 1024 if offline else 1024
        text, model = llm.complete(messages, max_tokens=tokens,
                                   reasoning_budget=1024 if task == "lesson" else 512 if offline else 256,
                                   visible_limit=30000 if task == "lesson" else 6000,
                                   reasoning_effort="medium")
        items = parse_object(text).get("inferences")
        if not isinstance(items, list) or not 1 <= len(items) <= 100:
            raise ValueError("Invalid inference list")
        checked = []
        for item in items:
            if not isinstance(item, dict):
                raise ValueError("Invalid inference")
            statement, refs = item.get("inference"), item.get("evidence")
            if (not isinstance(statement, str) or not 1 <= len(statement.strip()) <= 600
                or not isinstance(refs, list) or not refs
                or any(not isinstance(ref, str) or ref not in sources for ref in refs)):
                raise ValueError("Inference has invalid evidence references")
            entry = {"inference": statement.strip(), "evidence": refs}
            if isinstance(item.get("section"), int) and item["section"] >= 0:
                entry["section"] = item["section"]
            checked.append(entry)
        section_key = {"lesson": "chapters", "human": "lines"}.get(task)
        if section_key and isinstance(data.get(section_key), list):
            expected = set(range(len(data[section_key])))
            if {item.get("section") for item in checked} != expected:
                raise ValueError("Inference sections are incomplete")
        core = core_observations(task, data, sources_for(data))
        if (task == "review" and isinstance(data.get("before"), dict)) or (
            task == "exploration" and isinstance(data.get("position_before"), dict)):
            def group(ref):
                if ref.startswith("played."):
                    return "move made now" if not ref.endswith("colour") else "current move made by"
                if ref.startswith("top_response"):
                    return "main opponent line"
                if ref.startswith("hypothetical_reply_from_after"):
                    return "main opponent line"
                if ref.startswith("move_delta"):
                    return "move effects"
                return ref
            core = [{**item, "evidence": list(dict.fromkeys(group(ref) for ref in item["evidence"]))}
                    for item in core]
        core += position_observations(task, inference_payload(task, data)["evidence"])
        return core + checked, model
    except (ValueError, TypeError, KeyError) as exc:
        raise InvalidInference("The coach could not produce supported inferences.") from exc


def infer(task, data):
    # Transport failures already have their own bounded retries in llm.complete.
    attempts = llm.MAX_ATTEMPTS if task == "review" else 1
    for attempt in range(attempts):
        try:
            return _infer_once(task, data, retry=attempt > 0)
        except InvalidInference:
            if attempt == attempts - 1:
                raise
            logging.getLogger(__name__).warning("Invalid review inference; retry %s/%s", attempt + 1, attempts - 1)
            time.sleep(min(.5 * 2 ** attempt, 2))


def format_messages(task, inferences):
    return [
        {"role": "system", "content": system_prompt("format", task)},
        {"role": "user", "content": json.dumps({"task": task, "inferences": inferences},
                                               separators=(",", ":"))},
    ]


def present(task, inferences, retry=False):
    messages = format_messages(task, inferences)
    if retry:
        messages.append({"role": "user", "content":
            'The previous format failed validation. Return only valid JSON with non-empty "played" and '
            '"alternative" strings, each containing one to eight short sentences.'})
    with _format_slots:
        return llm.complete(messages, max_tokens=8192 if task == "lesson" else 512 if task == "review" else 256,
                            reasoning_budget=0, reasoning_effort="none",
                            visible_limit=30000 if task == "lesson" else 6000)


def generate(task, data):
    inferences, model = infer(task, data)
    text, _ = present(task, inferences)
    if task in ("exploration", "hint", "opening"):
        text = "".join(short_stream([text], 2 if task == "hint" else 3)).strip()
    return text, model


def short_stream(chunks, limit=3):
    """Limit visible sentences while draining the upstream stream to completion."""
    pending = ""
    count = 0
    for chunk in chunks:
        if chunk is llm.STREAM_RESET:
            pending, count = "", 0
            yield chunk
            continue
        if count >= limit:
            continue
        pending += chunk
        while count < limit:
            boundary = re.search(r"(?<=[.!?])\s+", pending)
            if not boundary:
                break
            yield pending[:boundary.end()]
            pending = pending[boundary.end():]
            count += 1
    if pending.strip() and count < limit:
        yield pending


def stream(task, data):
    inferences, _ = infer(task, data)
    chunks = llm.stream(format_messages(task, inferences), max_tokens=256,
                        reasoning_budget=0, reasoning_effort="none", visible_limit=6000)
    # The formatter prompt keeps live responses concise. Forward deltas as they
    # arrive so the learner sees the same streaming cadence as the model.
    yield from chunks
