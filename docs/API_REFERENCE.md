# HTTP API

Prefix all paths with /api/v1. See /docs for interactive schemas. The browser sends Authorization with Bearer followed by a random 64-character lowercase hex session token on protected routes.

| Method | Path | Purpose |
|---|---|---|
| GET | /provider | Configured AI provider name or null. Does not authenticate credentials. |
| GET / HEAD | /health | Public liveness check (`HEAD` supported for uptime monitors) |
| GET | /documents/types | Six approved definitions, required fields and sources |
| POST | /documents/intake | Suggest fields from consented fictional notes |
| POST | /documents/generate | Preview with type_id and fields. Include preview, format, and optional `allow_preview_edits` for export |
| GET | /documents/{key}/download | Download an owned draft |
| POST | /analysis?type_id=... | Multipart file field named file |
| POST | /corrections | Supply original_id, text, confirm true, format, and optional `type_id` |
| GET | /chat | Latest 20 exchanges in session |
| POST | /chat | Question, optional `previous`, `case_state`, and `consent` |
| POST | /feedback | Privacy-safe structured vote (`rating`: `up`/`down`, `topic`, `reason`, hashed query) |
| GET | /feedback | Aggregate feedback counts (`total`, `up`, `down`, `by_reason`) |
| GET / POST | /whatsapp/webhook | Verification challenge (`^[A-Za-z0-9._-]{1,256}$`) and signed events |

GET /documents/types supplies optional fields, a narrative label, a review reminder and optional reference link per type. Send optional values in fields. Maximum 4,000 characters per field and 22,000 in total.

POST /documents/wording accepts type_id, text and consent set to true. It supports any configured AI provider (`Gemini` or `OpenAI`). HTTP 409 indicates unavailable configuration. HTTP 422 covers invalid input, rejected output or unsuccessful service responses. Preview and export remain available locally.

POST /chat keeps answer, mode and sources for existing clients. A supported issue also returns topic, issue, `case_state`, `retrieval` metadata, and sections with heading and text, plus `context` when the previous turn supplied the topic. Ambiguous multi-topic queries return `candidates` for one-click disambiguation. consent defaults to false.

Hosted mode adds hosted=true to GET /provider. Export POSTs return attachments directly. Review returns a versioned expiring HMAC-SHA256 receipt (`v1.<type_id>.<sha256>.<exp>.<mac>`) as `original_id`. GET /chat returns an empty list, and POST /chat accepts `previous` and `case_state`. WhatsApp verification requires `WHATSAPP_VERIFY_TOKEN`. Replies separately require `ENABLE_WHATSAPP` and Meta credentials.
