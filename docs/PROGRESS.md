# Progress · 14 December 2026

Local MVP deployed on 127.0.0.1:8000 using docker compose --env-file /dev/null up --build --wait. The running service uses a persistent Docker volume. External integrations are disabled.

Created backend settings, app factory, API, document utilities, six templates, retrieval, reference data, React frontend, browser and Python tests, runtime requirements, Docker files and documentation. Updated .env.example, .gitignore and README. No private .env edits, commits or pushes.

Ran npm install, npm run build, Ruff, pytest, Playwright, docker compose config/build/up/ps and curl. See TESTING.md for coverage. Sandbox networking blocked npm and stalled the initial FastAPI test client. Approved external execution resolved these. Chromium needed temporary shared libraries under /tmp/nyaya-libs. Updated the test fixture import for the installed Sentence Transformers package. All checks passed on rerun.

Covered package organization, validated settings, reference retrieval and session-based file access. Next priorities are legal review, consented provider testing with synthetic data and hardening described in SECURITY.md.

## Document upgrade · 14 December 2026

Updated the six templates, registry, renderer, FastAPI routes, React draft form, Docker build allowlist and documentation. Added drafting.py and Salary.tsx. Expanded tests for formatting, consent, mandatory details, source preservation, suggested wording and monthly pay. Learned how opt-in generation, deterministic formatting and exact paise arithmetic work together.

Ruff, npm run build, pytest (25 passed) and Playwright (3 passed) succeeded. Rebuilt with docker compose up --build -d --wait using the existing private Gemini settings and WhatsApp disabled. Verified /health, /provider, model equality and six local preview requests. No live Gemini requests were made during this upgrade. No pending test failures. Next check fictional drafts with the intended receiving authority and review any proposed changes to legal wording.

## Ask upgrade · 14 December 2026

Added legal.py, retrieval_data.py and test_guidance.py. Updated retrieval, imports, React Ask UI, styling, Playwright tests and docs. Separated linked law summaries from optional case-specific AI explanations. Verified selected statutory text against official sources and added clarification paths. Ruff, npm run build, pytest (40 passed) and Playwright (4 passed) succeeded. Temporary Chromium libraries were restored under /tmp/nyaya-libs. Rebuilt with docker compose up --build -d --wait. Health and Gemini provider checks passed. A local consumer example returned HTTP 200 with four sources. No live AI call was used. Next review jurisdiction and source updates with a qualified advocate.

## Vercel deployment · 14 December 2026

The public demo at https://nyayasetu-ai-one.vercel.app runs the built frontend and FastAPI in hosted mode. Added api/service.py, vercel.json, .vercelignore, a separate development dependency snapshot, hosted storage behavior and test coverage. Gemini production credentials are server-side. WhatsApp is disabled. The hosted service does not retain file history. Keep examples fictional.

Ran Ruff, TypeScript and Vite build, pytest (42 passed), local Playwright (4 passed), Vercel CLI deployment, live HTTP checks and live Playwright (4 passed). No live model inference was tested in this deployment. Initial GitHub CLI sign-in hit a rate limit and was retried with a newer CLI. Check the GitHub remote and Vercel Git connection before assuming automatic deployment is configured.

## WhatsApp test setup

Added a verification-only stage to api/service.py and backend/app/main.py, typed Meta payload validation in backend/app/whatsapp.py, a warm-instance replay check and text-only local answers. Updated tests, README and webhook documentation. Generated a verification token outside Git and set it as a sensitive Vercel production variable. Ruff and pytest passed (43 cases). Meta app setup, test sender, recipient verification and explicit activation of replies remain pending. No messages were sent.

## Documentation, Mermaid architecture & security/architecture audit · 17 December 2026

