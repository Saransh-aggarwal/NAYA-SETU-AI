# NyayaSetu AI — Current System Architecture

NyayaSetu AI is structured as a **dual-mode modular monolith** with a single React + TypeScript SPA frontend (`frontend/dist`) paired with a FastAPI backend (`backend/app`). The same application factory (`create_app(cfg)` in `backend/app/main.py`) runs in two deployment modes controlled by `Settings.hosted`:

- **Hosted Serverless Mode (Vercel):** Runs via `api/service.py` with `hosted=True`, `app_env="production"`, and `embedding_model=None`. Zero server-side database or disk persistence is used; file exports return directly as binary attachments, chat history lives in browser `sessionStorage`, and document correction flows rely on HMAC-SHA256 signed receipts (`RECEIPT_SECRET`).
- **Local / Docker Stateful Mode:** Runs via `backend/run.py` or `compose.yaml` with `hosted=False`. Persists session-scoped chat history and document metadata in SQLite (`storage/database/nyayasetu.db`), stores uploaded/generated/corrected files under `storage/` with SHA-256 integrity checks, and optionally supports local `SentenceTransformer` + `ChromaDB` semantic retrieval.

---

## System Overview

### End-to-End Request Lifecycle

```mermaid
flowchart TD
    Browser["Browser SPA (React 19 + Vite 8 + Tailwind 4)"] -->|"HTTPS + Bearer 64-hex token"| Edge
    Meta["Meta WhatsApp Cloud API"] -->|"Webhook GET verify / X-Hub-Signature-256 POST"| Edge

    subgraph Edge["Runtime Entry Point"]
        Vercel["Vercel Hosted (vercel.json + api/service.py · HOSTED=true)"]
        Docker["Local / Docker (compose.yaml + backend/run.py · HOSTED=false)"]
    end

    Vercel --> Gateway
    Docker --> Gateway

    subgraph Gateway["FastAPI Gateway (backend/app/main.py)"]
        Middleware["POST Middleware limit(): Content-Length check, 40 POST/min per IP, Cache-Control: no-store"]
        Auth["identity(): SHA-256 hash of Bearer 64-hex session token -> owner"]
        Throttle["reserve_ai(): 6 AI req/min per warm hosted instance"]
    end

    Middleware --> Auth --> Modules
    Auth -.->|"AI routes (hosted)"| Throttle -.-> Provider

    subgraph Modules["Domain Modules (backend/app/)"]
        Drafting["drafting.py + templates/*.txt"]
        Docs["documents.py (PyMuPDF, python-docx, ReportLab)"]
        QA["legal.py + retrieval.py + knowledge_base/processed/"]
        Provider["provider.py (OpenAI SDK -> Gemini / OpenAI)"]
        WA["whatsapp.py (Meta schema + 1024-entry dedup)"]
    end

    Modules -->|"HOSTED=true"| Stateless["HMAC-SHA256 Receipts + Direct Binary Attachments"]
    Modules -->|"HOSTED=false"| Stateful["SQLite records + storage/uploads, generated, corrected"]
    Provider -.->|"Opt-in consent=true only"| ExternalLLM["Google Gemini API / OpenAI API"]
    WA -.->|"ENABLE_WHATSAPP=true"| GraphAPI["Meta Graph API"]
```

---

## Core Request Workflows & Trust Boundaries

### 1. Draft & Export Pipeline

```mermaid
flowchart TD
    Form["User fills structured fields + optional Salary.tsx integer-paise calculator"] --> OptAI{"Opt-in AI assist?"}
    OptAI -->|"POST /documents/intake (consent=true)"| Intake["LLM extracts JSON; server keeps only exact substrings (v in notes)"]
    OptAI -->|"POST /documents/wording (Gemini + consent=true)"| Wording["Gemini rewrites narrative; server enforces line/number parity & no citations"]
    OptAI -->|"Manual entry (no AI)"| Compose
    Intake --> Compose
    Wording --> Compose

    Compose["drafting.compose(): validate bounds (<=4k/field, <=22k total) + fill templates/*.txt"] --> Preview["Browser Editable Preview + Review Confirmation Checkbox"]
    Preview -->|"POST /documents/generate (preview + format)"| Integrity{"Server check: title, field values & signature intact?"}
    Integrity -->|"Invalid edit"| Err422["HTTP 422 rejected"]
    Integrity -->|"Valid"| Render["documents.render(): A4 DOCX or ReportLab PDF (cp1252, INR)"]
    Render -->|"Hosted"| Blob["Direct binary attachment response"]
    Render -->|"Local / Docker"| Disk["Save to storage/generated + SQLite SHA-256 -> GET /{key}/download"]
```

