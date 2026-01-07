"""Orchestrator for multi-agent coordination.

Refactored to remove hard dependency on LangChain AgentExecutor & ChatOpenAI so
the system can operate in environments without those optional packages.
Falls back to basic keyword routing if advanced LLM routing unavailable.
"""
from typing import Dict, Any, List, Optional, Tuple
import logging
import asyncio
import time
import re
from statistics import mean

from app.agents.base_agent import BaseAgent
from app.agent_registry import agent_registry
from app.models import (
    AgentRequest, AgentResponse, AgentType, ResponseType,
    ConversationContext
)
from app.config import settings
from app.cache import cache_manager
from app.database import db_manager
from app.enhanced_ai_manager import enhanced_ai_manager
from app.agents.mood_agent import build_open_mood_plan

# Optional LangChain / OpenAI imports (guarded)
HAS_LANGCHAIN = True
try:  # Messages
    from langchain.schema import BaseMessage, HumanMessage, AIMessage  # type: ignore
except Exception:
    HAS_LANGCHAIN = False
    class BaseMessage:  # type: ignore
        def __init__(self, content: str):
            self.content = content
    class HumanMessage(BaseMessage):  # type: ignore
        pass
    class AIMessage(BaseMessage):  # type: ignore
        pass

try:
    from langchain.memory import ConversationSummaryBufferMemory  # type: ignore
except Exception:
    HAS_LANGCHAIN = False
    class ConversationSummaryBufferMemory:  # type: ignore
        def __init__(self, *_, **__):
            self.buffer = []
        def load_memory_variables(self, _):
            return {"history": self.buffer}
        def save_context(self, *_a, **_k):
            pass

try:
    from langchain_openai import ChatOpenAI  # type: ignore
except Exception:
    ChatOpenAI = None  # type: ignore

logger = logging.getLogger(__name__)


class RequestRouter:
    """Routes requests to appropriate agents via keyword or (optional) LLM."""

    def __init__(self):
        self.llm = None
        if ChatOpenAI and settings.OPENAI_API_KEY:
            try:
                self.llm = ChatOpenAI(
                    model="gpt-3.5-turbo",
                    temperature=0.1,
                    openai_api_key=settings.OPENAI_API_KEY
                )
            except Exception as e:
                logger.warning(f"Failed to init ChatOpenAI for routing, fallback to keywords: {e}")
        else:
            # Use enhanced manager LLM only if it exposes invoke and not a strict chat format
            self.llm = enhanced_ai_manager.get_llm()

    async def route_request(self, request: AgentRequest) -> str:
        # Keyword-based first
        agent_key = self._keyword_based_routing(request.content)
        if agent_key:
            logger.info(f"Keyword-based routing selected: {agent_key}")
            return agent_key
        # Optional LLM routing
        agent_key = await self._llm_based_routing(request)
        logger.info(f"LLM-based routing selected: {agent_key}")
        return agent_key

    def _keyword_based_routing(self, content: str) -> Optional[str]:
        scores = agent_registry.search_agents_by_keywords(content)
        if scores:
            best, score = scores[0]
            if score > 0:
                return best
        return None

    async def _llm_based_routing(self, request: AgentRequest) -> str:
        if not self.llm or not hasattr(self.llm, "ainvoke"):
            return AgentType.GENERAL.value
        try:
            routing_prompt = (
                "Analyze the user request and answer with only one agent key from: "
                "travel, fitness, mood, itinerary, weather, task, general.\n"
                f"Request: {request.content}\n"
                f"Context: {request.context.user_intent or 'none'}"
            )
            resp = await self.llm.ainvoke([HumanMessage(content=routing_prompt)])
            key = resp.content.strip().lower()
            valid = {k: k for k in agent_registry.agents.keys()}
            valid.update({"general": AgentType.GENERAL.value})
            return valid.get(key, AgentType.GENERAL.value)
        except Exception as e:
            logger.warning(f"LLM routing failed: {e}")
            return AgentType.GENERAL.value


