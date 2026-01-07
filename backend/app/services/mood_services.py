"""
Multimodal Mood Detection Microservices
Implements the core components for mood analysis and recommendation
"""
from typing import Dict, Any, List, Optional, Tuple
from datetime import datetime
import logging
import json
import numpy as np
from collections import defaultdict
import time

logger = logging.getLogger(__name__)


class TextSentimentAnalyzer:
    """Text sentiment analysis using transformer-based models"""
    
    def __init__(self):
        self.model = None
        self.tokenizer = None
        self._initialize_model()
    
    def _initialize_model(self):
        """Initialize lightweight sentiment model"""
        try:
            from transformers import pipeline
            # Use distilbert for speed
            self.model = pipeline(
                "sentiment-analysis",
                model="distilbert-base-uncased-finetuned-sst-2-english",
                device=-1  # CPU
            )
            logger.info("Text sentiment model initialized")
        except Exception as e:
            logger.warning(f"Could not load transformer model: {e}. Using rule-based fallback.")
            self.model = None
    
    def analyze(self, text: str) -> Dict[str, Any]:
        """Analyze text sentiment"""
        if not text:
            return {"sentiment": "neutral", "confidence": 0.0, "scores": {}}
        
        if self.model:
            try:
                result = self.model(text[:512])[0]  # Limit text length
                return {
                    "sentiment": result["label"].lower(),
                    "confidence": result["score"],
                    "scores": {result["label"].lower(): result["score"]},
                    "method": "transformer"
                }
            except Exception as e:
                logger.error(f"Transformer analysis failed: {e}")
        
        # Fallback to rule-based
        return self._rule_based_analysis(text)
    
    def _rule_based_analysis(self, text: str) -> Dict[str, Any]:
        """Simple rule-based sentiment analysis"""
        text_lower = text.lower()
        
        positive_words = ['happy', 'great', 'good', 'excellent', 'wonderful', 'amazing', 
                         'love', 'joy', 'excited', 'fantastic', 'perfect', 'best']
        negative_words = ['sad', 'bad', 'terrible', 'awful', 'hate', 'angry', 'upset',
                         'depressed', 'anxious', 'worried', 'stressed', 'frustrated']
        
        pos_count = sum(1 for word in positive_words if word in text_lower)
        neg_count = sum(1 for word in negative_words if word in text_lower)
        
        if pos_count > neg_count:
            sentiment = "positive"
            confidence = min(0.5 + (pos_count * 0.1), 0.95)
        elif neg_count > pos_count:
            sentiment = "negative"
            confidence = min(0.5 + (neg_count * 0.1), 0.95)
        else:
            sentiment = "neutral"
            confidence = 0.5
        
        return {
            "sentiment": sentiment,
            "confidence": confidence,
            "scores": {sentiment: confidence},
            "method": "rule_based"
        }


class MoodFusionService:
    """Fuses multimodal signals into a probabilistic mood vector"""
    
    # Mood categories mapping
    MOOD_CATEGORIES = {
        'happy': 0, 'sad': 1, 'stressed': 2, 'calm': 3,
        'anxious': 4, 'energetic': 5, 'tired': 6, 'neutral': 7
    }
    
    def __init__(self):
        # Weights for different modalities
        self.weights = {
            'text': 0.4,
            'voice': 0.3,
            'video': 0.3,
            'context': 0.2
        }
    
    def fuse_signals(self, signals: Dict[str, Dict[str, float]], context: Optional[Dict] = None) -> Dict[str, float]:
        """
        Fuse multimodal signals into mood probability distribution
        
        Args:
            signals: Dict with keys like 'text', 'voice', 'video' containing mood probabilities
            context: Optional context data (time, calendar, etc.)
        
        Returns:
            Mood probability vector
        """
        # Initialize mood vector
        mood_vector = defaultdict(float)
        total_weight = 0.0
        
        # Process each modality
        for modality, signal_data in signals.items():
            if modality in self.weights and signal_data:
                weight = self.weights[modality]
                
                # Normalize signal if needed
                if isinstance(signal_data, dict):
                    for mood, prob in signal_data.items():
                        mood_vector[mood] += prob * weight
                        total_weight += weight
        
        # Apply context adjustments
        if context:
            mood_vector = self._apply_context_adjustment(mood_vector, context)
        
        # Normalize to probabilities
        if total_weight > 0:
            for mood in mood_vector:
                mood_vector[mood] /= total_weight
        
        # Ensure all moods have a value
        for mood in self.MOOD_CATEGORIES:
            if mood not in mood_vector:
                mood_vector[mood] = 0.0
        
        return dict(mood_vector)
    
    def _apply_context_adjustment(self, mood_vector: Dict[str, float], context: Dict) -> Dict[str, float]:
        """Apply contextual adjustments to mood probabilities"""
        time_of_day = context.get('time_of_day')
        
        # Time-based adjustments
        if time_of_day == 'morning':
            mood_vector['energetic'] *= 1.2
            mood_vector['tired'] *= 0.8
        elif time_of_day == 'night':
            mood_vector['tired'] *= 1.3
            mood_vector['energetic'] *= 0.7
        
        # Weather-based (if available)
        weather = context.get('weather')
        if weather:
            if 'rain' in weather.lower() or 'cloudy' in weather.lower():
                mood_vector['sad'] *= 1.1
                mood_vector['calm'] *= 1.1
            elif 'sunny' in weather.lower() or 'clear' in weather.lower():
                mood_vector['happy'] *= 1.2
                mood_vector['energetic'] *= 1.1
        
        return mood_vector
    
    def get_dominant_mood(self, mood_vector: Dict[str, float]) -> Tuple[str, float]:
        """Get the dominant mood and its confidence"""
        if not mood_vector:
            return ('neutral', 0.5)
        
        dominant_mood = max(mood_vector.items(), key=lambda x: x[1])
        return dominant_mood


