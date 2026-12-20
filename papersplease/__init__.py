"""PapersPlease: an agent-native literature crawler.

The pipeline is deliberately opinionated: search widely, read what you found,
*then* decide whether each paper is actually about the thing the user asked for
before handing back a link. Scope screening is the point of the tool, not a
decoration -- a paper about "muscle" is not a paper about "muscle strength in
older adults".
"""

from __future__ import annotations

import importlib

__version__ = "0.7.0"

__all__ = [
    "Facet",
    "Paper",
    "ScopeSpec",
    "Verdict",
    "__version__",
    "find",
    "read_one",
    "screen_only",
]

# Imported on first use so `papersplease --help` and `import papersplease.ui`
# do not pull in the pipeline (urllib, http.client, ...).
_LAZY = {
    "Facet": (".models", "Facet"),
    "Paper": (".models", "Paper"),
    "ScopeSpec": (".models", "ScopeSpec"),
    "Verdict": (".models", "Verdict"),
    "find": (".pipeline", "find"),
    "read_one": (".pipeline", "read_one"),
    "screen_only": (".pipeline", "screen_only"),
}


def __getattr__(name: str):
    target = _LAZY.get(name)
    if target is None:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    module_name, attr = target
    value = getattr(importlib.import_module(module_name, __name__), attr)
    globals()[name] = value
    return value


def __dir__() -> list[str]:
    return sorted(set(globals()) | set(_LAZY))
