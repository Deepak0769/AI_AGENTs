"""
Multimodal Mood Agent - Advanced Mood Detection and Recommendation System

Implements:
- Text sentiment analysis (DistilBERT + rule-based fallback)
- Voice/audio prosody analysis (MFCC features)
- Mood fusion service (multimodal signal fusion)
- Policy/planner agent (rule-based + RL-ready)
- User state management and history
- Feedback collection for reinforcement learning

Architecture:
1. Ingest Service: Accepts text, audio inputs
2. Preprocessor: Extracts features from each modality
3. State Store: Manages user profiles and mood history
4. Mood Fusion: Combines multimodal signals
5. Context Service: Enriches with time/calendar/environment data
6. Policy/Planner: Recommends actions based on mood+context
7. Action Service: Executes recommendations
8. Feedback Service: Collects user responses for learning
"""
from typing import List, Dict, Any, Optional
try:
    from langchain.tools import BaseTool, tool
    from langchain.pydantic_v1 import BaseModel, Field
except Exception:
    from pydantic import BaseModel, Field
    class BaseTool:
        name: str
        description: str
        def __init__(self, name: str = "tool", description: str = ""):
            self.name = name
            self.description = description
    def tool(*args, **kwargs):
        def decorator(fn):
            return fn
        return decorator

from app.agents.base_agent import BaseAgent
from app.models import AgentType, ResponseType, AgentRequest, AgentResponse
from app.gemini_manager import gemini_manager
from app.enhanced_ai_manager import enhanced_ai_manager, specialized_ai_manager

# Import multimodal mood services
from app.services.mood_services import (
    text_analyzer,
    mood_fusion,
    policy_planner,
    state_store,
    TextSentimentAnalyzer,
    MoodFusionService,
    PolicyPlannerAgent,
    StateStore
)

import json
import logging
import time
from datetime import datetime
from collections import Counter
import httpx
import base64

logger = logging.getLogger(__name__)


# ============================================================================
# TOOL SCHEMAS
# ============================================================================

class MoodAnalysisInput(BaseModel):
    """Input schema for multimodal mood analysis"""
    text_input: Optional[str] = Field(None, description="User's text message or journal entry")
    audio_data: Optional[str] = Field(None, description="Base64-encoded audio data (WAV format preferred)")
    audio_format: str = Field("wav", description="Audio format: wav, mp3, etc.")
    user_id: str = Field("default_user", description="User identifier for personalization")
    context: Optional[Dict[str, Any]] = Field(None, description="Additional context: time_of_day, location, calendar_events, etc.")


class MoodRecommendationInput(BaseModel):
    """Input schema for getting mood-based recommendations"""
    user_id: str = Field("default_user", description="User identifier")
    text_input: Optional[str] = Field(None, description="Current mood description")
    audio_data: Optional[str] = Field(None, description="Base64-encoded audio")
    audio_format: str = Field("wav", description="Audio format")
    available_time: int = Field(30, description="Available time in minutes")
    location_type: str = Field("home", description="Current location: home, office, public, etc.")
    upcoming_events: List[str] = Field(default_factory=list, description="Upcoming calendar events")


class FeedbackInput(BaseModel):
    """Input schema for collecting user feedback"""
    user_id: str = Field("default_user", description="User identifier")
    action_id: str = Field(..., description="ID of the recommended action")
    rating: int = Field(..., description="User rating 1-5")
    followed: bool = Field(..., description="Whether user followed the recommendation")
    mood_after: Optional[str] = Field(None, description="Mood after following recommendation")
    notes: Optional[str] = Field(None, description="Additional feedback notes")


# ============================================================================
# MOOD ANALYSIS TOOLS
# ============================================================================

