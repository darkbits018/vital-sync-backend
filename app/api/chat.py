"""Chat API endpoints for AI Agent"""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import Dict, Any, List, Optional
from pydantic import BaseModel

from app.database import get_db
from app.dependencies import get_current_user
from app.models.user import User
from app.ai_agent.agent_service import health_agent
from app.ai_agent.langgraph_agent import langgraph_agent

# Switch between agents here:
# True  → LangGraph stateful agent (Phase 5 - follow-up resolution, stateful conversations)
# False → ReAct agent (Phase 1-3 - stable, battle-tested)
USE_LANGGRAPH = False

def get_agent():
    return langgraph_agent if USE_LANGGRAPH else health_agent


router = APIRouter(prefix="/chat", tags=["AI Chat"])


# Request/Response Models
class ChatMessageRequest(BaseModel):
    message: str
    session_id: Optional[str] = None


class ChatMessageResponse(BaseModel):
    success: bool
    response: str
    session_id: str
    execution_time_ms: Optional[int] = None
    error: Optional[str] = None


class ChatHistoryResponse(BaseModel):
    success: bool
    messages: List[Dict[str, Any]]
    session_id: str


class NewSessionResponse(BaseModel):
    success: bool
    session_id: str


@router.post("/message", response_model=ChatMessageResponse)
async def send_chat_message(
    request: ChatMessageRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    try:
        agent = get_agent()
        session_id = request.session_id
        if not session_id:
            session_id = await agent.create_session(str(current_user.id))

        result = await agent.process_message(
            session_id=session_id,
            user_id=str(current_user.id),
            message=request.message,
            db=db
        )

        return ChatMessageResponse(
            success=result["success"],
            response=result["response"],
            session_id=result["session_id"],
            execution_time_ms=result.get("execution_time_ms"),
            error=result.get("error")
        )

    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to process chat message: {str(e)}"
        )


@router.post("/session/new", response_model=NewSessionResponse)
async def create_new_session(
    current_user: User = Depends(get_current_user)
):
    try:
        session_id = await get_agent().create_session(str(current_user.id))
        return NewSessionResponse(success=True, session_id=session_id)

    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to create new session: {str(e)}"
        )


@router.get("/history/{session_id}", response_model=ChatHistoryResponse)
async def get_chat_history(
    session_id: str,
    current_user: User = Depends(get_current_user)
):
    try:
        messages = await get_agent().get_conversation_history(session_id)
        return ChatHistoryResponse(success=True, messages=messages, session_id=session_id)

    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get chat history: {str(e)}"
        )


@router.delete("/session/{session_id}")
async def end_chat_session(
    session_id: str,
    current_user: User = Depends(get_current_user)
):
    try:
        success = await get_agent().end_session(session_id)
        if success:
            return {"success": True, "message": "Session ended successfully"}
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found")

    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to end session: {str(e)}"
        )


@router.get("/suggestions")
async def get_chat_suggestions(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    try:
        suggestions = [
            "Try logging your breakfast: 'I had oatmeal with berries and nuts'",
            "Log your workout: 'I did a 30-minute cardio session'",
            "Add a supplement: 'Remind me to take vitamin D in the morning'",
            "Ask for advice: 'What should I eat for post-workout recovery?'",
            "Check your progress: 'How am I doing with my protein goals this week?'"
        ]
        return {"success": True, "suggestions": suggestions}

    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get suggestions: {str(e)}"
        )


@router.get("/stats")
async def get_agent_stats(
    current_user: User = Depends(get_current_user)
):
    try:
        stats = await get_agent().get_agent_stats()
        return {"success": True, "stats": stats, "agent": "langgraph" if USE_LANGGRAPH else "react"}

    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get agent stats: {str(e)}"
        )


class FeedbackRequest(BaseModel):
    message_id: str
    rating: str  # "up" or "down"
    comment: Optional[str] = None


@router.post("/feedback")
async def submit_feedback(
    request: FeedbackRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Submit thumbs up/down feedback on an agent response (Phase 4)"""
    try:
        from app.ai_agent.memory.learning_memory import LearningMemoryService
        learning = LearningMemoryService(db, str(current_user.id))
        learning.save_feedback(request.message_id, request.rating, request.comment or "")
        return {"success": True, "message": "Feedback saved - thanks for helping me improve!"}

    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to save feedback: {str(e)}"
        )