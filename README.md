# NyayaSetu AI (`NAYA-SETU-AI`)

[![Live Demo](https://img.shields.io/badge/Live_Demo-Vercel-103b37?style=flat-square&logo=vercel)](https://nyayasetu-ai-one.vercel.app)
[![Python 3.12](https://img.shields.io/badge/Python-3.12-3776AB?style=flat-square&logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.168-009688?style=flat-square&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React 19](https://img.shields.io/badge/React-19-149ECA?style=flat-square&logo=react&logoColor=white)](https://react.dev/)
[![TypeScript](https://img.shields.io/badge/TypeScript-Vite_8-3178C6?style=flat-square&logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?style=flat-square&logo=docker&logoColor=white)](compose.yaml)

**Educational Indian legal information and document drafting workspace.**  
[Open Live Demo on Vercel](https://nyayasetu-ai-one.vercel.app) · [System Architecture](docs/ARCHITECTURE.md) · [API Reference](docs/API_REFERENCE.md) · [Security Notes](docs/SECURITY.md)

> **Important Disclaimer — Fictional Data & Educational Use Only**  
> NyayaSetu AI is a portfolio proof-of-concept for educational legal information and draft preparation. **Use fictional records only.** Do not upload confidential documents or real personal data. It does not provide legal advice, court filing, notarisation, or certification—have a qualified advocate review every draft before use.

---

## Workspace Preview

Live screenshots captured from [`nyayasetu-ai-one.vercel.app`](https://nyayasetu-ai-one.vercel.app):

### 1. Draft Workspace — Guided Templates & Required-Fields Progress
![Draft Workspace — Guided Indian Legal Document Preparation](docs/images/ui-draft.png)
*Select from six Indian legal document types, track required details, inspect type-specific checklists, and view linked official references.*

### 2. Draft Preview & Export — Salary Demand Notice
![Editable Draft Preview and A4 DOCX/PDF Export](docs/images/ui-draft-preview.png)
*Includes a client-side integer-paise salary calculator, optional consent-gated Gemini wording review, editable preview verification, and A4 DOCX/PDF export.*

### 3. Document Review — Synthetic PDF / DOCX Checking & Confirmation
![Document Review — PDF and DOCX Extraction and Correction](docs/images/ui-review.png)
*Extracts text from synthetic PDF/DOCX uploads, flags missing dates, placeholders, signature cues, and repeated words, and requires confirmation before exporting a corrected copy.*

### 4. Ask — Curated Indian Statutory Guidance & Source Citations
![Ask Workspace — Structured Legal Provisions and Official Sources](docs/images/ui-ask.png)
*Matches queries against seven reviewed Indian legal topics and nine curated passages, returning structured assessments with official `.gov.in` and `.nic.in` links.*

---

## Architecture

NyayaSetu AI runs as a **dual-mode modular monolith** (`backend/app/main.py` + `frontend/dist`) supporting both stateless serverless deployment on Vercel (`api/service.py`, `hosted=True`) and stateful local or Docker Compose execution with SQLite and disk storage (`backend/run.py`, `hosted=False`).

```mermaid
flowchart TD
    Browser["Browser SPA (React 19 + Vite 8 + Tailwind 4)"] -->|"HTTPS + Bearer 64-hex token"| Entry
    Meta["Meta WhatsApp Cloud API"] -->|"GET verify & X-Hub-Signature-256 POST"| Entry

    subgraph Entry["Dual-Mode Runtime Entry Points"]
        Vercel["Vercel Hosted (vercel.json + api/service.py · HOSTED=true)"]
        Docker["Local / Docker (compose.yaml + backend/run.py · HOSTED=false)"]
    end

    Vercel --> Gateway
    Docker --> Gateway

    subgraph Gateway["FastAPI Gateway (backend/app/main.py)"]
        Limit["POST Middleware limit(): Content-Length check, 40 POST/min per IP, no-store"]
        Auth["identity(): SHA-256 Bearer token -> owner"]
        AIThrottle["reserve_ai(): 6 AI req/min per warm hosted instance"]
    end

    Limit --> Auth --> Domain
    Auth -.->|"Opt-in AI routes (hosted)"| AIThrottle -.-> Provider

    subgraph Domain["Core Backend Modules (backend/app/)"]
        Draft["drafting.py + templates/*.txt"]
        Docs["documents.py (PyMuPDF, python-docx, ReportLab)"]
        RAG["legal.py + retrieval.py + knowledge_base/processed/"]
        Provider["provider.py (OpenAI SDK -> Gemini / OpenAI)"]
        WA["whatsapp.py (Meta payload schema + 1024-entry dedup)"]
    end

    Domain -->|"HOSTED=true"| HostedState["Stateless: HMAC-SHA256 Receipts + Direct Binary Downloads"]
    Domain -->|"HOSTED=false"| LocalState["Stateful: SQLite records + storage/uploads, generated, corrected"]
    Provider -.->|"Explicit consent=true only"| LLM["Google Gemini API / OpenAI API"]
    WA -.->|"ENABLE_WHATSAPP=true"| Graph["Meta Graph API"]
```

For sequence diagrams, workflow trust boundaries, a module-by-module file map, and runtime comparisons, see [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md).

---

## Key Capabilities

1. **Draft (`Draft` tab):**
   - Six reviewed Indian legal document types (`Legal Notice`, `Consumer Complaint`, `Salary Demand Notice`, `Police Complaint`, `RTI Application`, `Affidavit Draft`) defined in `backend/app/templates.json` and `backend/app/templates/*.txt`.
   - Client-side unpaid salary calculator (`frontend/src/Salary.tsx`) using integer paise arithmetic to avoid floating-point rounding drift.
   - Deterministic server-side template composition (`backend/app/drafting.py`), editable preview verification, mandatory review acknowledgement, and paginated A4 `.docx` / `.pdf` export (`DRAFT - For advocate review` footer).
   - Optional consent-gated AI assistance: `/api/v1/documents/intake` extracts exact substrings from fictional notes, and **Improve wording with Gemini** (`/api/v1/documents/wording`) rewrites only the designated narrative passage while checking line counts, numeric tokens, and forbidden legal terms.

2. **Review (`Review` tab):**
   - Parses text-only synthetic `.pdf` (`PyMuPDF`) and `.docx` (`python-docx`) files up to 4 MB hosted / 5 MiB local, 40 PDF pages, 50,000 characters, 500 ZIP entries, and rejects encrypted PDFs or `vbaProject` macro files (`backend/app/documents.py`).
   - Runs deterministic checks for missing numeric dates, unfilled placeholders (`___`, `{{`, `TBD`), missing signature cues, repeated words, and extra spaces.
   - Requires explicit user confirmation (`confirm: true`) before generating a corrected A4 `.docx` or `.pdf`. Original layout, tables, and signatures are not preserved; PDF export uses `cp1252` (use DOCX for Indian scripts).

3. **Ask (`Ask` tab):**
   - Covers seven Indian statutory topic outlines in `backend/app/legal.py` (consumer defects/e-commerce, unpaid wages, RTI delays/appeals, cognizable offence/Zero FIR reporting, cheque dishonour notice timelines, affidavits/notarisation, legal aid eligibility) plus nine curated passages in `knowledge_base/processed/` (`nalsa.json`, `guides.json`).
   - Enforces a section/rule allowlist (`unsupported()`), rejects unverified citations, supports pronoun-based follow-ups (`previous`), and attaches server-owned official `.gov.in` / `.nic.in` links.
   - Optional consent-gated AI (`ENABLE_AI=true`) adds a conditional two-sentence explanation and follow-up question (`assess()`) filtered by strict output regex guardrails, or uses optional local `SentenceTransformer` + `ChromaDB` semantic retrieval when `EMBEDDING_MODEL` is configured locally.

4. **WhatsApp Cloud API Pilot (`/api/v1/whatsapp/webhook`):**
   - Two-stage setup: `GET` webhook verification (`WHATSAPP_VERIFY_TOKEN`) operates independently of outbound replies (`ENABLE_WHATSAPP=true`).
   - Validates `X-Hub-Signature-256` HMAC signatures using `META_APP_SECRET`, deduplicates up to 1,024 message IDs in warm memory for 1 hour, and answers text queries strictly from local verified references without AI inference or persisted history.

---

## Technology Stack

| Layer | Technologies |
|---|---|
| **Frontend** | React 19, TypeScript, Vite 8, Tailwind CSS 4, Playwright |
| **Backend** | Python 3.12, FastAPI (`0.168`), Uvicorn, Pydantic v2, Pydantic Settings, HTTPX |
| **Documents** | PyMuPDF, `python-docx`, ReportLab |
| **AI & Retrieval** | OpenAI Python SDK (routing Gemini OpenAI-compatible API or OpenAI API); optional local Sentence Transformers & ChromaDB |
| **Persistence** | SQLite + SQLAlchemy (local/Docker); HMAC-SHA256 stateless receipts (Vercel hosted) |
| **Quality & Ops** | Pytest, Ruff, Playwright E2E, Docker, Docker Compose, Vercel Python ASGI |

---

## Quick Start

### Option 1 — Docker Compose (Recommended Local Run)

Start the unified frontend + FastAPI container bound strictly to `127.0.0.1:8000` with external AI and WhatsApp integrations disabled:

```sh
docker compose --env-file /dev/null up --build -d --wait
```

To use an existing local `.env` with Gemini enabled and WhatsApp disabled:

```sh
ENABLE_WHATSAPP=false OPENAI_API_KEY= docker compose --env-file .env up --build -d --wait
```

- **Workspace:** `http://127.0.0.1:8000`
- **Interactive API Docs:** `http://127.0.0.1:8000/docs`
- **Stop:** `docker compose --env-file /dev/null stop` (persists the `data` Docker volume at `/app/storage`)

### Option 2 — Local Development (Python 3.12 + Node 24)

1. Create a Python 3.12 virtual environment and install runtime dependencies (avoid mixing `requirements-runtime.txt` and the full ML `requirements-dev.txt` snapshot in the same environment):

   ```sh
   python3.12 -m venv .venv
   .venv/bin/python -m pip install -r requirements-runtime.txt
   ```

2. Build the frontend and run the backend server:

   ```sh
   cd frontend && npm ci && npm run build && cd ..
   .venv/bin/python -m backend.run
   ```

   For frontend hot reload during UI work, run `npm run dev` inside `frontend/` (Vite proxies `/api` to `http://127.0.0.1:8000`).

3. Run linters and tests (see [`docs/TESTING.md`](docs/TESTING.md) for full details):

   ```sh
   .venv/bin/ruff check backend tests
   .venv/bin/python -m pytest -q
   cd frontend && npx playwright test
   ```

---

## Configuration & Optional Integrations

Use [`.env.example`](.env.example) as a baseline and keep all real secrets outside Git. Settings are validated in [`backend/app/core/config.py`](backend/app/core/config.py):

| Variable | Purpose | Default / Notes |
|---|---|---|
| `HOSTED` | Enables stateless serverless mode | `false` locally (`api/service.py` sets `true`) |
| `RECEIPT_SECRET` | HMAC key signing hosted `/analysis` review receipts | Required for `/analysis` & `/corrections` when `HOSTED=true` |
| `APP_ENV`, `APP_HOST`, `APP_PORT` | Runtime environment and bind settings | `development`, `127.0.0.1`, `8000` |
| `DATABASE_URL` | SQLAlchemy DB URI (local/Docker only) | `sqlite:///./storage/database/nyayasetu.db` |
| `ENABLE_AI` | Master switch for external LLM calls | `false` (still requires UI `consent=true` per call) |
| `AI_PROVIDER`, `AI_MODEL` | Fixed provider (`gemini` or `openai`) & model name | Gemini requires `gemini-*` model prefix |
| `GEMINI_API_KEY` / `OPENAI_API_KEY` | Provider credential (`SecretStr`) | Never expose via `VITE_*` frontend variables |
| `EMBEDDING_MODEL` | Path to trusted local SentenceTransformers model | Optional local-only; enables ephemeral ChromaDB |
| `ENABLE_WHATSAPP`, `GRAPH_VERSION` | Enables outbound Meta Graph API replies | `false`; `GRAPH_VERSION` must match `v<N>[.<N>]` |
| `WHATSAPP_VERIFY_TOKEN` | Token checked on `GET /api/v1/whatsapp/webhook` | Works independently before enabling replies |
| `WHATSAPP_ACCESS_TOKEN`, `WHATSAPP_PHONE_NUMBER_ID`, `META_APP_SECRET` | Meta Cloud API credentials & webhook HMAC key | Required only when `ENABLE_WHATSAPP=true` |

---

## Vercel Deployment

The public demo at [`https://nyayasetu-ai-one.vercel.app`](https://nyayasetu-ai-one.vercel.app) deploys directly from `main` in `Saransh-aggarwal/NAYA-SETU-AI` using [`vercel.json`](vercel.json), [`api/service.py`](api/service.py), and [`requirements.txt`](requirements.txt):

- Static `frontend/dist` assets are served from the root origin, while `/api/v1/:path*` rewrites to the Python ASGI function `api/service.py`.
- Production checks:
  - Liveness: [`GET /api/v1/health`](https://nyayasetu-ai-one.vercel.app/api/v1/health) (`{"status":"ok"}`)
  - Provider status: [`GET /api/v1/provider`](https://nyayasetu-ai-one.vercel.app/api/v1/provider) (`{"provider":"Gemini","hosted":true}`)
- **Hosted constraints:** No server-side file or database storage; browser `sessionStorage` keeps up to 20 chat exchanges per tab; uploads are capped at 4 MB; downloads stream immediately; AI calls share a per-warm-instance throttle (`6` requests/minute) rather than a global user quota. Configure `RECEIPT_SECRET`, `ENABLE_AI`, `AI_PROVIDER`, `AI_MODEL`, and `GEMINI_API_KEY` strictly as Vercel server-side environment variables.

---

## Documentation Index

- [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) — Mermaid system architecture, workflow diagrams, module map, and dual-mode breakdown
- [`docs/API_REFERENCE.md`](docs/API_REFERENCE.md) — `/api/v1/*` endpoints, request/response contracts, and hosted differences
- [`docs/SECURITY.md`](docs/SECURITY.md) — Trust model, upload & LLM guardrails, and pre-production hardening checklist
- [`docs/WHATSAPP.md`](docs/WHATSAPP.md) — Meta Cloud API webhook setup and test pilot instructions
- [`docs/TESTING.md`](docs/TESTING.md) — Python, Ruff, and Playwright test coverage and execution commands
- [`docs/DEVELOPMENT_ROADMAP.md`](docs/DEVELOPMENT_ROADMAP.md) — Completed scope and planned legal/engineering milestones
- [`docs/LEARNING_NOTES.md`](docs/LEARNING_NOTES.md) — Engineering concepts and design takeaways
- [`docs/PROGRESS.md`](docs/PROGRESS.md) — Chronological development and verification log
