"""Authored, replayable studies for gambits, traps and middlegame plans."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Example:
    setup: str
    line: str
    explanation: str
    hint: str


@dataclass(frozen=True)
class Lesson:
    id: str
    category: str
    title: str
    idea: str
    caution: str
    examples: tuple[Example, Example]
    theory: str = ""
    track: str = "play"


def ex(setup, line, explanation, hint):
    return Example(setup, line, explanation, hint)


from ml.curriculum.content import CONTENT

LESSONS = tuple(
    Lesson(**{**item, "examples": tuple(Example(**example) for example in item["examples"])})
    for item in CONTENT["concepts"]["lessons"]
)
GAMBIT_THEORY = CONTENT["concepts"]["gambit_theory"]
BY_ID = {lesson.id: lesson for lesson in LESSONS}
CATEGORIES = tuple(CONTENT["concepts"]["categories"])
