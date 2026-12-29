"""Compatibility views of the shared curriculum catalogue."""
from ml.curriculum.content import CONTENT, frozen

MODULES = frozen(CONTENT["masterclasses"]["self_analysis"]["modules"])