class ContextManager:
    """Manages conversation context and memory across agents"""
    
    def __init__(self):
        self.llm = None
        if ChatOpenAI and settings.OPENAI_API_KEY:
            try:
                self.llm = ChatOpenAI(
                    model="gpt-3.5-turbo",
                    temperature=0.3,
                    openai_api_key=settings.OPENAI_API_KEY
                )
            except Exception as e:
                logger.warning(f"Failed to init ChatOpenAI for context mgmt: {e}")
        if self.llm is None:
            # Fallback to enhanced manager LLM (may be lightweight pipeline)
            from app.enhanced_ai_manager import enhanced_ai_manager as _mgr
            self.llm = _mgr.get_llm()
    
    async def update_context(
        self, 
        conversation_id: str, 
        user_input: str, 
        agent_response: AgentResponse,
        current_context: ConversationContext
    ) -> ConversationContext:
        """Update conversation context with new interaction"""
        try:
            # Update current agent
            current_context.current_agent = agent_response.agent_name
            
            # Add to agent history
            if agent_response.agent_type.value not in current_context.agent_history:
                current_context.agent_history.append(agent_response.agent_type.value)
            
            # Update user intent if not set or if it should change
            if not current_context.user_intent or self._should_update_intent(user_input, current_context):
                current_context.user_intent = await self._extract_user_intent(user_input)
            
            # Update session data
            await self._update_session_data(current_context, user_input, agent_response)
            
            # Cache the updated context
            await cache_manager.set_conversation_context(conversation_id, current_context.dict())
            
            return current_context
        
        except Exception as e:
            logger.error(f"Error updating context: {e}")
            return current_context
    
    def _should_update_intent(self, user_input: str, context: ConversationContext) -> bool:
        """Determine if user intent should be updated"""
        # Update intent if user seems to be changing topics
        topic_change_indicators = [
            "actually", "instead", "never mind", "change of plans",
            "different", "something else", "new topic"
        ]
        
        return any(indicator in user_input.lower() for indicator in topic_change_indicators)
    
    async def _extract_user_intent(self, user_input: str) -> str:
        """Extract user intent from input"""
        try:
            intent_prompt = f"""
            Analyze the user's input and extract their primary intent in 2-3 words:
            
            User Input: "{user_input}"
            
            Examples:
            - "Plan a trip to Paris" -> "travel planning"
            - "Book a flight to Paris" -> "flight booking"
            - "Check the weather" -> "weather inquiry"
            
            Respond with only the intent phrase.
            """
            
            response = await self.llm.ainvoke([HumanMessage(content=intent_prompt)])
            return response.content.strip().lower()
        
        except Exception as e:
            logger.error(f"Intent extraction error: {e}")
            return "general inquiry"
    
    async def _update_session_data(
        self, 
        context: ConversationContext, 
        user_input: str, 
        agent_response: AgentResponse
    ):
        """Update session data with relevant information"""
        try:
            # Store recent interactions
            if "recent_messages" not in context.session_data:
                context.session_data["recent_messages"] = []
            
            # Add user message
            context.session_data["recent_messages"].append({
                "sender": "user",
                "content": user_input,
                "timestamp": time.time()
            })
            
            # Add agent response
            context.session_data["recent_messages"].append({
                "sender": "agent",
                "content": agent_response.content,
                "agent_type": agent_response.agent_type.value,
                "timestamp": time.time()
            })
            
            # Keep only last 10 messages
            context.session_data["recent_messages"] = context.session_data["recent_messages"][-10:]
            
            # Extract and store preferences based on agent type
            if agent_response.agent_type == AgentType.TRAVEL:
                await self._extract_travel_preferences(context, user_input, agent_response)
        
        except Exception as e:
            logger.error(f"Error updating session data: {e}")
    
    async def _extract_travel_preferences(self, context: ConversationContext, user_input: str, response: AgentResponse):
        """Extract travel preferences from interaction"""
        if "travel_preferences" not in context.session_data:
            context.session_data["travel_preferences"] = {}
        
        # Extract budget mentions
        import re
        budget_match = re.search(r'\$(\d+)', user_input)
        if budget_match:
            context.session_data["travel_preferences"]["mentioned_budget"] = int(budget_match.group(1))
    
    async def get_context(self, conversation_id: str) -> ConversationContext:
        """Get conversation context from cache or database"""
        try:
            # Try cache first
            cached_context = await cache_manager.get_conversation_context(conversation_id)
            if cached_context:
                return ConversationContext(**cached_context)
            
            # Fallback to database
            conversation = await db_manager.get_conversation(conversation_id)
            if conversation and conversation.get("context"):
                context = ConversationContext(**conversation["context"])
                # Cache for future use
                await cache_manager.set_conversation_context(conversation_id, context.dict())
                return context
            
            # Return new context if none found
            return ConversationContext()
        
        except Exception as e:
            logger.error(f"Error getting context: {e}")
            return ConversationContext()


