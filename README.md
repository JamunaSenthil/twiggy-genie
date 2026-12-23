# Twiggy Genie — AI-Powered Food Ordering Platform

Twiggy Genie is a full-stack food-ordering platform built with **FastAPI**, **SQLAlchemy** (SQLite locally and PostgreSQL in production), the **official Python MCP SDK (Streamable HTTP)**, and **React + Vite + TypeScript + Tailwind CSS**.

## Features
- **M1 Authentication & Profiles**: Signup, login, dietary preferences (`veg`, `eggetarian`, `nonveg`, `jain`), allergen blocking, city, optional `address`, budget, and `POST /api/eval/token` for isolated Bearer-token sessions.
- **M2 Commerce API**: Restaurant search (city, cuisine, veg, price band, rating, ETA), menu retrieval, cart CRUD, order preview/placement/tracking/cancellation, closed-restaurant prevention, Haversine ETA (`prep_minutes + travel_minutes`), and automatic order lifecycle simulator (`PLACED → ACCEPTED → PREPARING → OUT_FOR_DELIVERY → DELIVERED`).
- **M3 MCP Streamable HTTP Server (`/mcp`)**: Authenticated `/mcp` endpoint exposes all 8 required commerce tools (`search_restaurants`, `get_menu`, `add_to_cart`, `view_cart`, `preview_order`, `place_order`, `track_order`, `cancel_order`) plus `update_cart_item`, `clear_cart`, and `list_orders` for the agent's existing cart and order workflows.
- **M4 AI Ordering Agent**: The agent calls the mounted `/mcp` Streamable HTTP endpoint through the official MCP Python SDK client, forwarding the authenticated user's Bearer token. Supports **Deterministic Mock Mode** (default when `AI_API_KEY` is unset) and live LLM providers (`openai`, `gemini`, `anthropic`), with SSE streaming and visible MCP tool-call traces.
- **M5 Safety Guardrails**: Backend-enforced diet, allergen (including unverified/null allergen rejection), Jain, budget, >₹2,000 high-value confirmation, prompt-injection sanitization, and strict cross-user isolation.
- **M6 Automated Evaluation**: `backend/scripts/evaluate.py` runs 40 supplied intents, 2 multi-turn flows, and 3 confirmation/security checks (45 cases total), and writes JSON and Markdown reports to `eval_reports/`.
- **Food ordering UI**: Responsive restaurant and menu discovery, cuisine/search filters, food photography, live cart quantity controls, order tracking, and the visible Genie assistant. Checkout uses the existing preview and explicit-confirmation flow.
- **Licensed local food imagery**: All **3,000** dishes map to **46** unique, dish-matched `.jpg` photographs (one per base dish), and all **120** restaurants map to **120** unique, cuisine-matched `.jpg` photographs (`rest-R001.jpg`–`rest-R120.jpg`), with zero dish/restaurant overlap and cuisine-specific `.jpg` fallbacks. Full source and license records are in `frontend/public/images/food/licensed/ATTRIBUTION.md`.

## Local Setup & Execution

### 1. Backend
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
python scripts/seed.py
uvicorn app.main:app --reload --port 8000
```

### 2. Frontend
```powershell
cd frontend
npm install
npm run dev
```
Open `http://localhost:5173`.

### 3. Generate Eval Token & Connect MCP
```bash
curl -X POST http://localhost:8000/api/eval/token \
  -H "Content-Type: application/json" \
  -d '{"diet":"veg","allergens":["peanut"],"city":"Chennai","budget":500}'
```
Use the returned `token` as `Authorization: Bearer <token>` against `http://localhost:8000/mcp/`.

