# Vertex AI Provider Integration Plan

**Status:** Parked by owner on 2026-12-03 — designed but not approved; do not implement until the owner reopens it. (by Antigravity)

**Created:** 2026-12-02

## Problem and Scope

Integrate Google Cloud Vertex AI as a multi-capability provider in Yuralume's Provider Keys system. Vertex AI offers text generation, image generation, and video generation through a unified API surface with credential consolidation.

**Primary use cases (prioritized):**
1. **LLM Chat (Generative AI - text)** — Use Vertex AI as an alternative LLM provider for character chat and system tasks
2. **Image Generation (Imagen 3)** — Use Vertex AI's Imagen for character image generation
3. **Video Generation** — Use Vertex AI's video generation (when available) for character videos
4. **TTS/Speech** — Voice generation (future, lower priority)

## Boundaries and Immutable Data

- **No existing characters, chats, media, or settings modified** during integration.
- **No auto-migration** of existing providers or connections to Vertex AI; it is strictly a new optional provider.
- **No changes to auth system** — Vertex AI uses Google Cloud service account credentials, stored encrypted like other BYOK providers.
- **Backward compatible** — Existing OpenAI, MiniMax, Elevenlabs, etc. remain untouched.
- **No breaking prompt changes** — System and feature prompts remain neutral to provider selection.

## Affected Components

### 1. Backend Registration Layer
- **New files:**
  - `src/kokoro_link/infrastructure/llm/vertex_ai_provider.py` — LLM adapter for Generative AI text
  - `src/kokoro_link/infrastructure/image/vertex_ai_imagen_provider.py` — Imagen adapter
  - `src/kokoro_link/infrastructure/video/vertex_ai_video_provider.py` — Video adapter (stub if unavailable)
  - `src/kokoro_link/bootstrap/vertex_ai_builders.py` — Provider builders for each capability
  
- **Modified files:**
  - `src/kokoro_link/bootstrap/container.py` — Register Vertex AI adapters in DI
  - `src/kokoro_link/api/routes/admin_providers.py` — Add Vertex AI to provider catalog
  - `src/kokoro_link/contracts/provider_settings.py` — Add Vertex AI-specific field specs (project ID, region, model variants)

### 2. Provider Catalog
Vertex AI will appear in the catalog with:
- **Provider name:** `google_vertex_ai`
- **Display name:** "Google Vertex AI"
- **Logo/icon:** Google Cloud branding
- **Capabilities:** `llm_chat`, `image_generation`, `video_generation` (declared separately per connection)
- **Credential type:** Service account JSON (similar to but distinct from Google Cloud API keys)
- **Config fields:**
  - `project_id` (extracted from JSON, non-secret) — Google Cloud project ID
  - `llm_model_id` (optional, non-secret) — Override default LLM model (defaults to `gemini-3.8-flash`)
  - `image_model_id` (optional, non-secret) — Override Imagen model
  - `service_account_json` (required, **encrypted**) — Service account credentials (JSON key file; `project_id` extracted automatically)
- **Endpoint:** Always uses global endpoint (`locations/global/endpoints/googleaiplatform.googleapis.com`); no per-connection region configuration needed

### 3. Frontend Admin UI
- Extend `ProviderSettingsAdminPage.vue` to render Vertex AI-specific fields
- Add field validators for GCP project ID format, service account JSON parsing
- Add "Test connection" button that validates credentials and lists available models
- Localized labels and hints for all new fields

### 4. Connection Resolution
When a feature or character requests an LLM/image/video provider:
- `active_llm_provider.py` — Will check available Vertex AI LLM connections
- `active_image_provider.py` — Will check available Vertex AI image connections  
- `active_video_provider.py` — Will check available Vertex AI video connections
- Selection precedence unchanged; provider choice is per-character and per-feature config, not automatic

## Implementation Checklist