class PolicyPlannerAgent:
    """Autonomous decision-maker for mood-based recommendations"""
    
    def __init__(self):
        self.action_history = []
        self.feedback_history = []
    
    def plan_action(self, mood_vector: Dict[str, float], context: Dict[str, Any]) -> Dict[str, Any]:
        """
        Plan action based on mood and context
        
        Args:
            mood_vector: Probabilistic mood distribution
            context: User context (time, location, calendar, etc.)
        
        Returns:
            Recommended action with details
        """
        dominant_mood, confidence = self._get_dominant_mood(mood_vector)
        
        # Get contextual constraints
        available_time = context.get('available_time', 30)  # minutes
        location_type = context.get('location_type', 'home')
        upcoming_events = context.get('upcoming_events', [])
        
        # Rule-based policy (MVP)
        recommendations = self._apply_rules(
            dominant_mood, confidence, available_time, 
            location_type, upcoming_events, mood_vector
        )
        
        # Select best recommendation
        selected = self._select_recommendation(recommendations, context)
        
        # Log action
        self.action_history.append({
            'timestamp': time.time(),
            'mood': dominant_mood,
            'confidence': confidence,
            'action': selected,
            'context': context
        })
        
        return selected
    
    def _get_dominant_mood(self, mood_vector: Dict[str, float]) -> Tuple[str, float]:
        """Extract dominant mood"""
        if not mood_vector:
            return ('neutral', 0.5)
        return max(mood_vector.items(), key=lambda x: x[1])
    
    def _apply_rules(self, mood: str, confidence: float, available_time: int,
                     location: str, upcoming_events: List, mood_vector: Dict) -> List[Dict]:
        """Apply rule-based policy"""
        recommendations = []
        
        # High stress + near meeting → quick intervention
        if mood == 'stressed' and confidence > 0.6:
            if upcoming_events and available_time < 30:
                recommendations.append({
                    'type': 'breathing_exercise',
                    'priority': 10,
                    'title': 'Quick Stress Relief',
                    'description': '2-minute box breathing before your meeting',
                    'duration': 2,
                    'actions': ['Box breathing: Inhale 4s, Hold 4s, Exhale 4s, Hold 4s', 'Repeat 3-5 cycles'],
                    'expected_benefit': 'Reduce stress by 30-40%'
                })
            else:
                recommendations.append({
                    'type': 'meditation',
                    'priority': 8,
                    'title': '10-Minute Calm Session',
                    'description': 'Guided meditation to ease stress',
                    'duration': 10,
                    'actions': ['Find quiet space', 'Use Calm or Headspace app', 'Focus on breath'],
                    'expected_benefit': 'Significant stress reduction'
                })
        
        # Sadness → mood lift
        if mood == 'sad' and confidence > 0.5:
            recommendations.append({
                'type': 'playlist',
                'priority': 7,
                'title': 'Mood Uplift Playlist',
                'description': 'Curated upbeat music to lift your spirits',
                'duration': 15,
                'actions': ['Play uplifting playlist', 'Light movement/dance if comfortable'],
                'playlist_genre': 'upbeat_pop',
                'expected_benefit': 'Mood improvement'
            })
            
            recommendations.append({
                'type': 'activity',
                'priority': 6,
                'title': 'Gentle Movement',
                'description': '10-minute walk or light exercise',
                'duration': 10,
                'actions': ['Short walk outside if possible', 'Or gentle indoor stretching'],
                'expected_benefit': 'Endorphin boost'
            })
        
        # Anxiety → grounding
        if mood == 'anxious' and confidence > 0.5:
            recommendations.append({
                'type': 'grounding_exercise',
                'priority': 9,
                'title': '5-4-3-2-1 Grounding',
                'description': 'Sensory grounding technique',
                'duration': 5,
                'actions': [
                    '5 things you can see',
                    '4 things you can touch',
                    '3 things you can hear',
                    '2 things you can smell',
                    '1 thing you can taste'
                ],
                'expected_benefit': 'Immediate anxiety reduction'
            })
        
        # Tiredness → energy or rest
        if mood == 'tired' and confidence > 0.6:
            if available_time < 15:
                recommendations.append({
                    'type': 'quick_boost',
                    'priority': 7,
                    'title': 'Quick Energy Boost',
                    'description': '5-minute power-up',
                    'duration': 5,
                    'actions': ['Splash cold water on face', 'Deep breathing', 'Light stretching'],
                    'expected_benefit': 'Temporary energy increase'
                })
            else:
                recommendations.append({
                    'type': 'power_nap',
                    'priority': 8,
                    'title': '15-Minute Power Nap',
                    'description': 'Short nap for energy restoration',
                    'duration': 15,
                    'actions': ['Find quiet spot', 'Set alarm for 15 minutes', 'Close eyes and rest'],
                    'expected_benefit': 'Significant energy restoration'
                })
        
        # Happy/Energetic → channeling
        if mood in ['happy', 'energetic'] and confidence > 0.6:
            recommendations.append({
                'type': 'productive_task',
                'priority': 7,
                'title': 'Channel Your Energy',
                'description': 'Tackle a meaningful task',
                'duration': available_time,
                'actions': ['Pick one important task', 'Set timer', 'Focus sprint'],
                'expected_benefit': 'Productive accomplishment'
            })
        
        # Calm → maintain
        if mood == 'calm' and confidence > 0.5:
            recommendations.append({
                'type': 'maintenance',
                'priority': 5,
                'title': 'Sustain Your Calm',
                'description': 'Activities to maintain equilibrium',
                'duration': 10,
                'actions': ['Gentle music', 'Mindful tea/coffee', 'Light reading'],
                'expected_benefit': 'Sustained calmness'
            })
        
        # UI theme suggestions
        if mood == 'stressed' or mood == 'anxious':
            recommendations.append({
                'type': 'ui_theme',
                'priority': 3,
                'title': 'Calming Interface',
                'description': 'Switch to calming color theme',
                'duration': 0,
                'actions': ['Change to blue/green theme', 'Reduce screen brightness'],
                'theme': 'calm_blue',
                'expected_benefit': 'Visual stress reduction'
            })
        
        return recommendations
    
    def _select_recommendation(self, recommendations: List[Dict], context: Dict) -> Dict:
        """Select best recommendation based on priority and context"""
        if not recommendations:
            return {
                'type': 'message',
                'title': 'All Good!',
                'description': 'You seem to be doing well. Keep it up!',
                'actions': [],
                'priority': 1
            }
        
        # Sort by priority
        recommendations.sort(key=lambda x: x.get('priority', 0), reverse=True)
        
        # Return highest priority that fits time constraint
        available_time = context.get('available_time', 30)
        for rec in recommendations:
            if rec.get('duration', 0) <= available_time:
                return rec
        
        return recommendations[0]
    
    def record_feedback(self, action_id: str, feedback: Dict[str, Any]):
        """Record user feedback for learning"""
        self.feedback_history.append({
            'timestamp': time.time(),
            'action_id': action_id,
            'feedback': feedback
        })
        
        # TODO: Implement reinforcement learning update
        logger.info(f"Feedback recorded: {feedback}")


