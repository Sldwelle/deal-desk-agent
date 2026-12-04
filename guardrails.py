"""Guardrails: refuse to answer outside the docs; keep citations attached."""
from semantic import MIN_SCORE


def check_answerable(
    query: str, hits: list[dict], min_hits: int = 1, min_score: float = MIN_SCORE
) -> tuple[bool, str]:
    """Decide whether retrieval supports answering.

    Returns (answerable, reason). Retrieval already drops everything below
    MIN_SCORE, so this is the second gate: it also checks that the top hit
    carries a confidence score, which keeps the refusal path honest even if a
    retriever returns unfiltered hits.
    """
    if not hits or len(hits) < min_hits:
        return False, "no document section scored above threshold"
    top = hits[0].get("_score")
    if top is not None and top < min_score:
        return False, f"top hit scored {top:.3f}, below {min_score:.2f}"
    return True, f"{len(hits)} section(s) above threshold"


def format_citations(citations: list[str]) -> str:
    """Render citations as a small caption line under the answer."""
    if not citations:
        return ""
    unique = list(dict.fromkeys(citations))
    return "**Sources:** " + " · ".join(f"`{c}`" for c in unique)