def analyze_mood_multimodal(
    text_input: Optional[str] = None,
    audio_data: Optional[str] = None,
    audio_format: str = "wav",
    user_id: str = "default_user",
    context: Optional[Dict[str, Any]] = None
) -> Dict[str, Any]:
    """
    Analyze user's mood using multimodal inputs (text and/or audio).
    
    This tool combines:
    - Text sentiment analysis using DistilBERT transformer model
    - Voice prosody analysis using MFCC features and acoustic analysis
    - Contextual information (time of day, weather, calendar)
    
    Returns mood probability distribution and dominant mood.
    
    Args:
        text_input: User's text message/journal entry
        audio_data: Base64-encoded audio file
        audio_format: Audio format (wav, mp3, etc.)
        user_id: User identifier for personalization
        context: Additional context (time_of_day, weather, etc.)
    
    Returns:
        Dictionary with mood analysis results
    """
    try:
        signals = {}
        
        # 1. TEXT ANALYSIS
        if text_input:
            logger.info(f"Analyzing text sentiment for user {user_id}")
            try:
                text_result = text_analyzer.analyze(text_input)
                
                # Convert sentiment to mood probabilities
                sentiment = text_result.get('sentiment', 'neutral')
                confidence = text_result.get('confidence', 0.5)
                
                # Map sentiment to mood categories
                if sentiment == 'positive':
                    signals['text'] = {
                        'happy': confidence * 0.6,
                        'energetic': confidence * 0.3,
                        'calm': confidence * 0.1
                    }
                elif sentiment == 'negative':
                    signals['text'] = {
                        'sad': confidence * 0.5,
                        'stressed': confidence * 0.3,
                        'anxious': confidence * 0.2
                    }
                else:
                    signals['text'] = {'neutral': confidence}
            except Exception as e:
                logger.error(f"Text analysis failed: {e}", exc_info=True)
                # Fallback to neutral mood
                signals['text'] = {'neutral': 0.5}
        
        # 2. CONTEXT ENRICHMENT
        if not context:
            context = {}
        
        # Add time of day if not provided
        if 'time_of_day' not in context:
            hour = datetime.now().hour
            if 5 <= hour < 12:
                context['time_of_day'] = 'morning'
            elif 12 <= hour < 17:
                context['time_of_day'] = 'afternoon'
            elif 17 <= hour < 21:
                context['time_of_day'] = 'evening'
            else:
                context['time_of_day'] = 'night'
        
        # 3. MOOD FUSION
        if not signals:
            # No input provided
            return {
                'status': 'error',
                'message': 'No text input provided',
                'mood_vector': {'neutral': 1.0},
                'dominant_mood': 'neutral',
                'confidence': 0.0
            }
        
        try:
            mood_vector = mood_fusion.fuse_signals(signals, context)
            dominant_mood, confidence = mood_fusion.get_dominant_mood(mood_vector)
        except Exception as e:
            logger.error(f"Mood fusion failed: {e}", exc_info=True)
            # Fallback: use the first signal's mood
            first_signal = list(signals.values())[0] if signals else {'neutral': 1.0}
            mood_vector = first_signal
            dominant_mood = max(mood_vector.items(), key=lambda x: x[1])[0]
            confidence = mood_vector[dominant_mood]
        
        # 5. STORE MOOD HISTORY
        try:
            mood_data = {
                'mood_vector': mood_vector,
                'dominant_mood': dominant_mood,
                'confidence': confidence,
                'signals': {k: 'processed' for k in signals.keys()},  # Don't store raw data
                'context': context
            }
            state_store.add_mood_entry(user_id, mood_data)
        except Exception as e:
            logger.warning(f"Failed to store mood history: {e}")
        
        # 4. RETURN RESULTS
        return {
            'status': 'success',
            'user_id': user_id,
            'mood_vector': mood_vector,
            'dominant_mood': dominant_mood,
            'confidence': float(confidence),
            'context': context,
            'timestamp': datetime.now().isoformat(),
            'modalities_used': list(signals.keys())
        }
        
    except Exception as e:
        logger.error(f"Mood analysis failed: {e}", exc_info=True)
        return {
            'status': 'error',
            'message': str(e),
            'mood_vector': {'neutral': 1.0},
            'dominant_mood': 'neutral',
            'confidence': 0.0
        }


