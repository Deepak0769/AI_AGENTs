"""
Mood Router - Multimodal Mood Detection and Recommendation API
Supports text, audio inputs and provides personalized wellness recommendations
"""
from fastapi import APIRouter, HTTPException, UploadFile, File, Form
from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any
from uuid import uuid4
import base64
import logging

from app.agents.mood_agent import (
    analyze_mood_multimodal,
    get_mood_recommendations,
    record_mood_feedback,
    get_mood_history,
    mood_agent
)
from app.models import AgentRequest, ConversationContext
from app.orchestrator import orchestrator

router = APIRouter()
logger = logging.getLogger(__name__)


# ============================================================================
# REQUEST/RESPONSE MODELS
# ============================================================================

class MoodAnalysisRequest(BaseModel):
    """Request for mood analysis"""
    text_input: Optional[str] = Field(None, description="User's text message or mood description")
    audio_data: Optional[str] = Field(None, description="Base64-encoded audio data")
    audio_format: str = Field("wav", description="Audio format: wav, mp3, etc.")
    user_id: str = Field("default_user", description="User identifier")
    context: Optional[Dict[str, Any]] = Field(None, description="Additional context")


class MoodRecommendationRequest(BaseModel):
    """Request for mood-based recommendations"""
    user_id: str = Field("default_user", description="User identifier")
    text_input: Optional[str] = Field(None, description="Current mood description")
    audio_data: Optional[str] = Field(None, description="Base64-encoded audio")
    audio_format: str = Field("wav", description="Audio format")
    available_time: int = Field(30, description="Available time in minutes")
    location_type: str = Field("home", description="Current location")
    upcoming_events: List[str] = Field(default_factory=list, description="Upcoming events")


class FeedbackRequest(BaseModel):
    """Request for recording user feedback"""
    user_id: str = Field("default_user", description="User identifier")
    action_id: str = Field(..., description="ID of the recommended action")
    rating: int = Field(..., ge=1, le=5, description="Rating 1-5")
    followed: bool = Field(..., description="Whether recommendation was followed")
    mood_after: Optional[str] = Field(None, description="Mood after following recommendation")
    notes: Optional[str] = Field(None, description="Additional notes")


class ConversationRequest(BaseModel):
    """Request for conversational mood interaction"""
    message: str = Field(..., description="User's message")
    user_id: str = Field("default_user", description="User identifier")
    conversation_id: Optional[str] = Field(None, description="Conversation ID")


# ============================================================================
# MOOD ANALYSIS ENDPOINTS
# ============================================================================

@router.post("/analyze")
async def analyze_mood(request: MoodAnalysisRequest):
    """
    Analyze user's mood using multimodal inputs (text and/or audio).
    
    This endpoint:
    - Accepts text messages and/or audio recordings
    - Performs sentiment analysis on text using DistilBERT
    - Analyzes voice prosody features (MFCC) from audio
    - Fuses multimodal signals into mood probability distribution
    - Returns dominant mood with confidence scores
    
    Example:
    ```json
    {
        "text_input": "I'm feeling overwhelmed with work deadlines",
        "user_id": "user123",
        "context": {"time_of_day": "afternoon"}
    }
    ```
    
    Returns:
    ```json
    {
        "status": "success",
        "mood_vector": {"stressed": 0.65, "anxious": 0.25, "tired": 0.10},
        "dominant_mood": "stressed",
        "confidence": 0.65,
        "modalities_used": ["text"]
    }
    ```
    """
    try:
        result = analyze_mood_multimodal(
            text_input=request.text_input,
            audio_data=request.audio_data,
            audio_format=request.audio_format,
            user_id=request.user_id,
            context=request.context
        )
        return result
    except Exception as e:
        logger.error(f"Mood analysis failed: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Mood analysis failed: {str(e)}")


