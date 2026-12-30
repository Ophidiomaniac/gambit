"""Shared deterministic wording for board insights and lesson narration."""
import json
import re
from pathlib import Path

_DATA = json.loads(Path(__file__).with_suffix(".json").read_text(encoding="utf-8"))
INSIGHT_TEMPLATES = _DATA["insights"]
NARRATION = _DATA["narration"]


def narrate(kind, variant=0, **values):
    """Cycle variants predictably so adjacent sentences need not repeat."""
    choices = NARRATION[kind]
    return choices[variant % len(choices)].format(**values)


def capture_followups(moves, result=None, offset=0):
    """Render ordered recaptures, preserving every move and its outcome."""
    if not moves:
        return ""
    parts = [narrate("recapture", offset + i, side=side, san=san)
             for i, (side, san) in enumerate(moves)]
    text = ". ".join(parts)
    if result:
        text += ", leaving " + result
    return text + "."

def vary_adjacent_recaptures(parts):
    """Avoid identical recapture wording across adjacent sentences and parts."""
    previous = None
    for part in parts:
        sentences = re.split(r"(?<=\.)\s+", part["text"])
        for i, sentence in enumerate(sentences):
            side = sentence.split(" ", 1)[0]
            match = None
            if side in ("White", "Black"):
                for index, template in enumerate(NARRATION["recapture"]):
                    prefix = template.format(side=side, san="")
                    if sentence.startswith(prefix):
                        match = (index, prefix)
                        break
            if match is None:
                previous = None
                continue
            index, prefix = match
            if index == previous:
                next_index = (index + 1) % len(NARRATION["recapture"])
                sentence = narrate("recapture", next_index, side=side, san="") + sentence[len(prefix):]
                sentences[i] = sentence
                index = next_index
            previous = index
        part["text"] = " ".join(sentences)