### 2. Dual-Mode Review & Correction Flow

Uploaded PDFs and DOCX files are treated as untrusted input. In local/Docker mode, raw upload bytes are preserved on disk and verified by SHA-256 digest before correction. In hosted serverless mode, where separate invocations may land on different instances, the backend issues an HMAC-SHA256 receipt bound to the session owner hash and uploaded file digest.

```mermaid
sequenceDiagram
    actor User
    participant UI as "Browser SPA (Review Tab)"
    participant API as "FastAPI (/analysis & /corrections)"
    participant Doc as "documents.py (PyMuPDF / python-docx)"
    participant Store as "SQLite + Disk (Local) / HMAC (Hosted)"

    User->>UI: Select type_id + upload PDF or DOCX
    UI->>API: POST /api/v1/analysis?type_id=... (Bearer token)
    API->>Doc: extract(filename, raw_bytes)
    Note over Doc: Check magic bytes, <=40 pages, <=500 ZIP entries, <=20 MB XML, no vbaProject, <=50k chars
    Doc-->>API: Extracted plain text
    API->>Doc: review(text)
    Doc-->>API: Issues list + whitespace/repeated-word suggestion
    API->>Store: Bind owner + sha256(raw_bytes)
    Store-->>API: key (Local) or sha256 + HMAC receipt (Hosted)
    API-->>UI: { original_id, text, suggestion, issues, words, source }

    User->>UI: Edit corrected text + tick confirmation checkbox
    UI->>API: POST /api/v1/corrections (original_id, text, confirm: true, format)
    API->>Store: Verify owner + SHA-256 (Local) or HMAC receipt (Hosted)
    API->>Doc: render(text, format)
    Doc-->>API: A4 DOCX or ReportLab PDF bytes
    API-->>UI: Attachment download (Hosted) or download key (Local)
```

### 3. Ask Legal Q&A & Anti-Hallucination Guardrail Pipeline

```mermaid
flowchart TD
    Q["POST /api/v1/chat (question, previous, consent)"] --> Match["legal.match_issue(question)"]
    Match -->|"No match + pronoun + previous"| Prev["legal.match_issue(previous)"]
    Prev --> CheckCount
    Match --> CheckCount{"Matched topics count"}

    CheckCount -->|"> 1 topic"| Clarify["Return Clarification needed (no sources)"]
    CheckCount -->|"0 topics + helpline keywords"| Passage["retrieval.passage_answer() (9 JSON entries or local ChromaDB)"]
    CheckCount -->|"0 topics (other)"| Unsupported["Return coverage boundary & consult advocate"]
    CheckCount -->|"1 topic"| CiteCheck{"legal.unsupported(topic, question)"}

    CiteCheck -->|"Unknown section/rule cited"| RejectCite["Return Clarification needed (refuse unverified number)"]
    CiteCheck -->|"Supported"| ConsentGate{"consent=true AND provider configured?"}

    ConsentGate -->|"No"| LocalBrief["legal.brief() with focus() + server-owned URLs"]
    ConsentGate -->|"Yes"| Assess["retrieval.assess() via Gemini/OpenAI"]

    Assess -->|"relevant=false"| OutOfScope["Return Clarification needed"]
    Assess -->|"Regex detects digits, URLs, section/act/must, or API error"| Fallback["Fallback to local brief() (mode: local fallback)"]
    Assess -->|"Passes guardrails"| AIBrief["legal.brief() + AI-assisted conditional note + server-owned URLs"]
```

---

## Module & File Responsibility Map