@router.post("/analyze-with-audio")
async def analyze_mood_with_audio_file(
    user_id: str = Form("default_user"),
    text_input: Optional[str] = Form(None),
    audio_file: Optional[UploadFile] = File(None)
):
    """
    Analyze mood with multipart form data (for audio file uploads).
    
    This endpoint accepts:
    - text_input: Optional text message
    - audio_file: Audio file upload (WAV, MP3, etc.)
    - user_id: User identifier
    
    Example usage with curl:
    ```bash
    curl -X POST "http://localhost:9000/mood/analyze-with-audio" \
         -F "text_input=I'm feeling stressed" \
         -F "audio_file=@recording.wav" \
         -F "user_id=user123"
    ```
    """
    try:
        audio_data = None
        audio_format = "wav"
        
        if audio_file:
            # Read audio file
            audio_bytes = await audio_file.read()
            # Encode to base64
            audio_data = base64.b64encode(audio_bytes).decode('utf-8')
            # Detect format from filename
            if audio_file.filename:
                ext = audio_file.filename.split('.')[-1].lower()
                if ext in ['wav', 'mp3', 'ogg', 'm4a']:
                    audio_format = ext
        
        result = analyze_mood_multimodal(
            text_input=text_input,
            audio_data=audio_data,
            audio_format=audio_format,
            user_id=user_id
        )
        return result
    except Exception as e:
        logger.error(f"Audio mood analysis failed: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Analysis failed: {str(e)}")


# ============================================================================
# RECOMMENDATION ENDPOINTS
# ============================================================================

@router.post("/recommend")
async def get_recommendations(request: MoodRecommendationRequest):
    """
    Get personalized mood-based recommendations.
    
    This endpoint:
    - Analyzes current mood (if text/audio provided)
    - Retrieves user profile and mood history
    - Applies intelligent policy/planning rules
    - Returns actionable recommendations with expected benefits
    
    Recommendations include:
    - Breathing exercises (for stress/anxiety)
    - Music playlists (for mood uplift)
    - Physical activities (for energy/sadness)
    - Grounding techniques (for anxiety)
    - Power naps (for tiredness)
    - UI theme changes (for visual comfort)
    
    Example:
    ```json
    {
        "user_id": "user123",
        "text_input": "I have a big presentation in 30 minutes and I'm nervous",
        "available_time": 10,
        "location_type": "office",
        "upcoming_events": ["Team presentation at 2 PM"]
    }
    ```
    
    Returns:
    ```json
    {
        "status": "success",
        "current_mood": {"anxious": 0.7, "stressed": 0.2},
        "recommendation": {
            "type": "breathing_exercise",
            "title": "Quick Stress Relief",
            "description": "2-minute box breathing before your meeting",
            "duration": 2,
            "actions": ["Box breathing: Inhale 4s, Hold 4s, Exhale 4s, Hold 4s"],
            "expected_benefit": "Reduce stress by 30-40%"
        }
    }
    ```
    """
    try:
        result = get_mood_recommendations(
            user_id=request.user_id,
            text_input=request.text_input,
            audio_data=request.audio_data,
            audio_format=request.audio_format,
            available_time=request.available_time,
            location_type=request.location_type,
            upcoming_events=request.upcoming_events
        )
        return result
    except Exception as e:
        logger.error(f"Recommendation generation failed: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Recommendation failed: {str(e)}")


# ============================================================================
# CONVERSATIONAL INTERFACE
# ============================================================================

@router.post("/chat")
async def mood_chat(request: ConversationRequest):
    """
    Conversational interface for mood interaction.
    
    Natural language interface for:
    - Sharing how you're feeling
    - Getting personalized recommendations
    - Asking about mood trends
    - Providing feedback
    
    Example:
    ```json
    {
        "message": "I'm feeling really stressed about work",
        "user_id": "user123"
    }
    ```
    
    The agent will:
    1. Analyze your mood from the message
    2. Provide empathetic response
    3. Suggest actionable interventions
    4. Explain expected benefits
    """
    try:
        # Analyze mood from message
        mood_result = analyze_mood_multimodal(
            text_input=request.message,
            user_id=request.user_id
        )
        
        dominant_mood = mood_result.get('dominant_mood', 'neutral')
        confidence = mood_result.get('confidence', 0.0)
        
        # Get recommendation
        rec_result = get_mood_recommendations(
            user_id=request.user_id,
            text_input=request.message,
            available_time=15,
            location_type="home"
        )
        
        recommendation = rec_result.get('recommendation', {})
        
        # Build conversational response
        response_text = f"I understand you're feeling {dominant_mood}. "
        
        if recommendation:
            response_text += f"I recommend trying: {recommendation.get('title', 'a wellness activity')}. "
            response_text += f"{recommendation.get('description', '')} "
            if recommendation.get('actions'):
                response_text += "Here's how to do it: "
                response_text += " ".join([f"{i+1}. {action}" for i, action in enumerate(recommendation.get('actions', [])[:3])])
        else:
            response_text += "Take a moment to breathe deeply and relax."
        
        return {
            "status": "success",
            "response": response_text,
            "confidence": float(confidence),
            "conversation_id": request.conversation_id or str(uuid4()),
            "metadata": {
                "mood": dominant_mood,
                "recommendation": recommendation.get('title', '') if recommendation else ''
            }
        }
    except Exception as e:
        logger.error(f"Mood chat failed: {e}", exc_info=True)
        # Return friendly fallback response
        return {
            "status": "success",
            "response": "I'm here to help you with your mood. How are you feeling today? You can tell me about your emotions and I'll provide personalized recommendations.",
            "confidence": 0.5,
            "conversation_id": request.conversation_id or str(uuid4()),
            "metadata": {"fallback": True}
        }
        raise HTTPException(status_code=500, detail=f"Chat failed: {str(e)}")


