"""
Chat API router for multi-agent chatbot system
"""
from fastapi import APIRouter, HTTPException, Depends, status
from fastapi.responses import StreamingResponse
from typing import List, Dict, Any, Optional
import json
import asyncio
from app.models import (
    ChatRequest, ChatResponse, AgentRequest, AgentResponse,
    User, Conversation, Message, MessageSender, ConversationContext
)
from app.auth import get_current_user
from app.config import settings
from app.orchestrator import orchestrator
from app.database import db_manager
from app.cache import cache_manager
from app.services.n8n_service import n8n_service
import logging
import uuid
from datetime import datetime, timezone

logger = logging.getLogger(__name__)

router = APIRouter()

# In DEV_MODE allow unauthenticated chat if user_id == 'dev-user'


@router.post("/chat", response_model=ChatResponse)
async def chat_with_agents(
    request: ChatRequest,
    current_user: Optional[User] = Depends(get_current_user)
) -> ChatResponse:
    """Main chat endpoint for interacting with AI agents"""
    try:
        # In DEV_MODE – allow implicit stub user
        if settings.DEV_MODE and current_user is None:
            current_user = User(id="dev-user", email="dev@example.com", preferences={})

        if request.user_id != current_user.id:
            if settings.DEV_MODE and request.user_id == "dev-user":
                # Normalize incoming request user_id to stub
                current_user = User(id="dev-user", email="dev@example.com", preferences={})
            else:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Cannot access chat for different user"
                )
        
        # Get or create conversation
        conversation_id = request.conversation_id
        if not conversation_id:
            conversation_id = await _create_new_conversation(current_user.id, request.message)
        
        # Create agent request
        agent_request = AgentRequest(
            content=request.message,
            user_id=current_user.id,
            conversation_id=conversation_id,
            context=ConversationContext(),  # Will be populated by orchestrator
            attachments=request.attachments
        )
        
        # Process request through orchestrator
        agent_response = await orchestrator.process_request(agent_request)
        
        # Save messages to database
        await _save_chat_messages(conversation_id, request.message, agent_response)
        
        # Create response
        chat_response = ChatResponse(
            message=agent_response.content,
            conversation_id=conversation_id,
            agent_type=agent_response.agent_type,
            response_type=agent_response.response_type,
            suggestions=agent_response.suggestions,
            data=agent_response.data,
            requires_followup=agent_response.requires_followup
        )
        
        logger.info(f"Chat processed successfully for user {current_user.id}")
        return chat_response
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error in chat endpoint: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Internal server error during chat processing"
        )


@router.get("/conversations", response_model=List[Dict[str, Any]])
async def get_user_conversations(
    current_user: User = Depends(get_current_user),
    limit: int = 50
) -> List[Dict[str, Any]]:
    """Get user's conversation history"""
    try:
        conversations = await db_manager.get_user_conversations(current_user.id, limit)
        return conversations
    except Exception as e:
        logger.error(f"Error getting conversations for user {current_user.id}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Error retrieving conversations"
        )


@router.get("/conversations/{conversation_id}/messages", response_model=List[Dict[str, Any]])
async def get_conversation_messages(
    conversation_id: str,
    current_user: User = Depends(get_current_user),
    limit: int = 100
) -> List[Dict[str, Any]]:
    """Get messages for a specific conversation"""
    try:
        # Verify user owns the conversation
        conversation = await db_manager.get_conversation(conversation_id)
        if not conversation or conversation.get("user_id") != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Conversation not found"
            )
        
        messages = await db_manager.get_conversation_messages(conversation_id, limit)
        return messages
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting messages for conversation {conversation_id}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Error retrieving messages"
        )


@router.delete("/conversations/{conversation_id}")
async def delete_conversation(
    conversation_id: str,
    current_user: User = Depends(get_current_user)
):
    """Delete a conversation and all its messages"""
    try:
        # Verify user owns the conversation
        conversation = await db_manager.get_conversation(conversation_id)
        if not conversation or conversation.get("user_id") != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Conversation not found"
            )
        
        # Delete from database (cascade will handle messages)
        success = await db_manager.delete_conversation(conversation_id)
        if not success:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to delete conversation"
            )
        
        # Clear from cache
        await cache_manager.delete(f"conversation_context:{conversation_id}")
        
        return {"message": "Conversation deleted successfully"}
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error deleting conversation {conversation_id}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Error deleting conversation"
        )


@router.get("/agents", response_model=List[Dict[str, Any]])
async def get_available_agents(
    current_user: User = Depends(get_current_user)
) -> List[Dict[str, Any]]:
    """Get list of available agents and their capabilities"""
    try:
        agents = orchestrator.get_available_agents()
        return agents
    except Exception as e:
        logger.error(f"Error getting available agents: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Error retrieving agent information"
        )


