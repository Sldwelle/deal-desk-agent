"""Vector-space retrieval over the product docs.

Sparse TF-IDF vectors + cosine similarity. Pure Python, no dependencies.

WHAT THIS IS, EXACTLY: lexical vector-space ranking. It does not encode meaning,
so it rewards shared vocabulary — a paraphrase with no overlapping terms can
still miss. It is *not* neural embeddings, and this module does not import an
encoder. At four documents, a neural encoder would add a ~90 MB model download
and cold-start latency to every Streamlit worker for no measurable gain on this
corpus; at a few thousand documents the right answer is a vector DB with hybrid
search, not a bigger local model.

`tools.search_docs` is kept as the keyword baseline the eval compares against.
"""
from __future__ import annotations

import math
import re
from collections import Counter
from pathlib import Path

# Answers below this cosine are treated as "nothing in the docs covers it" and
# retrieval returns no hits, which is what lets the guardrail refuse cleanly.
# Calibrated on the sample corpus: answerable questions score 0.28-0.72,
# off-topic ones 0.00-0.06. See eval.py --scores for the distribution.
MIN_SCORE = 0.12

_STOP = set(
    """a an the and or of to in on for with is are was were be been being it its
    this that these those do does did can could should would will i you we they
    he she my our your their at as by from if not no than then there here what
    which who whom when where why how about into over under more most some any
    all""".split()
)


# Buyers say "SSO"; the docs say "single sign-on". Hand-curated because the
# corpus is four files. A production system replaces this with an encoder or a
# query-rewrite step — see the "what breaks" note in the README.
_PHRASES = [
    (r"\b(log[- ]?in|logon|sign[- ]?in)\b", "single sign-on"),
    (r"\bsso\b", "single sign-on"),
]


def _expand(query: str) -> str:
    """Append domain synonyms to the query. Original terms are kept as well."""
    extra = []
    for pattern, replacement in _PHRASES:
        if re.search(pattern, query.lower()):
            extra.append(replacement)
    return query + (" " + " ".join(extra) if extra else "")


def _stem(tok: str) -> str:
    """Very light plural folding: plans->plan, customers->customer, sso->sso."""
    if len(tok) > 4 and tok.endswith("ies"):
        return tok[:-3] + "y"
    if len(tok) > 4 and tok.endswith("es"):
        return tok[:-2]
    if len(tok) > 3 and tok.endswith("s") and not tok.endswith("ss"):
        return tok[:-1]
    return tok


def _tokens(text: str) -> list[str]:
    return [
        _stem(t)
        for t in re.findall(r"[a-z0-9]+", text.lower())
        if len(t) > 1 and t not in _STOP
    ]


def _sections(data_dir: Path):
    """Yield (doc, section, text) for every heading block in docs/*.md."""
    for md in sorted((data_dir / "docs").glob("*.md")):
        doc_name, section, buf = md.stem, md.stem, []
        for line in md.read_text().splitlines():
            if line.startswith("#"):
                if " ".join(buf).strip():
                    yield doc_name, section, " ".join(buf).strip()
                buf, section = [], line.lstrip("#").strip() or section
            else:
                buf.append(line)
        if " ".join(buf).strip():
            yield doc_name, section, " ".join(buf).strip()


def _idf(data_dir: Path) -> dict[str, float]:
    sections = list(_sections(data_dir))
    n = len(sections)
    df: Counter = Counter()
    for _, _, text in sections:
        df.update(set(_tokens(text)))
    return {t: math.log(1 + n / (1 + c)) for t, c in df.items()}


def _vector(tokens: list[str], idf: dict[str, float]) -> dict[str, float]:
    """TF-IDF sparse vector. tf is damped 1+log(count) so repetition can't dominate."""
    tf = Counter(tokens)
    default = math.log(1 + 1 / 1)  # unseen-but-queried term; keeps query terms usable
    return {t: (1 + math.log(c)) * idf.get(t, default) for t, c in tf.items()}


def _cosine(a: dict[str, float], b: dict[str, float]) -> float:
    if not a or not b:
        return 0.0
    dot = sum(a[k] * b[k] for k in a.keys() & b.keys())
    na = math.sqrt(sum(v * v for v in a.values()))
    nb = math.sqrt(sum(v * v for v in b.values()))
    return dot / (na * nb) if na and nb else 0.0


def semantic_search(
    query: str, data_dir: Path, max_hits: int = 3, min_score: float = MIN_SCORE
) -> list[dict]:
    """Return [{doc, section, text, _score}] above `min_score`, best first.

    `_score` is kept on the hit so the guardrail can reason about confidence;
    it is not rendered in the UI.
    """
    idf = _idf(data_dir)
    qv = _vector(_tokens(query) + _tokens(_expand(query)), idf)
    scored = []
    for doc_name, section, text in _sections(data_dir):
        score = _cosine(qv, _vector(_tokens(f"{section} {text}"), idf))
        if score >= min_score:
            scored.append(
                {"doc": doc_name, "section": section, "text": text[:400], "_score": round(score, 4)}
            )
    scored.sort(key=lambda h: -h["_score"])
    return scored[:max_hits]