class LangChainOrchestrator:
    """Main orchestrator for multi-agent coordination using LangChain"""
    
    def __init__(self):
        self.agents: Dict[AgentType, BaseAgent] = {}
        self.router = RequestRouter()
        self.context_manager = ContextManager()
        self._initialize_agents()
    
    def _initialize_agents(self):
        """Initialize all available agents using the agent registry"""
        try:
            # Use the global agent registry
            self.agents = agent_registry.get_all_agents()
            logger.info(f"Successfully loaded {len(self.agents)} agents from registry")
        except Exception as e:
            logger.error(f"Error initializing agents: {e}")
            raise
    
    async def process_request(self, request: AgentRequest) -> AgentResponse:
        """Process a user request through the appropriate agent"""
        start_time = time.time()
        logger.debug(f"[Orchestrator] START conversation={request.conversation_id} text='{request.content[:80]}'")
        try:
            # Get conversation context
            context = await self.context_manager.get_context(request.conversation_id)
            request.context = context
            logger.debug(f"[Orchestrator] Loaded context: current_agent={context.current_agent} intent={context.user_intent}")
            
            # Route to appropriate agent
            agent_key = await self.router.route_request(request)
            logger.debug(f"[Orchestrator] Routed to agent_key={agent_key}")
            
            # Check if we have the requested agent
            if agent_key not in self.agents:
                logger.warning(f"Agent {agent_key} not available, using general response")
                return self._create_fallback_response(request, agent_key)
            
            agent = self.agents[agent_key]
            logger.debug(f"[Orchestrator] Invoking agent={agent_key} class={agent.__class__.__name__}")

            if agent_key == "mood":
                response = await self._process_mood_experience(agent, request)
            else:
                response = await agent.process_request(request)
            logger.debug(f"[Orchestrator] Agent response length={len(response.content)} type={response.response_type}")
            
            # Update conversation context
            updated_context = await self.context_manager.update_context(
                request.conversation_id,
                request.content,
                response,
                context
            )
            logger.debug(f"[Orchestrator] Updated context intent={updated_context.user_intent} history_len={len(updated_context.session_data.get('recent_messages', []))}")
            
            # Update agent memory
            agent.update_memory(request.content, response.content)
            
            # Log successful processing
            processing_time = time.time() - start_time
            response.processing_time = processing_time
            logger.info(f"Request processed successfully by {agent_key} in {processing_time:.2f}s")
            
            return response
        
        except Exception as e:
            logger.error(f"Error processing request: {e}")
            return AgentResponse(
                content=f"I apologize, but I encountered an error while processing your request. Please try again.",
                agent_name="System",
                agent_type=AgentType.GENERAL,
                response_type=ResponseType.ERROR,
                processing_time=time.time() - start_time
            )
    
    def _create_fallback_response(self, request: AgentRequest, requested_agent: AgentType) -> AgentResponse:
        """Create a fallback response when requested agent is not available"""
        return AgentResponse(
            content=f"I understand you're looking for {requested_agent.value} assistance. "
                   f"That service is currently unavailable, but I'd be happy to help you with other requests.",
            agent_name="System",
            agent_type=AgentType.GENERAL,
            response_type=ResponseType.TEXT,
            suggestions=[
                "Try asking about travel planning",
                "Ask about weather information",
                "Inquire about itinerary creation"
            ]
        )
    
    async def coordinate_multi_agent_task(self, request: AgentRequest) -> AgentResponse:
        """Coordinate a task that requires multiple agents."""
        try:
            primary_response = await self.process_request(request)
            return primary_response

        except Exception as e:
            logger.error(f"Error in multi-agent coordination: {e}")
            return await self.process_request(request)  # Fallback to single agent

    async def _process_mood_experience(self, mood_agent: BaseAgent, request: AgentRequest) -> AgentResponse:
        """Create a bundled response for mood with story outputs."""

        mood_response = await mood_agent.process_request(request)
        primary_mood = self._extract_primary_mood_label(mood_response, request)
        city = (request.metadata or {}).get("city") if request.metadata else None

        related_results: Dict[str, Optional[AgentResponse]] = {}

        story_payload = await self._generate_mood_story(primary_mood, city, related_results)

        plan_payload = None
        if primary_mood:
            try:
                plan_payload = build_open_mood_plan(primary_mood, city or "")
            except Exception as exc:  # pragma: no cover - network errors/logging only
                logger.warning("Unable to build mood plan: %s", exc)

        combined_data = {
            "mood": {
                "primary_mood": primary_mood,
                "response": mood_response.content,
                "data": mood_response.data,
                "plan": plan_payload,
                "city": city,
            },
            "story": story_payload,
        }

        summary_lines = []
        if primary_mood:
            summary_lines.append(f"Mood detected: {primary_mood.title()}")

        if story_payload.get("story"):
            summary_lines.append("Included a short reflective story tailored to your mood")

        summary_text = "Here is your curated mood experience bundle." if not summary_lines else \
            "Here is your curated mood experience bundle:\n" + "\n".join(summary_lines)

        suggestions = mood_response.suggestions or []

        confidences = [resp.confidence for resp in [mood_response] + [r for r in related_results.values() if r]]
        confidence = mean(confidences) if confidences else 0.8

        return AgentResponse(
            content=summary_text,
            agent_name=mood_agent.name,
            agent_type=mood_agent.agent_type,
            response_type=ResponseType.TEXT,
            suggestions=suggestions,
            data=combined_data,
            requires_followup=False,
            confidence=confidence
        )

    async def _invoke_related_agent(
        self,
        agent_key: str,
        original_request: AgentRequest,
        prompt: str
    ) -> Optional[AgentResponse]:
        """Invoke a sibling agent with a cloned request."""

        agent = self.agents.get(agent_key)
        if not agent:
            return None

        cloned_request = AgentRequest(
            content=prompt,
            user_id=original_request.user_id,
            conversation_id=original_request.conversation_id,
            context=original_request.context.copy(deep=True) if original_request.context else ConversationContext(),
            attachments=[],
            metadata=dict(original_request.metadata or {})
        )

        try:
            response = await agent.process_request(cloned_request)
            agent.update_memory(cloned_request.content, response.content)
            return response
        except Exception as exc:  # pragma: no cover - optional service failure path
            logger.error("Failed to invoke %s agent: %s", agent_key, exc)
            return None

    async def _generate_mood_story(
        self,
        primary_mood: Optional[str],
        city: Optional[str],
        related_results: Dict[str, Optional[AgentResponse]]
    ) -> Dict[str, Any]:
        """Generate a concise story aligning with the detected mood."""

        llm = enhanced_ai_manager.get_llm()
        mood_descriptor = primary_mood or "a unique"

        prompt = (
            f"Compose a short, uplifting narrative for someone feeling {mood_descriptor}. "
            f"Set the scene in {city or 'their current city'} if it adds warmth. "
            f"Keep the story under 180 words and conclude with a gentle call to action."
        )

        try:
            if hasattr(llm, "ainvoke"):
                raw = await llm.ainvoke([HumanMessage(content=prompt)])
                text = getattr(raw, "content", str(raw))
            else:
                def _invoke_sync():
                    if hasattr(llm, "invoke"):
                        return llm.invoke(prompt)
                    return ""

                raw = await asyncio.to_thread(_invoke_sync)
                text = raw if isinstance(raw, str) else getattr(raw, "content", str(raw))
        except Exception as exc:  # pragma: no cover - network failures logged only
            logger.warning("Story generation failed: %s", exc)
            text = f"Imagine a hopeful short story about embracing {mood_descriptor} feelings."

        text = (text or "").strip()
        return {
            "title": f"{(primary_mood or 'Mood').title()} Reflection",
            "story": text,
        }

    def _extract_primary_mood_label(self, response: AgentResponse, request: AgentRequest) -> Optional[str]:
        """Derive the primary mood label from agent output or fallback heuristics."""

        data = response.data or {}
        for payload in data.values():
            if isinstance(payload, dict) and payload.get("primary_mood"):
                return str(payload.get("primary_mood")).lower()
            if isinstance(payload, dict) and "mood_details" in payload:
                primary = payload.get("primary_mood")
                if primary:
                    return str(primary).lower()

        if request.metadata and request.metadata.get("mood"):
            return str(request.metadata["mood"]).lower()

        match = re.search(r"feel(?:ing)?\s+([a-zA-Z]+)", request.content, re.IGNORECASE)
        if match:
            return match.group(1).lower()

        return None

    def _package_agent_payload(self, response: Optional[AgentResponse]) -> Optional[Dict[str, Any]]:
        if not response:
            return None
        return {
            "response": response.content,
            "data": response.data,
            "suggestions": response.suggestions,
        }

    def _count_items(self, payload: Optional[Dict[str, Any]], key: str) -> int:
        if not payload:
            return 0
        data = payload.get("data") or {}
        items = data.get(key)
        if isinstance(items, list):
            return len(items)
        return 0

    def _combine_suggestions(self, primary: AgentResponse, extras: List[AgentResponse]) -> List[str]:
        seen = []
        for suggestion in primary.suggestions:
            if suggestion and suggestion not in seen:
                seen.append(suggestion)
        for resp in extras:
            for suggestion in resp.suggestions:
                if suggestion and suggestion not in seen:
                    seen.append(suggestion)
        return seen
    
    def get_available_agents(self) -> List[Dict[str, Any]]:
        """Get list of available agents and their capabilities"""
        agents_info = []
        agent_metadata = agent_registry.get_agent_metadata()
        
        for agent_key, metadata in agent_metadata.items():
            agents_info.append({
                "key": agent_key,
                "name": metadata["name"],
                "description": metadata["description"],
                "capabilities": metadata["capabilities"],
                "status": metadata["status"]
            })
        return agents_info
    
    async def health_check(self) -> Dict[str, Any]:
        """Check health of all agents and orchestrator"""
        # Use agent registry health check
        registry_health = agent_registry.health_check()
        
        health_status = {
            "orchestrator": "healthy",
            "registry_status": registry_health,
            "timestamp": time.time(),
            "total_agents": len(self.agents)
        }
        
        return health_status


# Global orchestrator instance
orchestrator = LangChainOrchestrator()