| Path | Role | Key Symbols & Responsibilities |
|---|---|---|
| [`api/service.py`](../api/service.py) | Vercel ASGI entry point | Instantiates `create_app()` with `Settings(_env_file=None, hosted=True, app_env="production", embedding_model=None)`. |
| [`backend/run.py`](../backend/run.py) | Local Uvicorn entry point | Loads `.env` via `Settings()` and launches `uvicorn.run(..., access_log=False)`. |
| [`backend/app/core/config.py`](../backend/app/core/config.py) | Typed configuration | Pydantic `Settings` (`SecretStr` secrets, `hide_input_in_errors=True`, storage paths, provider/WhatsApp flags). |
| [`backend/app/main.py`](../backend/app/main.py) | App factory, API & middleware | Registers `/api/v1/*` routes, `identity()` Bearer auth, `limit()` POST middleware, `reserve_ai()` hosted throttle, SQLAlchemy `Record` model, and webhook handlers. |
| [`backend/app/drafting.py`](../backend/app/drafting.py) | Drafting & wording guardrails | `RULES`, `EXTRA_LINKS`, `specifications()`, deterministic `compose()` (field bounds & preview preservation check), and Gemini-only `suggest()`. |
| [`backend/app/documents.py`](../backend/app/documents.py) | Parsing, review & export | `extract()` (PyMuPDF & `python-docx`), heuristic `review()`, and `render()` (A4 DOCX via `python-docx`, A4 PDF via ReportLab `cp1252`). |
| [`backend/app/legal.py`](../backend/app/legal.py) | Curated Indian legal rules | Hardcoded `URLS`, 7 `ISSUES` outlines, `REFERENCES` section/rule allowlist, `match_issue()`, `unsupported()`, `focus()`, and `brief()`. |
| [`backend/app/retrieval.py`](../backend/app/retrieval.py) | Retrieval & AI assessment | Loads 9 passages (`nalsa.json` + `guides.json`), keyword overlap + optional `SentenceTransformer`/`ChromaDB` `index()`, `choose()`, `assess()`, and `answer()`. |
| [`backend/app/retrieval_data.py`](../backend/app/retrieval_data.py) | Template reference loader | Loads `knowledge_base/processed/guides.json` into `GUIDES`. |
| [`backend/app/provider.py`](../backend/app/provider.py) | LLM client factory | `provider()` and `client_for()` routing OpenAI SDK to Google Gemini's OpenAI-compatible endpoint or OpenAI API with `timeout=20` and `max_retries=0`. |
| [`backend/app/whatsapp.py`](../backend/app/whatsapp.py) | Webhook schema | Strict Pydantic models (`WhatsAppEvent`, `Entry`, `Change`, `Value`, `Message`) validating inbound text webhook payloads. |
| [`backend/app/templates.json`](../backend/app/templates.json) & `templates/*.txt` | Document definitions | Field definitions and deterministic text templates for the 6 supported legal draft types. |
| [`backend/app/prompts/answer.txt`](../backend/app/prompts/answer.txt) | Passage selection prompt | Instructs optional LLM selector to return only JSON `{ "ids": [...] }` from candidate passage IDs. |
| [`knowledge_base/processed/`](../knowledge_base/processed/nalsa.json) | Curated knowledge base | `nalsa.json` (3 NALSA legal aid/helpline entries) and `guides.json` (6 document-type official authority guides). |
| [`frontend/src/main.tsx`](../frontend/src/main.tsx) | React SPA workspace | Generates `sessionStorage.nyaya` Bearer token, manages Draft / Review / Ask tabs, consent checkboxes, and tab-local hosted chat history. |
| [`frontend/src/Salary.tsx`](../frontend/src/Salary.tsx) | Unpaid salary calculator | Client-side calculator using integer paise arithmetic (`paise()`, `money()`) across up to 36 monthly rows. |
| [`frontend/src/style.css`](../frontend/src/style.css) | Editorial UI stylesheet | Tailwind v4 base plus custom `#103b37` / `#f6f5ef` / `#bf8645` theme, two-column `.layout`, and `.paper` preview styling. |

---

## Dual-Mode Runtime Comparison

| Dimension | Hosted Serverless Mode (Vercel) | Local / Docker Compose Mode |
|---|---|---|
| **Entry point** | `api/service.py` (`hosted=True`) via `vercel.json` | `backend/run.py` / `backend/Dockerfile` (`hosted=False`) |
| **Frontend serving** | Static `frontend/dist` served by Vercel CDN | Mounted at `/` by FastAPI `StaticFiles(html=True)` |
| **Database & disk** | None (`engine` not initialized; `storage/` not created) | SQLite (`storage/database/nyayasetu.db`) + `storage/{uploads,generated,corrected}` |
| **Upload size limit** | `4,000,000` bytes (~4 MB, matching serverless payload limits) | `5,242,880` bytes (5 MiB) |
| **Draft / correction download** | Immediate binary `Response` with `Content-Disposition: attachment` | Saved to disk + SQLite metadata; downloaded via `GET /api/v1/documents/{key}/download` |
| **Review integrity binding** | `original_id = sha256(raw) + HMAC-SHA256(RECEIPT_SECRET, owner + sha256)` | `original_id = random 32-hex key`; digest stored in SQLite `records` table |
| **Chat history & follow-ups** | `GET /chat` returns `[]`; browser holds last 20 turns in `sessionStorage` and passes `previous` | Server persists turns in SQLite `records` (`kind="chat"`) and reads `old[-1]["question"]` |
| **Retrieval engine** | Keyword overlap + regex `ISSUES` matching (`embedding_model=None`) | Keyword overlap, or optional `SentenceTransformer` + ephemeral `ChromaDB` |
| **AI rate limiting** | 6 AI calls / 60s per warm serverless instance (`reserve_ai()`) | Unlimited AI calls (subject only to global 40 POST/min per-IP middleware) |
| **HTTP security headers** | `vercel.json`: `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`, `Referrer-Policy: no-referrer` + Vercel HSTS; API sets `Cache-Control: no-store` | API middleware sets `Cache-Control: no-store` only (no framing/nosniff/HSTS headers in FastAPI) |
| **Swagger / OpenAPI `/docs`** | Effectively unreachable (`/docs` 404 on static CDN; `/api/v1/docs` 404 on FastAPI) | Exposed at `http://127.0.0.1:8000/docs` |

