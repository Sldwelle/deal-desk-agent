# Deal-Desk Agent — Demo 1

[![Live demo](https://img.shields.io/badge/live_demo-deal--desk--agent.streamlit.app-FF4B4B?style=flat-square)](https://deal-desk-agent.streamlit.app/)

**[Try it live →](https://deal-desk-agent.streamlit.app/)** — no key needed for the retrieval, citation, refusal, and CRM paths.

Answers a sales rep's questions from product docs **with citations**, looks up
customer accounts, and drafts follow-up emails for review. Refuses to answer
outside the docs. Built as the flagship pre-sales portfolio demo (Demo 1 in the
2-Week Plan).

## Run it

```bash
pip install -r requirements.txt
export ANTHROPIC_API_KEY=sk-ant-...   # live answers
streamlit run streamlit_app.py
```

No key? It runs in **stub mode**: retrieval, citations, refusal path, and the
CRM/email flow all work with honest placeholders — verify structure first,
then add the key.

Model: `claude-sonnet-5-5` via the `AGENT_MODEL` env var. Pinned deliberately — this demo previously ran `claude-sonnet-4-5`, which was decommissioned on Nov 30, 2026 and broke the app mid-build. That failure is now a documented lesson: model IDs are a dependency, and decommissioning is a production risk you plan for, not a surprise you absorb.

## Architecture

```
Rep question ──▶ Claude agent (system prompt: answer ONLY from docs, cite, refuse)
                   ├─ tool: search_docs(query)  → semantic.py (TF-IDF + cosine) → passages + {doc, section} citations
                   └─ tool: lookup_crm(company) → account record → email draft (human review)
```

Guardrails: refusal when retrieval is empty, citation on every claim, email is
draft-only (never sent).

## Three demo questions (test before recording)

1. "Does Acme support SSO, and on which plan?" → must cite **Security** doc.
2. "Tell me about Blue Harbor Health" → must show the CRM record.
3. "Who won the World Cup?" → must refuse.

## What breaks (the interview answer)

- **Retrieval is vector-space, not neural.** `semantic.py` ranks sections with sparse TF-IDF vectors + cosine similarity and a calibrated refusal threshold (`MIN_SCORE = 0.12`). On the 10-question eval the expected section is the exact top-1 hit for all 8 answerable questions, and both off-docs questions return zero hits. Measured keyword baseline: 6/8 in the top 3, 1/8 top-1. It is still **lexical** — a paraphrase with no shared vocabulary misses, which is why there is a small hand-written synonym table (SSO → "single sign-on"). Production wants a vector DB with hybrid (BM25 + dense) search, a real encoder or query rewrite in place of that table, and reranking.
- **Evaluation is a 10-question smoke test, not a regression suite.** `eval.py` checks citation coverage and the refusal path; it passes 10/10. Production wants this in CI with a growing case set, especially for refusal — the failure that loses trust fastest is a confident answer with no source.
- **No auth or tenancy**: CRM is a JSON file; production uses scoped API access.
- **Cost**: ~2 tool calls + short context per question; a few dollars total in development.

## What's next

Supabase-backed CRM, hybrid retrieval with reranking, eval-in-CI with a larger
case set, and a "first 30 days as your SE" one-pager tied to this demo.