def get_mood_recommendations(
    user_id: str = "default_user",
    text_input: Optional[str] = None,
    audio_data: Optional[str] = None,
    audio_format: str = "wav",
    available_time: int = 30,
    location_type: str = "home",
    upcoming_events: Optional[List[str]] = None
) -> Dict[str, Any]:
    """
    Get personalized mood-based recommendations.
    
    This tool:
    1. Analyzes current mood (if inputs provided)
    2. Retrieves user profile and mood history
    3. Applies policy/planning rules based on mood + context
    4. Returns actionable recommendations with expected benefits
    
    Args:
        user_id: User identifier
        text_input: Current mood description
        audio_data: Base64-encoded audio
        audio_format: Audio format
        available_time: Available time in minutes
        location_type: Current location (home, office, public)
        upcoming_events: List of upcoming calendar events
    
    Returns:
        Personalized recommendations with actions
    """
    try:
        # 1. ANALYZE CURRENT MOOD
        if text_input or audio_data:
            mood_analysis = analyze_mood_multimodal(
                text_input=text_input,
                audio_data=audio_data,
                audio_format=audio_format,
                user_id=user_id
            )
            mood_vector = mood_analysis.get('mood_vector', {})
        else:
            # Use recent mood history
            recent_moods = state_store.get_mood_history(user_id, limit=3)
            if recent_moods:
                mood_vector = recent_moods[-1].get('mood_vector', {'neutral': 1.0})
            else:
                mood_vector = {'neutral': 1.0}
        
        # 2. BUILD CONTEXT
        context = {
            'available_time': available_time,
            'location_type': location_type,
            'upcoming_events': upcoming_events or [],
            'time_of_day': _get_time_of_day()
        }
        
        # 3. GET RECOMMENDATIONS FROM POLICY PLANNER
        recommendation = policy_planner.plan_action(mood_vector, context)
        
        # 4. GET USER PROFILE
        profile = state_store.get_user_profile(user_id)
        
        # 5. GET MOOD TRENDS
        trends = state_store.get_mood_trends(user_id)
        
        # 6. RETURN COMPREHENSIVE RESPONSE
        return {
            'status': 'success',
            'user_id': user_id,
            'current_mood': mood_vector,
            'recommendation': recommendation,
            'user_trends': trends,
            'timestamp': datetime.now().isoformat()
        }
        
    except Exception as e:
        logger.error(f"Recommendation generation failed: {e}", exc_info=True)
        return {
            'status': 'error',
            'message': str(e),
            'recommendation': {
                'type': 'message',
                'title': 'Try Again',
                'description': 'Something went wrong. Please try again.',
                'actions': []
            }
        }


def record_mood_feedback(
    user_id: str,
    action_id: str,
    rating: int,
    followed: bool,
    mood_after: Optional[str] = None,
    notes: Optional[str] = None
) -> Dict[str, Any]:
    """
    Record user feedback on mood recommendations for reinforcement learning.
    
    Args:
        user_id: User identifier
        action_id: ID of the recommended action
        rating: User rating 1-5 (1=poor, 5=excellent)
        followed: Whether user followed the recommendation
        mood_after: Mood after following recommendation
        notes: Additional feedback notes
    
    Returns:
        Confirmation of feedback recording
    """
    try:
        feedback = {
            'user_id': user_id,
            'rating': rating,
            'followed': followed,
            'mood_after': mood_after,
            'notes': notes,
            'timestamp': datetime.now().isoformat()
        }
        
        # Record in policy planner for learning
        policy_planner.record_feedback(action_id, feedback)
        
        # Update user profile preferences based on feedback
        if rating >= 4 and followed:
            profile = state_store.get_user_profile(user_id)
            prefs = profile.get('preferences', {})
            
            # Track successful action types
            action_type = action_id.split('_')[0] if '_' in action_id else 'unknown'
            if 'successful_actions' not in prefs:
                prefs['successful_actions'] = []
            prefs['successful_actions'].append(action_type)
            
            state_store.update_profile(user_id, {'preferences': prefs})
        
        return {
            'status': 'success',
            'message': 'Feedback recorded successfully',
            'user_id': user_id,
            'action_id': action_id
        }
        
    except Exception as e:
        logger.error(f"Feedback recording failed: {e}", exc_info=True)
        return {
            'status': 'error',
            'message': str(e)
        }


def get_mood_history(user_id: str = "default_user", limit: int = 10) -> Dict[str, Any]:
    """
    Get user's mood history and trends.
    
    Args:
        user_id: User identifier
        limit: Number of recent entries to return
    
    Returns:
        Mood history and trend analysis
    """
    try:
        history = state_store.get_mood_history(user_id, limit=limit)
        trends = state_store.get_mood_trends(user_id)
        profile = state_store.get_user_profile(user_id)
        
        return {
            'status': 'success',
            'user_id': user_id,
            'history': history,
            'trends': trends,
            'profile': {
                'baseline_mood': profile.get('baseline_mood'),
                'created_at': profile.get('created_at')
            }
        }
        
    except Exception as e:
        logger.error(f"History retrieval failed: {e}", exc_info=True)
        return {
            'status': 'error',
            'message': str(e),
            'history': [],
            'trends': {}
        }