Updated README.md, rewrote docs/ARCHITECTURE.md with GitHub-native Mermaid charts, and added four live workspace screenshots under docs/images/ captured from https://nyayasetu-ai-one.vercel.app (Draft, Salary Demand preview, Review, and Ask consumer guidance). Replaced stale repository metadata in README.md with Saransh-aggarwal/NAYA-SETU-AI and aligned environment variable docs with backend/app/core/config.py.

Read-only inspections executed: git status, git log, Ruff lint check (`ruff check backend tests api`), curl header/endpoint checks on the live Vercel deployment (`/`, `/api/v1/health`, `/api/v1/provider`), and headless browser walkthroughs across Draft, Review, Ask, and `/docs`. Live `/api/v1/health` returned `{"status":"ok"}`, `/api/v1/provider` returned `{"provider":"Gemini","hosted":true}`, `/favicon.ico` returned 404, and `HEAD /api/v1/health` returned 405.

Completed a full security, architectural, bug, and redundant-code audit across backend, frontend, and deployment configuration without modifying source code (awaiting user approval per AGENTS.md). Next recommended step: review the audit findings, approve which security/architectural improvements or dead-code cleanups to tackle file-by-file, and commit the documentation updates when ready.

## Full RAG, Context, Voting, Security & Modular Architecture Upgrade · 20 December 2026

Implemented the full researched improvement roadmap and fixed all discovered bugs:
- **Backend adapters & modular routers:** Added `core/logging.py`, `services/ratelimit.py` (`MemoryRateLimiter` LRU + optional `UpstashRedisRateLimiter`), `services/storage.py` (`LocalSQLiteStorage` with WAL/`busy_timeout` + `HostedStatelessStorage` with versioned expiring HMAC-SHA256 receipts), and split routes into `backend/app/api/routes/{system,documents,analysis,chat,whatsapp}.py`.
- **Hybrid RAG, Context & Guardrails:** Added `services/context.py` (`CaseState` multi-turn fact memory with topic-switch reset + `rewrite_query()`), `services/hybrid.py` (Okapi BM25 + TF-IDF/synonym/char-3gram semantic index + RRF voting), hybrid routing with multi-intent `candidates` in `legal.py`/`retrieval.py`, source-scoped `assess()` verifier, and `POST /feedback` voting with hashed queries.
- **Document & Security hardening:** Stream-verified DOCX decompression + case-insensitive `TargetMode="External"` `.rels` rejection, type-specific `review()` checks, Unicode TTF PDF font fallback, pooled OpenAI SDK clients, `HEAD /health`, `hub.challenge` regex validation, security headers (`CSP`, `Permissions-Policy`, `X-Frame-Options`, `nosniff`, `Referrer-Policy`) in both FastAPI middleware and `vercel.json`, and disabled hosted `/docs` in production.
- **Golden RAG Evaluation Suite:** Added `backend/app/evals/{golden_dataset.json,run_eval.py}` (34 cases). Latest score: 1.00 across `topic_accuracy` (20/20), `paraphrase_accuracy` (6/6), `passage_recall_at_3` (3/3), `passage_mrr` (1.0), `abstention_accuracy` (7/7), and `multiturn_accuracy` (3/3).
- **Frontend modularization & fixes:** Split `main.tsx` into `types.ts`, `api.ts`, `components/Reference.tsx`, `features/{DraftTab,ReviewTab,AskTab}.tsx`. Added active Case Context pill bar, disambiguation buttons, Ask→Draft handoff, feedback voting buttons, inline SVG favicon, safe `sessionStorage` JSON parsing, stable React keys, and independent Review tab state.
- **Config & Dependency hygiene:** Aligned `pymupdf==1.28.2` across `requirements.txt` and `requirements-runtime.txt`, updated `.env.example`, `.dockerignore`, `.gitignore`, and moved build-only tools to `devDependencies` in `frontend/package.json`.
- **Verification:** Ruff clean (`backend tests api`), Pytest `52 passed, 1 skipped`, Golden RAG Eval `1.00` across all metrics, Vite production build clean, Playwright E2E `5 passed`.