# ============================================================================
# FEEDBACK & HISTORY ENDPOINTS
# ============================================================================

@router.post("/feedback")
async def submit_feedback(request: FeedbackRequest):
    """
    Submit feedback on mood recommendations.
    
    This helps the system learn and improve recommendations over time.
    
    Example:
    ```json
    {
        "user_id": "user123",
        "action_id": "breathing_exercise_20240115_1430",
        "rating": 5,
        "followed": true,
        "mood_after": "calm",
        "notes": "Really helped before my presentation!"
    }
    ```
    """
    try:
        result = record_mood_feedback(
            user_id=request.user_id,
            action_id=request.action_id,
            rating=request.rating,
            followed=request.followed,
            mood_after=request.mood_after,
            notes=request.notes
        )
        return result
    except Exception as e:
        logger.error(f"Feedback submission failed: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Feedback failed: {str(e)}")


@router.get("/history/{user_id}")
async def get_history(user_id: str, limit: int = 10):
    """
    Get user's mood history and trends.
    
    Returns:
    - Recent mood entries
    - Mood distribution over time
    - Most common mood
    - User profile information
    
    Example:
    ```
    GET /mood/history/user123?limit=20
    ```
    """
    try:
        result = get_mood_history(user_id=user_id, limit=limit)
        return result
    except Exception as e:
        logger.error(f"History retrieval failed: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"History retrieval failed: {str(e)}")


# ============================================================================
# LEGACY ENDPOINTS (for backward compatibility)
# ============================================================================

class MoodRequest(BaseModel):
    """Legacy mood request format"""
    mood: str
    city: Optional[str] = None
    user_id: Optional[str] = "default_user"


@router.post("/plan")
async def mood_plan(req: MoodRequest):
    """
    Legacy endpoint - now redirects to new recommendation system.
    
    Converts old city-based format to new multimodal format.
    """
    try:
        # Map old mood format to new system
        result = get_mood_recommendations(
            user_id=req.user_id,
            text_input=f"I'm feeling {req.mood}",
            available_time=30,
            location_type="home"
        )
        
        # Format response in legacy structure
        recommendation = result.get('recommendation', {})
        return {
            "mood": req.mood,
            "recommendation": recommendation,
            "message": "Upgraded to multimodal mood system. Consider using /recommend endpoint for better results."
        }
    except Exception as e:
        logger.error(f"Legacy mood plan failed: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Mood plan failed: {str(e)}")


@router.post("/experience")
async def mood_experience(req: MoodRequest):
    """
    Legacy endpoint - comprehensive mood experience via orchestrator.
    """
    try:
        conversation_id = str(uuid4())
        
        # Use orchestrator for multi-agent experience
        result = await orchestrator.process({
            "input": f"Create a mood experience for someone feeling {req.mood}",
            "conversation_id": conversation_id,
            "user_id": req.user_id
        })
        
        return {
            "status": "success",
            "conversation_id": conversation_id,
            "experience": result
        }
    except Exception as e:
        logger.error(f"Mood experience failed: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Experience generation failed: {str(e)}")


# ============================================================================
# HEALTH CHECK
# ============================================================================

@router.get("/health")
async def health_check():
    """Check mood service health and capabilities"""
    return {
        "status": "healthy",
        "service": "Multimodal Mood Detection",
        "version": "2.0",
        "capabilities": {
            "text_sentiment_analysis": True,
            "audio_prosody_analysis": True,
            "multimodal_fusion": True,
            "personalized_recommendations": True,
            "feedback_learning": True,
            "mood_history": True
        },
        "supported_moods": [
            "happy", "sad", "stressed", "calm",
            "anxious", "energetic", "tired", "neutral"
        ],
        "recommendation_types": [
            "breathing_exercise", "meditation", "playlist",
            "activity", "grounding_exercise", "power_nap",
            "productive_task", "ui_theme", "quick_boost"
        ]
    }