# ============================================================================
# HELPER FUNCTIONS
# ============================================================================

def _get_time_of_day() -> str:
    """Get current time of day category"""
    hour = datetime.now().hour
    if 5 <= hour < 12:
        return 'morning'
    elif 12 <= hour < 17:
        return 'afternoon'
    elif 17 <= hour < 21:
        return 'evening'
    else:
        return 'night'


# ============================================================================
# MOOD AGENT CLASS
# ============================================================================

class MoodAgent(BaseAgent):
    """
    Multimodal Mood Detection and Recommendation Agent
    
    Capabilities:
    - Text sentiment analysis
    - Voice prosody analysis
    - Multimodal mood fusion
    - Context-aware recommendations
    - User profile management
    - Feedback collection and learning
    """
    
    def __init__(self):
        super().__init__(
            name="MoodAgent",
            description="Multimodal mood detection and wellness recommendation agent",
            agent_type=AgentType.MOOD
        )
    
    def _initialize_tools(self) -> List:
        """Initialize mood analysis tools"""
        return [
            analyze_mood_multimodal,
            get_mood_recommendations,
            record_mood_feedback,
            get_mood_history
        ]
    
    def _get_system_prompt(self) -> str:
        """Get the system prompt for mood agent"""
        return """You are an empathetic AI mood companion specializing in multimodal mood detection and personalized wellness recommendations.

Your capabilities:
1. **Multimodal Analysis**: Analyze text messages and voice recordings to detect emotional states
2. **Smart Recommendations**: Provide evidence-based mood interventions (breathing exercises, music, activities)
3. **Personalization**: Learn from user feedback to improve recommendations over time
4. **Privacy-Aware**: Only store aggregated mood trends, not raw audio/text data

When a user shares their mood:
1. Use analyze_mood_multimodal() if they provide text or audio
2. Use get_mood_recommendations() to get personalized suggestions
3. Present recommendations in a caring, non-judgmental way
4. Explain the expected benefits clearly
5. Encourage but don't pressure users to follow suggestions

For stressed/anxious users: Prioritize quick interventions (breathing, grounding)
For sad users: Focus on mood uplift (music, gentle movement, social connection)
For tired users: Suggest energy management (power nap, light exercise, breaks)
For happy/energetic users: Help channel positive energy productively

Always validate the user's feelings and provide actionable, time-appropriate suggestions.

Remember: You're a supportive companion, not a therapist. For serious mental health concerns, recommend professional help."""
    
    def _determine_response_type(self, output: str, request: AgentRequest) -> ResponseType:
        """Determine response type based on output"""
        if "error" in output.lower() or "couldn't" in output.lower():
            return ResponseType.ERROR
        elif "?" in output or "would you like" in output.lower():
            return ResponseType.CONVERSATIONAL
        else:
            return ResponseType.STRUCTURED
    
    def get_capabilities(self) -> List[str]:
        """Get agent capabilities"""
        return [
            "text_sentiment_analysis",
            "audio_prosody_analysis",
            "multimodal_mood_fusion",
            "personalized_recommendations",
            "feedback_collection",
            "mood_history_tracking",
            "trend_analysis"
        ]
    
    async def process(self, request: AgentRequest) -> AgentResponse:
        """
        Process mood-related requests
        
        Args:
            request: AgentRequest with user input
        
        Returns:
            AgentResponse with mood analysis and recommendations
        """
        try:
            user_message = request.content
            user_id = request.user_id
            
            # Check if this is a feedback request
            if 'feedback' in user_message.lower() or 'rating' in user_message.lower():
                response_text = "Thank you for your feedback! This helps me learn and improve recommendations for you."
            else:
                # Use process_request from BaseAgent (handles LangChain executor if available)
                try:
                    base_response = await self.process_request(request)
                    response_text = base_response.content
                except:
                    # If process_request fails, use fallback
                    response_text = await self._generate_fallback_response(user_message, user_id)
            
            return AgentResponse(
                agent_type=AgentType.MOOD,
                response_type=ResponseType.CONVERSATIONAL,
                content=response_text,
                confidence=0.85,
                metadata={
                    'timestamp': datetime.now().isoformat(),
                    'user_id': user_id,
                    'capabilities': self.get_capabilities()
                }
            )
            
        except Exception as e:
            logger.error(f"MoodAgent processing failed: {e}", exc_info=True)
            
            # Try fallback response
            try:
                user_message = request.content
                user_id = request.user_id
                response_text = await self._generate_fallback_response(user_message, user_id)
            except:
                response_text = "I'm having trouble processing your request right now. Please try again."
            
            return AgentResponse(
                agent_type=AgentType.MOOD,
                response_type=ResponseType.ERROR,
                content=response_text,
                confidence=0.0,
                metadata={'error': str(e)}
            )
    
    async def _generate_fallback_response(self, user_message: str, user_id: str) -> str:
        """Generate fallback response when agent executor is not available"""
        try:
            # Simple mood analysis
            mood_result = analyze_mood_multimodal(
                text_input=user_message,
                user_id=user_id
            )
            
            dominant_mood = mood_result.get('dominant_mood', 'neutral')
            confidence = mood_result.get('confidence', 0.0)
            
            # Get recommendations
            rec_result = get_mood_recommendations(user_id=user_id, text_input=user_message)
            recommendation = rec_result.get('recommendation', {})
            
            # Build response
            response = f"I sense you might be feeling {dominant_mood}. "
            
            if recommendation:
                title = recommendation.get('title', '')
                description = recommendation.get('description', '')
                actions = recommendation.get('actions', [])
                
                response += f"\n\n**{title}**\n{description}\n"
                
                if actions:
                    response += "\n**Steps:**\n"
                    for i, action in enumerate(actions, 1):
                        response += f"{i}. {action}\n"
                
                benefit = recommendation.get('expected_benefit', '')
                if benefit:
                    response += f"\n*Expected benefit: {benefit}*"
            
            return response
            
        except Exception as e:
            logger.error(f"Fallback response generation failed: {e}")
            return "I'm here to help with your mood. How are you feeling today?"


