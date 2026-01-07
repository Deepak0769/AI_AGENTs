"""Base agent class.

Refactored to remove hard dependency on deprecated LangChain AgentExecutor API.
Falls back gracefully when LangChain / OpenAI dependencies are missing so the
application can start in minimal environments (DEV_MODE, no API keys, etc.).
"""
from abc import ABC, abstractmethod
from typing import Dict, Any, List, Optional
import logging
import time

from app.models import AgentRequest, AgentResponse, AgentType, ResponseType
from app.config import settings
from app.enhanced_ai_manager import enhanced_ai_manager

# Silence type checker for optional imports when language server lacks package
# (common in minimal dev environments) by marking them as optional via TYPE_CHECKING.
from typing import TYPE_CHECKING
if TYPE_CHECKING:  # pragma: no cover
    try:
        from langchain.schema import BaseMessage as _BM  # noqa: F401
    except Exception:
        pass

# Attempt to import LangChain components; provide lightweight fallbacks if unavailable
HAS_LANGCHAIN = True
try:  # Newer LangChain versions changed several import paths; guard each.
    from langchain.schema import BaseMessage, HumanMessage, AIMessage
except Exception:  # Minimal message stubs
    HAS_LANGCHAIN = False
    class BaseMessage:  # type: ignore
        def __init__(self, content: str):
            self.content = content
    class HumanMessage(BaseMessage):  # type: ignore
        pass
    class AIMessage(BaseMessage):  # type: ignore
        pass

try:
    from langchain.memory import ConversationBufferWindowMemory
except Exception:
    HAS_LANGCHAIN = False
    class ConversationBufferWindowMemory:  # type: ignore
        def __init__(self, *_, **__):
            self.chat_memory = type("Mem", (), {"messages": []})()
        def clear(self):
            self.chat_memory.messages = []
        @property
        def return_messages(self):
            return True

try:
    from langchain.tools import BaseTool  # Only for type hints; tools optional now
except Exception:
    HAS_LANGCHAIN = False
    class BaseTool:  # type: ignore
        name: str = "stub"
        description: str = "stub"

# OpenAI chat model (optional). If unavailable, we'll use enhanced_ai_manager's LLM.
try:
    from langchain_openai import ChatOpenAI  # type: ignore
except Exception:
    ChatOpenAI = None  # type: ignore

logger = logging.getLogger(__name__)

logger = logging.getLogger(__name__)


