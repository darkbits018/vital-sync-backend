"""AI Agent Configuration"""
import os
from typing import Optional
from pydantic import BaseSettings


class AIAgentConfig(BaseSettings):
    """Configuration for AI Agent"""
    
    # Groq API Configuration
    groq_api_key: str = os.getenv("GROQ_API_KEY", "")
    groq_model: str = "mixtral-8x7b-32768"  # Fast and capable model
    
    # Redis Configuration for Memory
    redis_host: str = os.getenv("REDIS_HOST", "localhost")
    redis_port: int = int(os.getenv("REDIS_PORT", "6379"))
    redis_db: int = int(os.getenv("REDIS_DB", "1"))  # Separate DB for agent
    redis_password: Optional[str] = os.getenv("REDIS_PASSWORD")
    
    # Agent Configuration
    max_conversation_history: int = 20  # Keep last 20 messages
    session_timeout_minutes: int = 60   # Session expires after 1 hour
    max_tool_retries: int = 3           # Retry failed tools 3 times
    
    # LangChain Configuration
    langchain_verbose: bool = os.getenv("LANGCHAIN_VERBOSE", "false").lower() == "true"
    langchain_debug: bool = os.getenv("LANGCHAIN_DEBUG", "false").lower() == "true"
    
    class Config:
        env_file = ".env"


# Global config instance
ai_config = AIAgentConfig()