### Phase 1: LLM Provider (Core)
- [ ] Create `vertex_ai_provider.py` LLM adapter
  - [ ] Auth: load service account JSON, extract project_id, obtain OAuth token (via `google-auth` library)
  - [ ] Endpoint: use global endpoint (`locations/global/endpoints/googleaiplatform.googleapis.com`)
  - [ ] Request adapter: format prompt, map context window, handle streaming
  - [ ] Response adapter: parse Generative AI response, extract text, handle errors
  - [ ] Support `gemini-3.8-flash` (default), `gemini-3.1-pro`, `gemini-2.0-flash` model variants
  - [ ] Error handling: auth failure (invalid credentials/permissions), quota exceeded, rate limits, model unavailable
- [ ] Create `vertex_ai_builders.py` with `build_vertex_ai_llm_provider()`
  - [ ] Parse service account JSON, extract project_id
  - [ ] Initialize Vertex AI client using google-auth and global endpoint
- [ ] Register in `container.py` DI under `ActiveLLMProviderPort`
- [ ] Add to admin provider catalog with field specs
- [ ] Frontend: add Vertex AI option to provider dropdown, render fields (JSON paste only, no region input)
- [ ] Tests: mock API, verify auth/project extraction, format/parse, error cases
- [ ] Docs: add `docs/atlas/change-map.md` entry for LLM provider changes

### Phase 2: Image Provider
- [ ] Create `vertex_ai_imagen_provider.py` image adapter
  - [ ] Request: character appearance → Imagen prompt engineering
  - [ ] Response: handle async job, poll until complete, fetch result
  - [ ] Support image size, quality settings matching Imagen API
  - [ ] Retry logic and timeout handling
- [ ] Builder and DI registration
- [ ] Frontend: add Vertex AI to image provider options
- [ ] Tests: mock Imagen API, verify prompt formatting, polling
- [ ] Docs update