### 4. Run Tests, Evaluation & Production Build

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe scripts\evaluate.py
cd ..\frontend
npm run build
```

#### Evaluation modes

The evaluation mode is recorded in both generated reports:

- **Deterministic mock** (`AI_PROVIDER=mock` or no `AI_API_KEY`): exercises the real local API, commerce/MCP tool orchestration, safety checks, multi-turn state, and confirmation enforcement without external model calls. It does **not** measure live LLM accuracy or incur model cost.
- **Live LLM** (a supported provider and `AI_API_KEY` configured): sends evaluation prompts to that provider. Results and any provider usage/cost are reported separately; mock results must not be presented as live-model validation.

Latest verified run in this workspace:

- **Backend & MCP SDK tests**: 34/34 passed in the latest full `AI_PROVIDER=mock` suite run (`pytest` in 29.16s), plus `test_food_image_manifest_completeness_and_separation` (`1 passed in 6.40s`) after the 120-restaurant photo update. Includes SQLite/PostgreSQL URL selection, backward-compatible `users.address` schema migration, `MCPToolClient` / `ClientSession` over `/mcp`, agent-to-MCP tool execution, DNS rebinding protection, confirmation-ID security, independent over-budget and `> ₹2,000` high-value confirmations, `eggetarian` diet, multi-dish extraction, city override, typo normalization, cart accumulation/idempotency, read-only/preview guards, already-cancelled/delivered order rejection, and mocked HTTP tool-call dispatch for `openai`, `gemini`, and `anthropic`.
- **M6 deterministic mock evaluation (prior snapshot)**: 45/45 passed (100.0%), 0 constraint violations; 40 dataset intents + 2 multi-turn flows + 3 security checks. Average 5.43 tool calls/turn and 233.02 ms/turn over authenticated `/mcp`. **These results are from an earlier deterministic mock mode (`AI_PROVIDER=mock`) run prior to the latest logging, read-only guard, cancellation, address, and image-manifest updates, and are not live LLM evaluation.**
- **Food image assets**: 174 unique licensed `.jpg` food photographs in `frontend/public/images/food/licensed/` (`46` base dish photos covering all 3,000 dishes, `120` unique restaurant photos covering all 120 restaurants, and `8` cuisine fallback photos) with verified HTTP 200 loading in `vite preview`.
- **Frontend production build**: passed (`tsc -b && vite build` in 15.63s).
- **Responsive browser rendering**: `NOT TESTED` in automated Chrome DevTools in this environment (`DevToolsActivePort` not enabled); responsive CSS grids and mobile drawer are implemented for `360px`, `390px`, `768px`, `1366px`, `1600px`, and `1920px`.
- Full per-case results: [eval_reports/eval_report.md](./eval_reports/eval_report.md) and [eval_reports/eval_report.json](./eval_reports/eval_report.json).

## Docker Deployment
```bash
cp .env.example .env
# Set ENVIRONMENT=production, a strong SECRET_KEY (>=16 chars), and MCP_ALLOWED_HOSTS / MCP_ALLOWED_ORIGINS
docker compose up --build -d
```
- Frontend: `http://localhost:3000` (proxies `/api`, `/mcp`, `/health` to backend)
- Backend API & MCP: `http://localhost:8000`
- Persistent database stored in Docker volume `twiggy_data` (`/data/twiggy_genie.db`).
- SQLite remains the local default. PostgreSQL URLs (`postgresql://`, `postgres://`, or `postgresql+psycopg://`) use the declared Psycopg 3 driver.
- Set a unique, strong `SECRET_KEY` and production-appropriate `CORS_ORIGINS`, `MCP_ALLOWED_HOSTS`, and `MCP_ALLOWED_ORIGINS` before deployment. Keep `.env` and provider API keys out of source control and submission archives.

## Zero-Cost Initial Hosting (Render Free + Neon Free)

This deployment uses a **Render Free Static Site** for the frontend, a **Render Free Web Service** for the Dockerized API/MCP server, and **Neon Free PostgreSQL** for persistent application data. Render's free web service can sleep while idle; Neon remains the database. Free-tier limits and availability are provider-controlled and can change. Select only Free plans and do not enable paid add-ons; if a dashboard requests payment or offers a paid upgrade, stop before confirming it.

### Create the Neon database

1. Sign up at [Neon Console](https://console.neon.tech) and create a project on the Free plan. Choose a region near the Render backend when available.
2. In the project dashboard, create or use the default database and copy its **pooled** connection string. Keep it private; do not commit it, paste it into chat, or put it in a frontend variable.
3. Use the connection string as the Render backend's `DATABASE_URL`. The backend accepts Neon `postgresql://`/`postgres://` URLs and selects Psycopg 3; retain Neon’s `sslmode=require` and other query parameters.

### Configure the Render backend

- Connect this GitHub repository and select **Free Web Service**, Docker runtime, repository root as the build context, and `backend/Dockerfile` as the Dockerfile path. Leave the root directory blank and set health check path to `/health`.
- Set these environment variables in the Render dashboard only:
  - `ENVIRONMENT=production`
  - `DATABASE_URL` = the private Neon pooled connection string
  - `SECRET_KEY` = generate a unique strong value in Render (never use the example placeholder)
  - `AI_PROVIDER=mock` (no AI key is required for the deterministic provider)
  - `CORS_ORIGINS=https://<frontend-service>.onrender.com`
  - `MCP_ALLOWED_HOSTS=<backend-service>.onrender.com`
  - `MCP_ALLOWED_ORIGINS=https://<frontend-service>.onrender.com`
- Render supplies `PORT`; the container binds Uvicorn to `0.0.0.0` and uses that value. Render provides HTTPS for the public service. The authenticated Streamable HTTP endpoint remains `/mcp`.
- Container startup creates the SQLAlchemy schema and runs the dataset seed script. Seeding preserves IDs and skips records already present, so restarts do not duplicate restaurants or dishes. User, cart, and order data live in Neon, not the Render container filesystem.

### Configure the Render frontend

- Create a **Free Static Site** from the same repository with root directory `frontend`, build command `npm ci && npm run build`, and publish directory `dist`.
- Set `VITE_API_BASE_URL=https://<backend-service>.onrender.com` as a build environment variable. Replace the placeholders with the actual Render service domains.
- After both service domains are known, make sure the backend's `CORS_ORIGINS` and `MCP_ALLOWED_ORIGINS` exactly include the frontend origin, and `MCP_ALLOWED_HOSTS` includes the backend host. Save changes and redeploy if needed.

The application is not considered deployed until the public HTTPS URLs, authentication, commerce workflow, database persistence across a backend restart, and authenticated MCP tools have been tested. Do not add a Render PostgreSQL service; this setup uses Neon for persistent PostgreSQL.
