import json
from typing import List
from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.agent import run_agent_turn
from app.auth import get_current_user
from app.database import get_db
from app.models import ChatMessage, User
from app.schemas import AgentChatRequest, AgentChatResponse

router = APIRouter(prefix="/api/agent", tags=["agent"])


@router.post("/chat", response_model=AgentChatResponse)
async def chat(
    payload: AgentChatRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return await run_agent_turn(
        db=db,
        user=current_user,
        message=payload.message,
        session_id=payload.session_id,
        confirm_high_value=payload.confirm_high_value,
        mcp_app=request.app,
        mcp_url=f"{request.base_url.scheme}://{request.base_url.netloc}/mcp",
    )


@router.post("/chat/stream")
async def chat_stream(
    payload: AgentChatRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    result = await run_agent_turn(
        db=db,
        user=current_user,
        message=payload.message,
        session_id=payload.session_id,
        confirm_high_value=payload.confirm_high_value,
        mcp_app=request.app,
        mcp_url=f"{request.base_url.scheme}://{request.base_url.netloc}/mcp",
    )

    async def event_generator():
        for tc in result["tool_calls"]:
            yield f"event: tool_call\ndata: {json.dumps(tc)}\n\n"
        words = result["reply"].split(" ")
        for idx, word in enumerate(words):
            chunk = word if idx == 0 else f" {word}"
            yield f"event: token\ndata: {json.dumps({'text': chunk})}\n\n"
        yield f"event: done\ndata: {json.dumps(result)}\n\n"

    return StreamingResponse(event_generator(), media_type="text/event-stream")


@router.get("/history")
def get_history(
    session_id: str = Query(default="default"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    msgs = (
        db.query(ChatMessage)
        .filter(ChatMessage.user_id == current_user.id, ChatMessage.session_id == session_id)
        .order_by(ChatMessage.created_at.asc())
        .all()
    )
    return [
        {
            "id": m.id,
            "role": m.role,
            "content": m.content,
            "tool_calls": m.tool_calls or [],
            "created_at": m.created_at.isoformat(),
        }
        for m in msgs
    ]
