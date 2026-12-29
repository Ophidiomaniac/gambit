import pytest

from ml.coaching import coach_chain, llm, study


def test_review_formatter_retries_invalid_output_without_reinferring(monkeypatch):
    calls = []
    def present(task, inferences, retry=False):
        calls.append((inferences, retry))
        if len(calls) == 1:
            return "not JSON", "model"
        return '{"played":"White played e4.","alternative":"White could play d4."}', "model"
    monkeypatch.setattr(coach_chain, "present", present)
    monkeypatch.setattr(study.time, "sleep", lambda _: None)
    monkeypatch.setattr(study.prompts, "future_wording", lambda line, facts: line)
    monkeypatch.setattr(study, "preserve_review_lines", lambda a, b, facts: (a, b))
    inferences = [{"inference": "White played e4.", "evidence": ["played"]}]
    result = study.format_explanation((inferences, "model", {}))
    assert result == (["White played e4."], ["White could play d4."], "model")
    assert calls == [(inferences, False), (inferences, True)]


def test_formatter_stops_after_three_retries(monkeypatch):
    calls = []
    def present(*args, **kwargs):
        calls.append(1)
        return "{}", "model"
    monkeypatch.setattr(coach_chain, "present", present)
    monkeypatch.setattr(study.time, "sleep", lambda _: None)
    assert study.format_explanation(([], "model", {})) is None
    assert len(calls) == llm.MAX_ATTEMPTS


def test_review_inference_retries_invalid_json(monkeypatch):
    calls = []
    def once(task, data, retry=False):
        calls.append(retry)
        if len(calls) == 1:
            raise coach_chain.InvalidInference("invalid JSON")
        return [{"inference": "White played e4.", "evidence": ["played"]}], "model"
    monkeypatch.setattr(coach_chain, "_infer_once", once)
    monkeypatch.setattr(coach_chain.time, "sleep", lambda _: None)
    assert coach_chain.infer("review", {})[1] == "model"
    assert calls == [False, True]


def test_transport_failure_does_not_repeat_formatter_validation_loop(monkeypatch):
    calls = []
    def present(*args, **kwargs):
        calls.append(1)
        raise llm.CoachUnavailable("transport exhausted")
    monkeypatch.setattr(coach_chain, "present", present)
    assert study.format_explanation(([], "model", {})) is None
    assert len(calls) == 1
