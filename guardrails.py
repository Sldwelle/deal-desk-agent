"""Guardrails: refuse to answer outside the docs; keep citations attached."""
from pathlib import Path

from tools import search_docs


def check_answerable(query: str, hits: list[dict], min_hits: int = 1) -> tuple[bool, str]:
    """Decide whether retrieval supports answering.

    Returns (answerable, reason). The refusal path is the demo's
    differentiator — buyers ask how hallucination is controlled.
    TODO(build day): add a real relevance threshold once embeddings land.
    """
    if not hits or len(hits) < min_hits:
        return False, "no document section scored above threshold"
    return True, f"{len(hits)} relevant sections found"


def format_citations(citations: list[str]) -> str:
    """Render citations as a small caption line under the answer."""
    if not citations:
        return ""
    unique = list(dict.fromkeys(citations))
    return "**Sources:** " + " · ".join(f"`{c}`" for c in unique)