### Phase 3: Video Provider (Future)
- [ ] Create stub `vertex_ai_video_provider.py` (or skip if Vertex AI video isn't ready)
- [ ] Conditional registration based on feature flag
- [ ] Admin field for video model selection when available

### Phase 4: Testing & Validation
- [ ] Unit tests: auth, payload formatting, response parsing, error handling
- [ ] Integration test: real credentials in isolated test project (with owner approval)
- [ ] Smoke test: list providers catalog, create connection, test connection, run sample query
- [ ] No production deployment without explicit owner approval

### Phase 5: Documentation & Atlas
- [ ] `docs/atlas/change-map.md` — Add "Vertex AI provider registration" row
- [ ] `docs/atlas/domains/chat.md` or `domains/providers.md` — Document provider selection flow
- [ ] Update `FORK_DELTA.md` if Vertex AI becomes a fork-only feature (likely status: `KEEP`)
- [ ] Update `UPDATE_PROGRESS_LOG.md` after each phase completion

## Migration & Deployment

**For initial release:**
- **No existing provider migration** — Vertex AI is opt-in; existing characters stay on their current providers
- **Coolify secret setup:**
  - Generate/obtain a GCP service account JSON
  - Add to Coolify environment as an encrypted secret (not in source)
  - Pass to app role at runtime via `VERTEX_AI_SERVICE_ACCOUNT` or similar
- **Rolling deployment:** Standard app role redeploy after image publication
- **Rollback:** Remove Vertex AI connections from admin UI, existing characters unaffected

## Verification and Deployment

**Pre-deployment checklist:**
- [ ] All unit/integration tests pass
- [ ] Admin UI renders Vertex AI fields correctly, frontend build succeeds
- [ ] Real credential test (isolated GCP project) succeeds
- [ ] Existing providers unaffected (chat with OpenAI/Claude still works)
- [ ] Provider catalog loads and displays Vertex AI
- [ ] Error cases (bad credentials, quota exceeded) display user-friendly messages
- [ ] Docs and atlas updated

**Deployment steps (after approval):**
1. Push source changes to `local/customizations`
2. GitHub Actions publishes immutable image digest
3. Owner resolves digest in Coolify
4. Redeploy four app roles (`app`, `coordinator`, `worker`, `connector`)
5. Verify: health check, catalog loads, test connection succeeds, representative queries work
6. Document release in `UPDATE_PROGRESS_LOG.md`

## Technical Debt & Future Work

- **Vertex AI SDK updates:** Requires regular review of Google's Python client library for breaking changes
- **Model variant tracking:** Maintain list of available Gemini model IDs as they evolve
- **Cost monitoring:** Add observability hook to track Vertex AI API calls and tokens (similar to existing provider instrumentation)
- **Vision/multimodal support:** Vertex AI supports image inputs; extend LLM adapter if character visual context is needed in future
- **Audio/TTS:** Revisit once Google's speech synthesis is integrated into Vertex AI platform

## Field Specifications

### For Provider Catalog

| Field | Type | Required | Default | Validation |
|---|---|---|---|---|
| `service_account_json` | secret | Yes | — | Valid JSON, contains `private_key`, `client_email`, `project_id` |
| `llm_model_id` | string | No | `gemini-3.8-flash` | Model ID recognized by Generative AI API (e.g., `gemini-3.1-pro`) |
| `image_model_id` | string | No | `imagen-3.0-fast-generate-001` | Valid Imagen model identifier |

### Frontend Locales
- `admin.providerSettings.googleVertexAi.label` → "Vertex AI"
- `admin.providerSettings.googleVertexAi.serviceAccountHint` → "Service account JSON (paste entire file; project ID will be extracted automatically)"
- `admin.providerSettings.googleVertexAi.llmModelIdHint` → "Override model (defaults to gemini-3.8-flash)"
- `admin.providerSettings.googleVertexAi.imageModelIdHint` → "Override Imagen model"
- ... etc.

## References & External Resources

- **Vertex AI Generative AI API:** https://cloud.google.com/vertex-ai/docs/generative-ai/text
- **Gemini 3.8 Flash Model:** https://ai.google.dev/gemini-api/docs/models/gemini-3.8-flash (latest as of Dec 2026)
- **Generative AI Python SDK:** https://cloud.google.com/vertex-ai/generative-ai/docs/reference/python/latest/vertexai.generative_models (vertexai package v1.153.1+)
- **Google Auth Python:** https://google-auth.readthedocs.io/ (for service account authentication)
- **Service Account Setup:** https://medium.com/@lilianli1922/authenticating-vertex-ai-gemini-api-calls-in-python-using-service-accounts-without-gcloud-cli-e17203995ff1
- **Global Endpoint:** Vertex AI Generative AI models (including Gemini 3.8 Flash) use global endpoint only; regional endpoints are not supported (see https://cloud.google.com/vertex-ai/generative-ai/docs/learn/locations)
- **Existing provider examples in codebase:**
  - OpenAI LLM: `src/kokoro_link/infrastructure/llm/openai_provider.py`
  - Elevenlabs image: `src/kokoro_link/infrastructure/image/elevenlabs_provider.py`
  - Video adapters: `src/kokoro_link/infrastructure/video/*.py`

## Open Questions for Owner Approval

1. **Priority:** Should LLM be the first phase, or is image generation more urgent?
2. **Cost monitoring:** Do you want real-time Vertex AI token/call tracking in diagnostics?
3. **Model variants:** Any preference for default Gemini version (2.0-flash vs 1.5-pro)?
4. **Testing scope:** Should integration tests use a real GCP project, or mock only?
5. **User-facing names:** Any branding preference? ("Vertex AI", "Google AI", "Gemini"?)
6. **Rollback plan:** Keep old provider connections even if Vertex AI becomes primary?

---

## Owner Decisions (Confirmed 2026-12-02)

| Question | Decision | Rationale |
|---|---|---|
| Phasing priority | **Phase 1: LLM** | Core capability; image/video follow |
| Cost tracking | **Yes** | Add Vertex AI token/call observability alongside existing providers |
| Default Gemini model | **Gemini 3.8 Flash** | Latest workhorse model as of September 2026; best performance/cost ratio |
| Integration testing | **Real GCP project** | Verify auth, endpoint, model availability in isolated test project |
| User-facing branding | **"Vertex AI"** | Used throughout UI and documentation |
| Region configuration | **Hardcode to global** | Service account JSON contains only `project_id`; no region input field. Endpoint always uses global (required for Gemini 3.8 Flash) |

---

**Approval Status:** ✅ **APPROVED.** All decisions confirmed. Ready to implement Phase 1 (LLM provider).

---

**Approval Status:** ⏳ Awaiting owner review and answers to open questions.
