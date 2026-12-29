"""Practice positions from the shared catalogue."""
from ml.curriculum.content import CONTENT
from ml.learning.catalog import Example

EXTRA = {ident: tuple(Example(**example) for example in examples)
         for ident, examples in CONTENT["concepts"]["practice"].items()}
