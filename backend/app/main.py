from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.database import Base, engine, ensure_schema_migrations
from app.mcp_server import create_mcp_asgi_app, mcp
from app.routers import agent_router, auth_router, commerce_router

settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings.validate_production_security()
    Base.metadata.create_all(bind=engine)
    ensure_schema_migrations(engine)
    async with mcp.session_manager.run():
        yield


app = FastAPI(
    title="Twiggy Genie API",
    version="1.0.0",
    description="AI-Powered Food Ordering Platform with MCP Streamable HTTP & Safety Guardrails",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router.router)
app.include_router(commerce_router.router)
app.include_router(agent_router.router)


@app.get("/health")
def health():
    return {"status": "ok", "ai_provider": settings.ai_provider if settings.resolved_ai_api_key else "mock"}


mcp_asgi_app = create_mcp_asgi_app()
app.mount("/", mcp_asgi_app)
