"""Redis-based memory management for AI Agent"""
import json
import redis
from typing import List, Dict, Any, Optional
from datetime import datetime, timedelta
from uuid import UUID

from ..config import ai_config


class RedisMemoryManager:
    """Manages conversation memory and session state in Redis"""
    
    def __init__(self):
        self.redis_client = redis.Redis(
            host=ai_config.redis_host,
            port=ai_config.redis_port,
            db=ai_config.redis_db,
            password=ai_config.redis_password,
            decode_responses=True
        )
    
    def _get_session_key(self, session_id: str) -> str:
        """Generate Redis key for session"""
        return f"agent:session:{session_id}"
    
    def _get_conversation_key(self, session_id: str) -> str:
        """Generate Redis key for conversation history"""
        return f"agent:conversation:{session_id}"
    
    def _get_user_context_key(self, user_id: str) -> str:
        """Generate Redis key for user context"""
        return f"agent:user:{user_id}:context"
    
    def create_session(self, user_id: str, session_id: str) -> Dict[str, Any]:
        """Create a new agent session"""
        session_data = {
            "session_id": session_id,
            "user_id": user_id,
            "created_at": datetime.utcnow().isoformat(),
            "last_activity": datetime.utcnow().isoformat(),
            "message_count": 0,
            "context": {}
        }
        
        session_key = self._get_session_key(session_id)
        self.redis_client.setex(
            session_key,
            timedelta(minutes=ai_config.session_timeout_minutes),
            json.dumps(session_data)
        )
        
        return session_data
    
    def get_session(self, session_id: str) -> Optional[Dict[str, Any]]:
        """Get session data"""
        session_key = self._get_session_key(session_id)
        session_data = self.redis_client.get(session_key)
        
        if session_data:
            return json.loads(session_data)
        return None
    
    def update_session_activity(self, session_id: str) -> bool:
        """Update session last activity timestamp"""
        session = self.get_session(session_id)
        if not session:
            return False
        
        session["last_activity"] = datetime.utcnow().isoformat()
        session["message_count"] += 1
        
        session_key = self._get_session_key(session_id)
        self.redis_client.setex(
            session_key,
            timedelta(minutes=ai_config.session_timeout_minutes),
            json.dumps(session)
        )
        
        return True
    
    def add_message_to_conversation(
        self, 
        session_id: str, 
        role: str, 
        content: str,
        metadata: Optional[Dict[str, Any]] = None
    ) -> bool:
        """Add a message to conversation history"""
        message = {
            "role": role,  # 'user', 'assistant', 'system'
            "content": content,
            "timestamp": datetime.utcnow().isoformat(),
            "metadata": metadata or {}
        }
        
        conversation_key = self._get_conversation_key(session_id)
        
        # Add message to list
        self.redis_client.lpush(conversation_key, json.dumps(message))
        
        # Keep only the last N messages
        self.redis_client.ltrim(conversation_key, 0, ai_config.max_conversation_history - 1)
        
        # Set expiration
        self.redis_client.expire(
            conversation_key, 
            timedelta(minutes=ai_config.session_timeout_minutes)
        )
        
        return True
    
    def get_conversation_history(self, session_id: str) -> List[Dict[str, Any]]:
        """Get conversation history for a session"""
        conversation_key = self._get_conversation_key(session_id)
        messages = self.redis_client.lrange(conversation_key, 0, -1)
        
        # Reverse to get chronological order (oldest first)
        conversation = []
        for msg in reversed(messages):
            conversation.append(json.loads(msg))
        
        return conversation
    
    def set_user_context(self, user_id: str, context: Dict[str, Any]) -> bool:
        """Set user context (preferences, profile, etc.)"""
        context_key = self._get_user_context_key(user_id)
        context["updated_at"] = datetime.utcnow().isoformat()
        
        self.redis_client.setex(
            context_key,
            timedelta(hours=24),  # User context expires after 24 hours
            json.dumps(context)
        )
        
        return True
    
    def get_user_context(self, user_id: str) -> Optional[Dict[str, Any]]:
        """Get user context"""
        context_key = self._get_user_context_key(user_id)
        context_data = self.redis_client.get(context_key)
        
        if context_data:
            return json.loads(context_data)
        return None
    
    def update_user_context(self, user_id: str, updates: Dict[str, Any]) -> bool:
        """Update specific fields in user context"""
        context = self.get_user_context(user_id) or {}
        context.update(updates)
        return self.set_user_context(user_id, context)
    
    def delete_session(self, session_id: str) -> bool:
        """Delete a session and its conversation history"""
        session_key = self._get_session_key(session_id)
        conversation_key = self._get_conversation_key(session_id)
        
        deleted_count = self.redis_client.delete(session_key, conversation_key)
        return deleted_count > 0
    
    def cleanup_expired_sessions(self) -> int:
        """Clean up expired sessions (called by background task)"""
        # Redis handles expiration automatically, but we can scan for cleanup
        pattern = "agent:session:*"
        expired_count = 0
        
        for key in self.redis_client.scan_iter(match=pattern):
            if not self.redis_client.exists(key):
                expired_count += 1
        
        return expired_count
    
    def get_session_stats(self) -> Dict[str, Any]:
        """Get memory usage statistics"""
        session_count = len(list(self.redis_client.scan_iter(match="agent:session:*")))
        conversation_count = len(list(self.redis_client.scan_iter(match="agent:conversation:*")))
        user_context_count = len(list(self.redis_client.scan_iter(match="agent:user:*:context")))
        
        return {
            "active_sessions": session_count,
            "active_conversations": conversation_count,
            "cached_user_contexts": user_context_count,
            "redis_info": self.redis_client.info("memory")
        }

    # -------------------------------------------------------------------------
    # Preference Persistence (#6)
    # -------------------------------------------------------------------------

    def _get_preferences_key(self, user_id: str) -> str:
        return f"agent:user:{user_id}:preferences"

    def _get_followup_key(self, session_id: str) -> str:
        return f"agent:session:{session_id}:pending_followup"

    def save_preference(self, user_id: str, key: str, value: Any) -> bool:
        """Persist a user preference (survives across sessions)"""
        prefs_key = self._get_preferences_key(user_id)
        prefs = self.get_preferences(user_id)
        prefs[key] = {"value": value, "updated_at": datetime.utcnow().isoformat()}
        self.redis_client.set(prefs_key, json.dumps(prefs))  # No expiry - permanent
        return True

    def get_preferences(self, user_id: str) -> Dict[str, Any]:
        """Load all persisted preferences for a user"""
        prefs_key = self._get_preferences_key(user_id)
        data = self.redis_client.get(prefs_key)
        return json.loads(data) if data else {}

    def get_preferences_as_prompt_text(self, user_id: str) -> str:
        """Format preferences as a string to inject into agent prompt"""
        prefs = self.get_preferences(user_id)
        if not prefs:
            return ""
        lines = ["User preferences (remember these):"]
        for key, entry in prefs.items():
            lines.append(f"- {key.replace('_', ' ')}: {entry['value']}")
        return "\n".join(lines)

    # -------------------------------------------------------------------------
    # Multi-turn Follow-up State (#5 - partial, Redis side)
    # -------------------------------------------------------------------------

    def set_pending_followup(self, session_id: str, question: str, context: Dict[str, Any]) -> bool:
        """Store a pending follow-up question for the next message"""
        followup_key = self._get_followup_key(session_id)
        data = {
            "question": question,
            "context": context,
            "created_at": datetime.utcnow().isoformat()
        }
        self.redis_client.setex(followup_key, timedelta(minutes=10), json.dumps(data))
        return True

    def get_pending_followup(self, session_id: str) -> Optional[Dict[str, Any]]:
        """Get and clear the pending follow-up for a session"""
        followup_key = self._get_followup_key(session_id)
        data = self.redis_client.get(followup_key)
        if data:
            self.redis_client.delete(followup_key)
            return json.loads(data)
        return None