class StateStore:
    """User profile and mood history storage"""
    
    def __init__(self):
        self.profiles = {}
        self.mood_history = defaultdict(list)
    
    def get_user_profile(self, user_id: str) -> Dict[str, Any]:
        """Get user profile"""
        if user_id not in self.profiles:
            self.profiles[user_id] = {
                'user_id': user_id,
                'baseline_mood': 'neutral',
                'preferences': {},
                'privacy_flags': {'store_history': True},
                'created_at': time.time()
            }
        return self.profiles[user_id]
    
    def update_profile(self, user_id: str, updates: Dict[str, Any]):
        """Update user profile"""
        profile = self.get_user_profile(user_id)
        profile.update(updates)
        profile['updated_at'] = time.time()
    
    def add_mood_entry(self, user_id: str, mood_data: Dict[str, Any]):
        """Add mood history entry"""
        profile = self.get_user_profile(user_id)
        if profile.get('privacy_flags', {}).get('store_history', True):
            entry = {
                'timestamp': time.time(),
                **mood_data
            }
            self.mood_history[user_id].append(entry)
            
            # Keep only last 100 entries
            if len(self.mood_history[user_id]) > 100:
                self.mood_history[user_id] = self.mood_history[user_id][-100:]
    
    def get_mood_history(self, user_id: str, limit: int = 10) -> List[Dict]:
        """Get recent mood history"""
        return self.mood_history[user_id][-limit:] if user_id in self.mood_history else []
    
    def get_mood_trends(self, user_id: str) -> Dict[str, Any]:
        """Analyze mood trends"""
        history = self.get_mood_history(user_id, limit=50)
        if not history:
            return {}
        
        mood_counts = defaultdict(int)
        for entry in history:
            mood = entry.get('dominant_mood')
            if mood:
                mood_counts[mood] += 1
        
        total = len(history)
        mood_distribution = {mood: count/total for mood, count in mood_counts.items()}
        
        return {
            'total_entries': total,
            'mood_distribution': mood_distribution,
            'most_common_mood': max(mood_counts.items(), key=lambda x: x[1])[0] if mood_counts else 'neutral'
        }


# Global instances
text_analyzer = TextSentimentAnalyzer()
mood_fusion = MoodFusionService()
policy_planner = PolicyPlannerAgent()
state_store = StateStore()