---

## Security & Trust Boundaries

1. **Session Scoped Access Without Accounts:** Every browser tab mints a 64-character hex Bearer token in `sessionStorage` (`frontend/src/main.tsx`). The backend hashes the `Authorization` header with SHA-256 (`identity()`) to scope SQLite records and hosted HMAC receipts. Tokens do not authenticate users and cannot prevent automated quota exhaustion.
2. **Untrusted File Uploads:** `documents.py` validates file extensions, magic bytes (`%PDF-`, `PK`), PDF encryption and page count (`<= 40`), DOCX ZIP entry count (`<= 500`), declared uncompressed size (`<= 20 MB`), absence of `vbaProject` macros, and extracted character length (`<= 50,000`). Parsing still executes in-process without OS sandboxing.
3. **Untrusted AI Outputs & Prompt Injection Mitigations:**
   - External LLM calls happen **only** when `ENABLE_AI=true`, provider credentials match, and the client explicitly sends `consent=true`.
   - `/documents/intake` discards any extracted key-value pair unless `v in body.notes` (exact substring match) and `k in labels`.
   - `/documents/wording` enforces matching line counts, identical extracted numeric tokens, and rejects words like `section`, `article`, `rule`, `certified`, `notarised`, `notarized`, or `§`.
   - `/chat` `assess()` rejects LLM outputs containing digits, URLs, newlines, or statutory/prescriptive keywords (`section`, `rule`, `act`, `must`, `shall`, `guaranteed`, etc.), falling back cleanly to deterministic summaries.
   - All official titles and `.gov.in` / `.nic.in` links are server-owned constants in `legal.py` and `knowledge_base/processed/`.
4. **Webhook Signature Verification:** `POST /api/v1/whatsapp/webhook` verifies `X-Hub-Signature-256` against `META_APP_SECRET` using `hmac.compare_digest` before JSON parsing, and ignores non-text events and status callbacks.

For operational limits, threat assumptions, and pre-production hardening items, see [SECURITY.md](SECURITY.md).

---

## Key Architectural Decisions & Trade-offs

- **Deterministic Templates Over Free-Form LLM Drafting:** Legal document structure, headings, verification blocks, and disclaimers stay inside reviewed `.txt` templates while AI is restricted to optional intake extraction and single-passage phrasing. This eliminates structural hallucination at the cost of supporting a fixed catalog of 6 document types.
- **OpenAI SDK Compatibility Layer for Gemini (`provider.py`):** Using the `openai` Python SDK pointed at `https://generativelanguage.googleapis.com/v1beta/openai/` avoids maintaining two separate LLM client libraries while keeping provider selection explicit (`max_retries=0`, no silent cross-provider failover).
- **Stateless HMAC Receipts for Vercel (`main.py`):** Because serverless deployments lack durable local disk and SQLite state across instances, signing `owner + sha256(upload)` with `RECEIPT_SECRET` enables cross-instance `/corrections` verification without external object storage or database infrastructure.
- **Integer Paise Arithmetic in Browser (`Salary.tsx`):** Computing unpaid salary rows in integer paise avoids IEEE-754 floating-point rounding drift before copying reconciled totals into the form.
- **Compact `cp1252` PDF Renderer (`documents.py`):** ReportLab's built-in `Times-Roman` font keeps Vercel serverless bundle sizes compact (replacing `₹` with `INR`), while non-Latin / Indian script documents rely on the `python-docx` DOCX export path.
