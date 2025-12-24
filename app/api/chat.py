"""Chat API endpoints for AI Agent"""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import Dict, Any, List, Optional
from pydantic import BaseModel

from app.database import get_db
from app.dependencies import get_current_user
from app.models.user import User
from app.ai_agent.agent_service import health_agent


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
    """
    Send a message to the AI agent and get a response
    
    This endpoint processes natural language messages and can:
    - Log meals from descriptions like "I ate 2 egg omelette for breakfast"
    - Log workouts from descriptions like "I had a great leg day with squats and lunges"
    - Add medicines from descriptions like "remind me to take omega 3 after lunch"
    - Answer questions about nutrition, fitness, and health
    """
    try:
        # Create new session if not provided
        session_id = request.session_id
        if not session_id:
            session_id = await health_agent.create_session(str(current_user.id))
        
        # Process the message
        result = await health_agent.process_message(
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
    """
    Create a new chat session
    
    Each session maintains conversation context and memory.
    Use this to start a fresh conversation.
    """
    try:
        session_id = await health_agent.create_session(str(current_user.id))
        
        return NewSessionResponse(
            success=True,
            session_id=session_id
        )
        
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
    """
    Get conversation history for a specific session
    
    Returns all messages in the conversation with timestamps.
    """
    try:
        messages = await health_agent.get_conversation_history(session_id)
        
        return ChatHistoryResponse(
            success=True,
            messages=messages,
            session_id=session_id
        )
        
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
    """
    End a chat session and clean up memory
    
    This will delete the conversation history and free up memory.
    """
    try:
        success = await health_agent.end_session(session_id)
        
        if success:
            return {"success": True, "message": "Session ended successfully"}
        else:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Session not found"
            )
            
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
    """
    Get AI-generated suggestions based on user's recent activity
    
    Returns personalized suggestions for meals, workouts, or health tips.
    """
    try:
        # This is a placeholder - in Phase 2 we'll implement intelligent suggestions
        suggestions = [
            "Try logging your breakfast: 'I had oatmeal with berries and nuts'",
            "Log your workout: 'I did a 30-minute cardio session'",
            "Add a supplement: 'Remind me to take vitamin D in the morning'",
            "Ask for advice: 'What should I eat for post-workout recovery?'",
            "Check your progress: 'How am I doing with my protein goals this week?'"
        ]
        
        return {
            "success": True,
            "suggestions": suggestions,
            "message": "Here are some things you can try asking me:"
        }
        
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get suggestions: {str(e)}"
        )


@router.get("/stats")
async def get_agent_stats(
    current_user: User = Depends(get_current_user)
):
    """
    Get AI agent usage statistics (admin/debug endpoint)
    
    Returns information about active sessions, memory usage, etc.
    """
    try:
        stats = await health_agent.get_agent_stats()
        
        return {
            "success": True,
            "stats": stats
        }
        
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get agent stats: {str(e)}"
        )