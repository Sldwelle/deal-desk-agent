# Deal-Desk Agent — Demo 1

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

Optional: `AGENT_MODEL` env var (default `claude-sonnet-4-5`).

## Architecture

```
Rep question ──▶ Claude agent (system prompt: answer ONLY from docs, cite, refuse)
                   ├─ tool: search_docs(query)  → passages + {doc, section} citations
                   └─ tool: lookup_crm(company) → account record → email draft (human review)
```

Guardrails: refusal when retrieval is empty, citation on every claim, email is
draft-only (never sent).

## Three demo questions (test before recording)

1. "Does Acme support SSO, and on which plan?" → must cite **Security** doc.
2. "Tell me about Blue Harbor Health" → must show the CRM record.
3. "Who won the World Cup?" → must refuse.

## What breaks (the interview answer)

- **Retrieval is keyword-based**, not embeddings: misses paraphrases. Production: vector DB + hybrid search.
- **No evaluation harness**: production adds regression tests for the refusal path and citation coverage.
- **No auth or tenancy**: CRM is a JSON file; production uses scoped API access.
- **Cost**: ~2 tool calls + short context per question; a few dollars total in development.

## What's next

Sentence-transformer embeddings, an eval script, Supabase-backed CRM, and a
"first 30 days as your SE" one-pager tied to this demo.
