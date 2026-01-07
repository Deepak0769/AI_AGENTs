"""
Pydantic models for the multi-agent chatbot system
"""
from datetime import datetime, timezone
from typing import Optional, Dict, Any, List, Union
from enum import Enum
from pydantic import BaseModel, Field
import uuid


def utc_now():
    """Return timezone-aware UTC datetime"""
    return datetime.now(timezone.utc)


class AgentType(str, Enum):
    """Available agent types"""
    TRAVEL = "travel"
    MOOD = "mood"
    GENERAL = "general"
    CUSTOM = "custom"
    ITINERARY = "itinerary"


class MessageSender(str, Enum):
    """Message sender types"""
    USER = "user"
    AGENT = "agent"
    SYSTEM = "system"


class ResponseType(str, Enum):
    """Agent response types"""
    TEXT = "text"
    TRAVEL_OPTIONS = "travel_options"
    MOOD_RECOMMENDATIONS = "mood_recommendations"
    BOOKING_ASSISTANCE = "booking_assistance"
    CONVERSATIONAL = "conversational"
    STRUCTURED = "structured"
    ERROR = "error"


class UserPreferences(BaseModel):
    """User preferences model"""
    language: str = "en"
    name: Optional[str] = None
    picture: Optional[str] = None
    google_sub: Optional[str] = None
    location: Optional[Dict[str, Any]] = None
    travel_preferences: Optional[Dict[str, Any]] = None
    notification_settings: Dict[str, bool] = Field(default_factory=dict)


class User(BaseModel):
    """User model"""
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    email: str
    preferences: UserPreferences = Field(default_factory=UserPreferences)
    created_at: datetime = Field(default_factory=utc_now)
    last_active: datetime = Field(default_factory=utc_now)


class ConversationContext(BaseModel):
    """Conversation context model"""
    current_agent: Optional[str] = None
    active_task: Optional[str] = None
    user_intent: Optional[str] = None
    session_data: Dict[str, Any] = Field(default_factory=dict)
    agent_history: List[str] = Field(default_factory=list)


class Attachment(BaseModel):
    """Message attachment model"""
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    filename: str
    content_type: str
    size: int
    url: str


class MessageMetadata(BaseModel):
    """Message metadata model"""
    agent_confidence: Optional[float] = None
    processing_time: Optional[float] = None
    cached: bool = False
    error_code: Optional[str] = None


class Message(BaseModel):
    """Message model"""
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    conversation_id: str
    content: str
    sender: MessageSender
    agent_type: Optional[AgentType] = None
    attachments: List[Attachment] = Field(default_factory=list)
    metadata: Optional[MessageMetadata] = None
    created_at: datetime = Field(default_factory=utc_now)


class Conversation(BaseModel):
    """Conversation model"""
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    user_id: str
    title: str
    messages: List[Message] = Field(default_factory=list)
    context: ConversationContext = Field(default_factory=ConversationContext)
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)


class AgentRequest(BaseModel):
    """Agent request model"""
    content: str
    user_id: str
    conversation_id: str
    context: ConversationContext
    attachments: List[Attachment] = Field(default_factory=list)
    metadata: Dict[str, Any] = Field(default_factory=dict)


class AgentResponse(BaseModel):
    """Agent response model"""
    content: str
    agent_name: str
    agent_type: AgentType
    response_type: ResponseType
    suggestions: List[str] = Field(default_factory=list)
    data: Optional[Dict[str, Any]] = None
    requires_followup: bool = False
    confidence: float = 1.0
    processing_time: Optional[float] = None


class FlightOption(BaseModel):
    """Flight option model"""
    airline: str
    flight_number: str
    departure_time: datetime
    arrival_time: datetime
    departure_airport: str
    arrival_airport: str
    price: float
    currency: str
    booking_url: str
    stops: int
    duration: int  # in minutes
    class_type: str = "economy"


class AgentSession(BaseModel):
    """Agent session model"""
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    user_id: str
    agent_name: str
    session_data: Dict[str, Any] = Field(default_factory=dict)
    expires_at: datetime
    created_at: datetime = Field(default_factory=utc_now)


class ChatRequest(BaseModel):
    """Chat request model"""
    message: str
    user_id: str
    conversation_id: Optional[str] = None
    agent_type: Optional[AgentType] = None
    attachments: List[Attachment] = Field(default_factory=list)


class ChatResponse(BaseModel):
    """Chat response model"""
    message: str
    conversation_id: str
    agent_type: AgentType
    response_type: ResponseType
    suggestions: List[str] = Field(default_factory=list)
    data: Optional[Dict[str, Any]] = None
    requires_followup: bool = False


class UserRegistration(BaseModel):
    """User registration model"""
    email: str
    password: str
    preferences: Optional[UserPreferences] = None


class UserLogin(BaseModel):
    """User login model"""
    email: str
    password: str


class TokenResponse(BaseModel):
    """Token response model"""
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    user_id: str
    user_email: Optional[str] = None
    user_name: Optional[str] = None
    user_picture: Optional[str] = None


class ErrorResponse(BaseModel):
    """Error response model"""
    error: str
    message: str
    details: Optional[Dict[str, Any]] = None
    timestamp: datetime = Field(default_factory=utc_now)


class HealthCheck(BaseModel):
    """Health check response model"""
    status: str
    timestamp: datetime = Field(default_factory=utc_now)
    services: Dict[str, bool] = Field(default_factory=dict)


class N8nWorkflowRequest(BaseModel):
    """N8n workflow request model"""
    workflow_name: str
    data: Dict[str, Any]
    webhook_url: Optional[str] = None


class N8nWorkflowResponse(BaseModel):
    """N8n workflow response model"""
    execution_id: str
    status: str
    data: Optional[Dict[str, Any]] = None
    error: Optional[str] = None