"""Agent tools: doc retrieval, CRM lookup, email drafting.

Pure-Python, dependency-free, works against sample_data/ so the demo runs
before any API key exists. Replace search_docs with embeddings + a vector
store when hardening for production (say so in the "what breaks" answer).
"""
import json
from pathlib import Path


def search_docs(query: str, data_dir: Path, max_hits: int = 3) -> list[dict]:
    """Keyword retrieval over sample_data/docs/*.md.

    Returns [{doc, section, text}] — each hit carries its citation.
    TODO(api/build day): swap for embedding-based retrieval; keep the
    {doc, section} citation shape identical so the UI doesn't change.
    """
    sections: list[tuple[str, str, str]] = []  # (doc, section, text)
    for md in sorted((data_dir / "docs").glob("*.md")):
        doc_name = md.stem
        section = doc_name
        buf: list[str] = []
        for line in md.read_text().splitlines():
            if line.startswith("#"):
                if " ".join(buf).strip():
                    sections.append((doc_name, section, " ".join(buf).strip()))
                buf = []
                section = line.lstrip("#").strip() or section
            else:
                buf.append(line)
        if " ".join(buf).strip():
            sections.append((doc_name, section, " ".join(buf).strip()))
    # IDF weighting: distinctive terms (SSO, SOC 2) outrank common ones (plan, Acme)
    import math
    n = len(sections)
    terms = [t for t in query.lower().split() if len(t) > 2]
    weights = {t: math.log(1 + n / (1 + sum(1 for _, _, s in sections if t in s.lower())))
               for t in terms}
    hits = []
    for md_doc, sec, text in sections:
        score = sum(text.lower().count(t) * w for t, w in weights.items())
        if score:
            hits.append({"doc": md_doc, "section": sec, "text": text[:400], "_score": score})
    hits.sort(key=lambda h: -h["_score"])
    return [{k: v for k, v in h.items() if k != "_score"} for h in hits[:max_hits]]



def lookup_crm(company: str, data_dir: Path) -> dict | None:
    """Tool call: read a mock CRM record from sample_data/crm.json."""
    crm = json.loads((data_dir / "crm.json").read_text())
    for record in crm["companies"]:
        if record["company"].lower() == company.lower():
            return record
    return None


def draft_followup(record: dict) -> str:
    """Fill a follow-up email template for HUMAN review — never auto-send."""
    return (
        f"Subject: Following up — {record['company']} × our platform\n\n"
        f"Hi {record['contact'].split()[0]},\n\n"
        f"Thanks for the conversation about {record.get('interest', 'your priorities')}.\n"
        f"Recap of where we landed: {record.get('notes', '...')}\n\n"
        "Suggested next step: a 30-minute working session with your team to "
        "walk through the workflow live.\n\n"
        "Best,\n<Rep name>\n\n"
        "--- DRAFT — review and edit before sending. ---"
    )