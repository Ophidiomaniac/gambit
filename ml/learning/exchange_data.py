"""Compatibility views of the shared curriculum catalogue."""
from ml.curriculum.content import CONTENT, frozen

MODULES = frozen(CONTENT["masterclasses"]["exchange"]["modules"])
INTRODUCTIONS = frozen(CONTENT["masterclasses"]["exchange"]["introductions"])