class BaseAgent(ABC):
    """Base agent class providing a common interface with graceful degradation.

    In environments without full LangChain/OpenAI support, falls back to a simple
    prompt assembly + local / lightweight model invocation.
    """

    def __init__(self, name: str, description: str, agent_type: AgentType):
        self.name = name
        self.description = description
        self.agent_type = agent_type
        self.llm = self._initialize_llm()
        self.memory = self._initialize_memory()
        self.tools = self._initialize_tools()
        # Agent executor may be unavailable; attempt creation only if LangChain present
        self.agent_executor = self._create_agent_executor() if HAS_LANGCHAIN else None

    def _initialize_llm(self):
        """Initialize the language model (OpenAI if available, else enhanced fallback)."""
        if ChatOpenAI and settings.OPENAI_API_KEY:
            try:
                return ChatOpenAI(
                    model="gpt-3.5-turbo",
                    temperature=0.7,
                    openai_api_key=settings.OPENAI_API_KEY,
                    max_tokens=1000
                )
            except Exception as e:
                logger.warning(f"Failed initializing ChatOpenAI, falling back: {e}")
        # Fallback to enhanced_ai_manager's LLM (could be lightweight pipeline)
        return enhanced_ai_manager.get_llm()

    def _initialize_memory(self) -> ConversationBufferWindowMemory:
        """Initialize conversation memory; if unavailable, provide simple placeholder."""
        try:
            return ConversationBufferWindowMemory(
                k=10,
                memory_key="chat_history",
                return_messages=True
            )
        except Exception as e:
            logger.warning(f"Conversation memory unavailable, using stub: {e}")
            return ConversationBufferWindowMemory()

    @abstractmethod
    def _initialize_tools(self) -> List[BaseTool]:  # pragma: no cover - implementations in subclasses
        pass

    def _create_agent_executor(self):
        """Try to create a LangChain agent executor; return None if unsupported."""
        if not HAS_LANGCHAIN:
            return None
        # Newer LangChain versions may not have previous APIs; keep this guarded.
        try:
            from langchain.prompts import ChatPromptTemplate, MessagesPlaceholder  # local import guarded
            from langchain.agents import create_openai_functions_agent  # may change across versions
            from langchain.agents import AgentExecutor  # Deprecated in latest versions; guarded
        except Exception as import_err:
            logger.warning(f"LangChain agent components unavailable, skipping executor: {import_err}")
            return None
        try:
            prompt = ChatPromptTemplate.from_messages([
                ("system", self._get_system_prompt()),
                MessagesPlaceholder(variable_name="chat_history"),
                ("human", "{input}"),
                MessagesPlaceholder(variable_name="agent_scratchpad")
            ])
            agent = create_openai_functions_agent(
                llm=self.llm,
                tools=self.tools,
                prompt=prompt
            )
            return AgentExecutor(
                agent=agent,
                tools=self.tools,
                memory=self.memory,
                verbose=True,
                max_iterations=5,
                early_stopping_method="generate"
            )
        except Exception as e:
            logger.warning(f"Failed to create LangChain AgentExecutor, continuing without: {e}")
            return None
    
    @abstractmethod
    def _get_system_prompt(self) -> str:
        """Get the system prompt for this agent"""
        pass
    
    async def process_request(self, request: AgentRequest) -> AgentResponse:
        """Process an agent request"""
        start_time = time.time()
        
        try:
            # Add user context to the request
            enhanced_input = self._enhance_input(request)
            
            # Execute the agent
            result = await self._execute_agent(enhanced_input, request)
            
            # Process the result
            response = self._process_result(result, request)
            
            # Calculate processing time
            processing_time = time.time() - start_time
            response.processing_time = processing_time
            
            logger.info(f"Agent {self.name} processed request in {processing_time:.2f}s")
            return response
        
        except Exception as e:
            logger.error(f"Error processing request in {self.name}: {e}")
            return AgentResponse(
                content=f"I apologize, but I encountered an error while processing your request: {str(e)}",
                agent_name=self.name,
                agent_type=self.agent_type,
                response_type=ResponseType.ERROR,
                processing_time=time.time() - start_time
            )
    
    def _enhance_input(self, request: AgentRequest) -> str:
        """Enhance the input with context and user information"""
        enhanced_input = request.content
        
        # Add context information
        if request.context.user_intent:
            enhanced_input += f"\n\nUser Intent: {request.context.user_intent}"
        
        if request.context.session_data:
            relevant_context = self._extract_relevant_context(request.context.session_data)
            if relevant_context:
                enhanced_input += f"\n\nRelevant Context: {relevant_context}"
        
        return enhanced_input
    
    def _extract_relevant_context(self, session_data: Dict[str, Any]) -> str:
        """Extract relevant context from session data"""
        # Base implementation - can be overridden by specific agents
        context_parts = []
        
        if "user_preferences" in session_data:
            context_parts.append(f"User preferences: {session_data['user_preferences']}")
        
        if "recent_interactions" in session_data:
            context_parts.append(f"Recent interactions: {session_data['recent_interactions']}")
        
        return "; ".join(context_parts)
    
    async def _execute_agent(self, enhanced_input: str, request: AgentRequest) -> Dict[str, Any]:
        """Execute the agent logic.

        If a LangChain executor exists, use it. Otherwise build a simple prompt and
        invoke the underlying LLM directly.
        """
        # Prefer LangChain path if available
        if self.agent_executor:
            try:
                return await self.agent_executor.ainvoke({
                    "input": enhanced_input,
                    "chat_history": self._get_chat_history(request)
                })
            except Exception as e:
                logger.warning(f"LangChain execution failed, falling back to direct invoke: {e}")

        # Fallback direct invocation path
        try:
            chat_history = self._get_chat_history(request)
            # Assemble prompt text (simple format to support generic pipelines)
            history_text = "\n".join(
                [f"User: {m.content}" if isinstance(m, HumanMessage) else f"Agent: {m.content}" for m in chat_history]
            )
            system = self._get_system_prompt()
            composite_prompt = (
                f"System: {system}\n" + (f"History:\n{history_text}\n" if history_text else "") + f"User Input:\n{enhanced_input}\nResponse:"
            )

            # Different LLM interface styles: ChatOpenAI has .invoke(messages); pipeline might use .invoke(str)
            if hasattr(self.llm, "invoke"):
                output_obj = self.llm.invoke(composite_prompt)
                if isinstance(output_obj, str):
                    output_text = output_obj
                else:
                    # Some models return an object/message; attempt to get .content / first generation
                    output_text = getattr(output_obj, "content", str(output_obj))
            elif callable(self.llm):  # Fallback if llm is a callable pipeline
                result = self.llm(composite_prompt)
                output_text = (
                    result[0]["generated_text"] if isinstance(result, list) and result and "generated_text" in result[0] else str(result)
                )
            else:
                output_text = "(No LLM available to generate a response)"

            return {"output": output_text}
        except Exception as e:
            logger.error(f"Direct agent execution error in {self.name}: {e}")
            raise
    
    def _get_chat_history(self, request: AgentRequest) -> List[BaseMessage]:
        """Get chat history from request context"""
        chat_history = []
        
        # Extract recent messages from context if available
        if "recent_messages" in request.context.session_data:
            for msg in request.context.session_data["recent_messages"]:
                if msg.get("sender") == "user":
                    chat_history.append(HumanMessage(content=msg.get("content", "")))
                elif msg.get("sender") == "agent":
                    chat_history.append(AIMessage(content=msg.get("content", "")))
        
        return chat_history
    
    def _process_result(self, result: Dict[str, Any], request: AgentRequest) -> AgentResponse:
        """Process the agent result into a response"""
        output = result.get("output", "")
        
        # Extract suggestions if any
        suggestions = self._extract_suggestions(output)
        
        # Determine response type
        response_type = self._determine_response_type(output, request)
        
        # Extract structured data if any
        data = self._extract_structured_data(result, request)
        
        return AgentResponse(
            content=output,
            agent_name=self.name,
            agent_type=self.agent_type,
            response_type=response_type,
            suggestions=suggestions,
            data=data,
            requires_followup=self._requires_followup(output),
            confidence=self._calculate_confidence(result)
        )
    
    def _extract_suggestions(self, output: str) -> List[str]:
        """Extract suggestions from the output"""
        # Base implementation - can be overridden
        suggestions = []
        
        # Look for common suggestion patterns
        if "you might also" in output.lower():
            # Extract suggestions after this phrase
            pass
        
        if "would you like to" in output.lower():
            # Extract follow-up questions
            pass
        
        return suggestions
    
    @abstractmethod
    def _determine_response_type(self, output: str, request: AgentRequest) -> ResponseType:
        """Determine the response type based on output and request"""
        pass
    
    def _extract_structured_data(self, result: Dict[str, Any], request: AgentRequest) -> Optional[Dict[str, Any]]:
        """Extract structured data from the result"""
        # Base implementation - can be overridden by specific agents
        return None
    
    def _requires_followup(self, output: str) -> bool:
        """Determine if the response requires followup"""
        followup_indicators = [
            "would you like",
            "do you want",
            "shall i",
            "need more information",
            "can you provide"
        ]
        
        return any(indicator in output.lower() for indicator in followup_indicators)
    
    def _calculate_confidence(self, result: Dict[str, Any]) -> float:
        """Calculate confidence score for the response"""
        # Base implementation - can be enhanced with more sophisticated logic
        return 0.8  # Default confidence
    
    @abstractmethod
    def get_capabilities(self) -> List[str]:
        """Get list of agent capabilities"""
        pass
    
    def update_memory(self, user_input: str, agent_output: str):
        """Update the agent's memory with new interaction"""
        try:
            self.memory.chat_memory.add_user_message(user_input)
            self.memory.chat_memory.add_ai_message(agent_output)
        except Exception as e:
            logger.error(f"Error updating memory for {self.name}: {e}")
    
    def clear_memory(self):
        """Clear the agent's memory"""
        try:
            self.memory.clear()
        except Exception as e:
            logger.error(f"Error clearing memory for {self.name}: {e}")
    
    def get_memory_summary(self) -> str:
        """Get a summary of the conversation memory"""
        try:
            messages = self.memory.chat_memory.messages
            if not messages:
                return "No conversation history"
            
            # Return last few messages as summary
            recent_messages = messages[-4:]  # Last 2 exchanges
            summary_parts = []
            
            for msg in recent_messages:
                if isinstance(msg, HumanMessage):
                    summary_parts.append(f"User: {msg.content[:100]}...")
                elif isinstance(msg, AIMessage):
                    summary_parts.append(f"Agent: {msg.content[:100]}...")
            
            return "\n".join(summary_parts)
        
        except Exception as e:
            logger.error(f"Error getting memory summary for {self.name}: {e}")
            return "Error retrieving conversation history"