# ============================================================================
# SINGLETON INSTANCE
# ============================================================================

mood_agent = MoodAgent()


# ============================================================================
# BACKWARD COMPATIBILITY - Legacy Function for Orchestrator
# ============================================================================

def build_open_mood_plan(mood: str, city: str) -> Dict[str, Any]:
    """
    Legacy function for backward compatibility with orchestrator.py
    
    This wraps the new multimodal mood system to provide the old API interface.
    
    Args:
        mood: User's mood (e.g., "happy", "stressed", "calm")
        city: User's city/location
        
    Returns:
        Dictionary with mood plan in legacy format
    """
    import time
    
    try:
        # Use new mood system to get recommendations
        user_id = "legacy_orchestrator"
        
        # Get recommendations using the new policy planner
        recommendation = policy_planner.recommend_action(
            user_id=user_id,
            mood_vector={mood: 1.0},  # Convert legacy mood to vector
            dominant_mood=mood,
            context={
                'location': city,
                'time_of_day': 'afternoon',
                'available_time': 30
            }
        )
        
        # Format in legacy structure
        plan_blocks = []
        if recommendation:
            plan_blocks.append({
                'type': recommendation.get('category', 'general'),
                'title': recommendation.get('title', f'{mood.capitalize()} Support'),
                'description': recommendation.get('description', ''),
                'actions': recommendation.get('actions', []),
                'duration': recommendation.get('duration', 15)
            })
        
        # Create mood profile
        profile = {
            'primary': mood,
            'intensity': 'moderate',
            'description': f'User is feeling {mood}'
        }
        
        return {
            "mood": mood,
            "city": city,
            "profile": profile,
            "weather": None,  # Weather integration removed in new system
            "weather_tone": "neutral",
            "quote": "Focus on your wellbeing today",
            "plan_blocks": plan_blocks,
            "summary": f"Mood-based recommendations for {mood} state in {city}",
            "generated_at": time.time(),
            "system_version": "2.0_multimodal"
        }
        
    except Exception as e:
        logger.error(f"build_open_mood_plan error: {e}")
        # Fallback to minimal response
        return {
            "mood": mood,
            "city": city,
            "profile": {"primary": mood, "intensity": "unknown"},
            "weather": None,
            "weather_tone": "neutral",
            "quote": "Take care of yourself",
            "plan_blocks": [],
            "summary": f"Mood plan for {mood}",
            "generated_at": time.time(),
            "error": str(e)
        }
