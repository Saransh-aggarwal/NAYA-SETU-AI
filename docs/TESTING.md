# Verification

From the root with the local virtual environment run:

```sh
.venv/bin/ruff check backend tests api
.venv/bin/python -m pytest -q
.venv/bin/python -m backend.app.evals.run_eval
cd frontend
npm ci
npm run build
npx playwright install chromium --only-shell
npx playwright test
```

Expect **52 passing Python cases** (plus 1 skipped optional local ChromaDB/SentenceTransformers test when ML packages are not installed), **100% pass metrics** on the Golden RAG Evaluation (`topic_accuracy`, `paraphrase_accuracy`, `passage_recall_at_3`, `passage_mrr`, `abstention_accuracy`, `multiturn_accuracy`), and **5 passing Playwright browser workflows**.

- `tests/test_app.py` (24 cases): six document types × PDF/DOCX workflow, isolation, integrity checks, chat persistence, mocked OpenAI/Gemini routing, consent gating, wording guardrails, and A4 pagination.
- `tests/test_guidance.py` (15 cases): seven statutory outlines, unknown/fabricated citation abstentions, follow-up context carryover, and mocked Gemini guardrails.
- `tests/test_hosted.py` (3 cases): stateless direct downloads, cross-instance correction receipts, and verification-only WhatsApp webhook setup.
- `tests/test_rag_upgrades.py` (10 cases): BM25 + semantic fallback + RRF voting, colloquial/Hinglish paraphrases, structured `CaseState` accumulation & topic-switch reset, multi-topic disambiguation `candidates`, source-scoped `assess()` verifier, versioned expiring HMAC receipts, `POST /feedback` voting + `HEAD /health`, LRU rate-limiter eviction, DOCX external `.rels` rejection, Unicode PDF fallback, and automated Golden RAG eval thresholds.
- `tests/test_vector.py` (1 case, skipped without ML deps): offline ChromaDB + SentenceTransformers bag-of-words fixture.
- `frontend/workspace.spec.ts` (5 E2E tests): RTI draft/review/DOCX→PDF/Ask/mobile width, opt-in Gemini wording, exact paise salary calculator, consumer rules without AI, plus Review-tab Draft state isolation, active case context bar, feedback voting, and zero `/favicon.ico` 404s.
