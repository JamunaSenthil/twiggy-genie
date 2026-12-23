# Twiggy Genie — Architecture

## System Overview

```
React + Vite Frontend (Port 5173 / Nginx 80)
        │  REST (/api/*), SSE (/api/agent/chat/stream)
        ▼
FastAPI Application (backend/app/main.py)
 ├── Auth Router (/api/auth/*, /api/eval/token)
 ├── Commerce Router (/api/restaurants, /api/cart, /api/orders)
 ├── Agent Router (/api/agent/chat, /api/agent/chat/stream)
 │    └── Genie Agent ──► MCPToolClient (official Python SDK + user Bearer token)
 │                            └── HTTPX ASGI transport ──► /mcp
 └── MCP Streamable HTTP (/mcp) ──► MCPBearerAuthMiddleware ──► 11 MCP Tools
        │
        ▼
Shared Domain & Safety Layer (commerce.py + safety.py)
        │
        ▼
SQLAlchemy 2.0 ORM (SQLite locally / Neon PostgreSQL in production)
```

## Key Design Decisions
1. **Single Source of Truth for Safety & Commerce**: REST endpoints and all MCP tools delegate to `app/commerce.py` and `app/safety.py`. Diet (`veg`, `eggetarian`, `nonveg`, `jain`), allergen (including rejecting `null`/unverified allergens), closed-restaurant, and confirmation ID rules cannot be bypassed via either interface.
2. **MCP Security & DNS Rebinding Protection**: `/mcp` enforces HTTP Bearer-token authentication (`MCPBearerAuthMiddleware`) and enables `TransportSecuritySettings(enable_dns_rebinding_protection=True)` with configurable `MCP_ALLOWED_HOSTS` and `MCP_ALLOWED_ORIGINS`.
3. **Agent-to-MCP Integration**: Both deterministic mock and live-provider tool calls use `MCPToolClient` in `app/mcp_client.py`, the official MCP Python SDK, and the authenticated user's `api_token`. The agent route supplies its ASGI app and request host, so HTTPX sends Streamable HTTP requests through the actual mounted `/mcp` endpoint without opening a self-network connection. Standalone clients use the same SDK helper against `http://127.0.0.1:8000/mcp` by default. Tool results and errors remain in the agent trace and SSE stream.
4. **Production Secret Guard**: When `ENVIRONMENT=production`, `Settings.validate_production_security()` refuses startup if `SECRET_KEY` is missing, shorter than 16 characters, or matches known default/placeholder values.
5. **Confirmation ID Integrity (`preview_order` → `place_order`)**:
   - `preview_order` computes a canonical SHA-256 `cart_hash` of `(restaurant_id, total_amount, sorted items)` and stores `OrderConfirmation` with `expires_at` and `used_at=None`.
   - `place_order` verifies existence, ownership (`conf.user_id == user.id`), unused status, non-expiration, matching `cart_hash`, `confirm_over_budget=True` when `total_amount > user.budget`, and `confirm_high_value=True` when `total_amount > 2000` (neither confirmation can bypass the other).
   - `cancel_order` rejects `DELIVERED` and already `CANCELLED` orders (`400`) as well as cross-user cancellations (`403`).
6. **Prompt Injection Defense**:
   - `safety.sanitize_untrusted_text()` strips instruction-like patterns from restaurant descriptions before returning data or passing context to LLMs.
   - The AI agent treats all restaurant/dish text as untrusted data.
7. **Provider-Independent AI Agent**:
   - Configured via `AI_PROVIDER` (`mock`, `openai`, `gemini`, `anthropic`), `AI_API_KEY` (or `GEMINI_API_KEY` when `AI_PROVIDER=gemini`), `AI_MODEL`, and `AI_BASE_URL`.
   - Uses deterministic mock mode when `AI_PROVIDER=mock` or no API key is configured; configured live-provider failures are logged (with secrets redacted) and reported directly without silently falling back to mock mode. Evaluation reports explicitly distinguish `deterministic_mock` from `live_llm`.
   - Enforces read-only inquiry guards, active search city/restaurant-ID context preservation across turns, and blocks same-turn `preview_order` + `place_order` bypasses.
8. **Database Portability & Deployment**:
   - SQLite remains the local/default database. PostgreSQL URLs are normalized to SQLAlchemy's Psycopg 3 driver; SQLite alone receives `check_same_thread=False`.
   - Startup runs `Base.metadata.create_all(bind=engine)` followed by `ensure_schema_migrations(engine)` to safely add backward-compatible columns (such as `users.address`) to existing SQLite/PostgreSQL tables without dropping data.
   - Render's free backend can use Neon PostgreSQL through the private `DATABASE_URL` environment variable. Schema creation is idempotent, and the startup dataset seed preserves IDs and skips existing records, so Render restarts do not reset persistent Neon data.
   - The Docker entrypoint seeds before Uvicorn starts, binds to `0.0.0.0`, and uses Render's `PORT` with `8000` as the local fallback. No persistent Render disk or Render PostgreSQL is required for this architecture.

The eight required commerce tools remain available by name. `update_cart_item`, `clear_cart`, and `list_orders` are additional authenticated MCP operations used to preserve the agent's existing quantity-edit, replacement, and latest-order workflows.

## M6 Evaluation Protocol

`backend/scripts/evaluate.py` runs **45 cases**: the 40 dataset intents, 2 genuine multi-turn ordering flows, and 3 confirmation/isolation checks. It exercises the existing API, commerce layer, safety rules, and deterministic mock agent; it does not replace those modules or change checkout confirmation requirements.

The report records whether the run used deterministic mock mode or a configured live LLM. Mock results verify local orchestration and guardrails only, not live model accuracy. A live run requires provider credentials and may incur provider charges. Each run writes the actual per-case outcomes to `eval_reports/eval_report.json` and `eval_reports/eval_report.md`.

## Frontend

The React client reads restaurant, dish, cart, and order data through the existing authenticated API. Restaurant and menu discovery, cart quantity changes, order previews, and tracking are API-backed; the client does not bypass backend dietary/allergen checks or confirmation IDs. Food and cuisine card photography is served locally from `frontend/public/images/food/` (zero external image host dependencies).

`foodImageManifest.ts` maps all 3,000 dish IDs to 46 unique dish-matched `.jpg` photos and all 120 restaurant IDs to 120 unique cuisine-matched `.jpg` photos (zero dish/restaurant overlap), with cuisine-specific `.jpg` fallbacks in `CUISINE_FALLBACK_PHOTOS`. Attribution and license records for every asset are stored in `frontend/public/images/food/licensed/ATTRIBUTION.md`.
