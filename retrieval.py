"""Single retrieval entry point for the agent and the UI.

Keeps the citation contract (`{doc, section, text, _score}`) in one place and
makes the retriever switchable without touching call sites:

    RETRIEVER=keyword streamlit run streamlit_app.py   # instant rollback

Default is the vector-space retriever in semantic.py.
"""
from __future__ import annotations

import os
from pathlib import Path

import tools
from semantic import MIN_SCORE, semantic_search


def current() -> str:
    return os.environ.get("RETRIEVER", "semantic").strip().lower()


def search(query: str, data_dir: Path, max_hits: int = 3) -> list[dict]:
    """Retrieve passages for `query`, each carrying its document + section."""
    if current() == "keyword":
        hits = tools.search_docs(query, data_dir, max_hits=max_hits)
        # The keyword baseline has no meaningful cross-query scale, so it gets a
        # nominal score of 1.0 — the guardrail's judgement stays with the driver.
        return [{**h, "_score": 1.0} for h in hits]
    return semantic_search(query, data_dir, max_hits=max_hits, min_score=MIN_SCORE)
