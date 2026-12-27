import json

import pytest

from ml.coaching import coach_chain, llm


def test_sources_are_specific_and_formatter_only_sees_inferences(monkeypatch):
    calls = []
    def complete(messages, **kwargs):
        calls.append((messages, kwargs))
        if kwargs["reasoning_effort"] == "medium":
            source = json.loads(messages[-1]["content"])["evidence"]
            assert source["board"]["white"]["pawn"] == ["e4"]
            return json.dumps({"inferences": [{"inference": "White has a pawn on e4.",
                                               "evidence": ["board"]}]}), "test"
        return "White has a pawn on e4.", "test"
    monkeypatch.setattr(llm, "complete", complete)
    text, _ = coach_chain.generate("exploration", {"board": {"white": {"pawn": ["e4"]}}})
    assert text == "White has a pawn on e4."
    assert calls[0][1]["reasoning_budget"] == 256
    assert calls[0][1]["max_tokens"] == 1024
    assert calls[1][1]["reasoning_budget"] == 0
    assert calls[1][1]["reasoning_effort"] == "none"
    formatted = json.loads(calls[1][0][-1]["content"])
    assert set(formatted) == {"task", "inferences"}


def test_unknown_evidence_is_rejected(monkeypatch):
    monkeypatch.setattr(llm, "complete", lambda *a, **k: (
        '{"inferences":[{"inference":"White wins a queen.","evidence":["invented"]}]}', "test"))
    with pytest.raises(llm.CoachUnavailable):
        coach_chain.infer("review", {"played": "e4"})


def test_stream_formats_without_reasoning(monkeypatch):
    monkeypatch.setattr(coach_chain, "infer", lambda *a: (
        [{"inference": "White develops.", "evidence": ["played"]}], "test"))
    def stream(messages, **kwargs):
        assert kwargs["reasoning_effort"] == "none"
        assert kwargs["reasoning_budget"] == 0
        assert "inferences" in json.loads(messages[-1]["content"])
        return iter(["White ", "develops."])
    monkeypatch.setattr(llm, "stream", stream)
    assert "".join(coach_chain.stream("exploration", {"played": "Nf3"})) == "White develops."


def test_live_feedback_stops_after_three_sentences():
    chunks = iter(["White moves. Bl", "ack replies. The file opens. ", "Another idea."])
    assert "".join(coach_chain.short_stream(chunks)).strip() == (
        "White moves. Black replies. The file opens."
    )