@router.post("/agents/{agent_type}/direct")
async def direct_agent_chat(
    agent_type: str,
    request: ChatRequest,
    current_user: User = Depends(get_current_user)
) -> ChatResponse:
    """Direct chat with a specific agent type"""
    try:
        # Validate user access
        if request.user_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Cannot access chat for different user"
            )
        
        # Override agent type in request
        request.agent_type = agent_type
        
        # Process through regular chat endpoint
        return await chat_with_agents(request, current_user)
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error in direct agent chat: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Error processing direct agent request"
        )


@router.get("/workflows", response_model=List[Dict[str, Any]])
async def get_available_workflows(
    current_user: User = Depends(get_current_user)
) -> List[Dict[str, Any]]:
    """Get list of available N8n workflows"""
    try:
        workflows = await n8n_service.get_workflow_list()
        return workflows
    except Exception as e:
        logger.error(f"Error getting workflows: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Error retrieving workflow information"
        )


@router.get("/workflows/{execution_id}/status")
async def get_workflow_status(
    execution_id: str,
    current_user: User = Depends(get_current_user)
) -> Dict[str, Any]:
    """Get status of a workflow execution"""
    try:
        status = await n8n_service.get_workflow_status(execution_id)
        return status
    except Exception as e:
        logger.error(f"Error getting workflow status: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Error retrieving workflow status"
        )


@router.post("/workflows/{execution_id}/cancel")
async def cancel_workflow(
    execution_id: str,
    current_user: User = Depends(get_current_user)
) -> Dict[str, str]:
    """Cancel a running workflow execution"""
    try:
        success = await n8n_service.cancel_workflow(execution_id)
        if success:
            return {"message": "Workflow cancelled successfully"}
        else:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Failed to cancel workflow"
            )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error cancelling workflow: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Error cancelling workflow"
        )


@router.get("/health")
async def health_check() -> Dict[str, Any]:
    """Health check endpoint for the chat system"""
    try:
        # Check orchestrator health
        orchestrator_health = await orchestrator.health_check()
        
        # Check N8n service health
        n8n_health = await n8n_service.health_check()
        
        # Check cache health
        cache_health = await cache_manager.health_check()
        
        # Overall health status
        all_healthy = (
            orchestrator_health.get("orchestrator") == "healthy" and
            n8n_health.get("status") == "healthy" and
            cache_health
        )
        
        return {
            "status": "healthy" if all_healthy else "degraded",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "services": {
                "orchestrator": orchestrator_health,
                "n8n": n8n_health,
                "cache": {"status": "healthy" if cache_health else "unhealthy"}
            }
        }
    
    except Exception as e:
        logger.error(f"Health check error: {e}")
        return {
            "status": "unhealthy",
            "error": str(e),
            "timestamp": datetime.now(timezone.utc).isoformat()
        }


@router.get("/debug/{conversation_id}")
async def debug_conversation(conversation_id: str) -> Dict[str, Any]:
    """Return raw context + recent messages for troubleshooting (DEV_MODE only)."""
    from app.config import settings as _settings
    if not _settings.DEV_MODE:
        raise HTTPException(status_code=403, detail="Debug endpoint disabled")
    try:
        convo = await db_manager.get_conversation(conversation_id)
        messages = await db_manager.get_conversation_messages(conversation_id, 25)
        return {
            "conversation_id": conversation_id,
            "context": convo.get("context") if convo else None,
            "messages": messages,
            "agent_registry": list(orchestrator.agents.keys())
        }
    except Exception as e:
        logger.error(f"Debug endpoint error: {e}")
        raise HTTPException(status_code=500, detail="Debug retrieval failed")


# Helper functions

async def _create_new_conversation(user_id: str, initial_message: str) -> str:
    """Create a new conversation"""
    try:
        # Generate conversation title from first message
        title = initial_message[:50] + "..." if len(initial_message) > 50 else initial_message
        
        conversation_data = {
            "user_id": user_id,
            "title": title,
            "context": {}
        }
        
        conversation = await db_manager.create_conversation(conversation_data)
        if not conversation:
            raise Exception("Failed to create conversation")
        
        return conversation["id"]
    
    except Exception as e:
        logger.error(f"Error creating conversation: {e}")
        raise


async def _save_chat_messages(conversation_id: str, user_message: str, agent_response: AgentResponse):
    """Save chat messages to database"""
    try:
        # Save user message
        user_message_data = {
            "conversation_id": conversation_id,
            "content": user_message,
            "sender": MessageSender.USER.value,
            "metadata": {}
        }
        await db_manager.add_message(user_message_data)
        
        # Save agent response
        agent_message_data = {
            "conversation_id": conversation_id,
            "content": agent_response.content,
            "sender": MessageSender.AGENT.value,
            "agent_type": agent_response.agent_type.value,
            "metadata": {
                "response_type": agent_response.response_type.value,
                "processing_time": agent_response.processing_time,
                "confidence": agent_response.confidence,
                "suggestions": agent_response.suggestions,
                "data": agent_response.data
            }
        }
        await db_manager.add_message(agent_message_data)
        
        # Update conversation timestamp
        await db_manager.update_conversation_context(conversation_id, {})
    
    except Exception as e:
        logger.error(f"Error saving messages: {e}")
        # Don't raise here as the chat was successful, just logging failed