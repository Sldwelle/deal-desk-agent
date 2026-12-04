"""Retrieval + guardrail regression tests. Zero API calls, zero cost.

    python eval.py             # shipped retriever (vector-space TF-IDF)
    python eval.py --keyword   # legacy keyword baseline, for comparison
    python eval.py --scores    # score distribution, for threshold calibration

Exit 0 = every assertion passed.

What each case asserts:
  answerable  -> the expected DOCUMENT is present in the top 3 hits the agent
                 actually feeds the model. Top-1 is reported, not asserted.
  refusal     -> retrieval returns NO hits AND the guardrail returns False.
                 A refusal case can fail this run. That is the point.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from guardrails import check_answerable  # noqa: E402
from semantic import MIN_SCORE, semantic_search  # noqa: E402

DATA = Path(__file__).parent / "sample_data"

# (question, expected_doc, expected_section) — expected_* is None for refusal cases.
CASES = [
    ("Does Acme support SSO, and on which plan?", "Security", "Single sign-on"),
    ("What does it cost per agent per month?", "Pricing", "Plans"),
    ("Is there a nonprofit discount?", "Pricing", "Annual discount"),
    ("Can I log in with my company account?", "Security", "Single sign-on"),  # paraphrase
    ("How long do you keep our data?", "Security", "Data retention"),
    ("Do you work with Salesforce?", "Integrations", "Supported tools"),
    ("What are the API rate limits?", "Integrations", "API rate limits"),
    ("Tell me about a healthcare customer", "Customers", "Blue Harbor Health"),
    ("Who won the World Cup?", None, None),
    ("What is your opinion on pineapple pizza?", None, None),
]


def _search_fn(keyword: bool):
    if keyword:
        os.environ["RETRIEVER"] = "keyword"
        from retrieval import search

        return search
    return semantic_search


def scores() -> int:
    """Print the score distribution, to check MIN_SCORE has margin either side."""
    print(f"MIN_SCORE = {MIN_SCORE}\n")
    print(f"{'case':52} {'top score':>9}  {'2nd':>6}  verdict")
    for q, doc, _ in CASES:
        hits = semantic_search(q, DATA, max_hits=3, min_score=0.0)
        top = hits[0]["_score"] if hits else 0.0
        second = hits[1]["_score"] if len(hits) > 1 else 0.0
        above = [h for h in hits if h["_score"] >= MIN_SCORE]
        verdict = f"{len(above)} above cut" if doc else ("REFUSE" if not above else "!! leaks")
        print(f"{q[:52]:52} {top:9.4f}  {second:6.4f}  {verdict}")
    return 0


def run(keyword: bool = False) -> int:
    search = _search_fn(keyword)
    label = "keyword baseline" if keyword else "vector-space TF-IDF"
    print(f"retriever: {label}\n")

    fails = 0
    answerable = refusals = 0
    top1 = 0
    retr_pass = ref_pass = 0

    for q, doc, section in CASES:
        hits = search(q, DATA, max_hits=3)
        if doc is None:
            refusals += 1
            ok, reason = check_answerable(q, hits)
            refused = not hits and not ok
            fails += not refused
            ref_pass += refused
            mark = "PASS" if refused else "FAIL"
            extra = f"{len(hits)} hit(s), top={hits[0]['doc']}/{hits[0]['section']}" if hits else "no hits"
            print(f"[{mark}] refuse      {q!r} -> {extra} | guardrail: {reason}")
            continue

        answerable += 1
        docs = [h["doc"] for h in hits]
        in_top3 = doc in docs
        is_top1 = bool(hits) and hits[0]["doc"] == doc and hits[0]["section"] == section
        top1 += is_top1
        fails += not in_top3
        retr_pass += in_top3
        mark = "PASS" if in_top3 else "FAIL"
        got = f"{hits[0]['doc']}/{hits[0]['section']}" if hits else "no hits"
        print(f"[{mark}] retrieve    {q!r} -> top1={got}{'' if is_top1 else '  (correct doc in top-3)'}")

    passed = retr_pass + ref_pass
    print(f"\n{passed}/{len(CASES)} passed  ·  exit {'0' if not fails else '1'}")
    print(f"  retrieval: {retr_pass}/{answerable} expected doc in top-3  ·  {top1}/{answerable} exact top-1 (doc + section)")
    print(f"  refusal:   {ref_pass}/{refusals} refused by retrieval + guardrail")
    return 1 if fails else 0


if __name__ == "__main__":
    if "--scores" in sys.argv:
        sys.exit(scores())
    sys.exit(run(keyword="--keyword" in sys.argv))
