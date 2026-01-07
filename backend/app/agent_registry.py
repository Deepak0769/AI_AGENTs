"""
Agent Registry for managing all available agents in the multi-agent system
"""
from typing import Dict, List, Any, Union
from app.agents.base_agent import BaseAgent
from app.agents.travel_agent import TravelAgent
from app.agents.fitness_agent import FitnessAgent
from app.agents.mood_agent import MoodAgent
from app.agents.itinerary_agent import ItineraryAgent
from app.agents.weather_agent import WeatherAgent
from app.agents.task_agent import TaskAgent
from app.models import AgentType
import logging

logger = logging.getLogger(__name__)


class AgentRegistry:
    """Registry for managing all available agents"""
    
    def __init__(self):
        self.agents: Dict[str, BaseAgent] = {}
        self.agent_metadata: Dict[str, Dict[str, Any]] = {}
        self._initialize_agents()
    
    def _initialize_agents(self):
        """Initialize all available agents"""
        try:
            # Core agents
            self.agents[AgentType.TRAVEL.value] = TravelAgent()
            
            # Lifestyle and productivity agents
            self.agents["fitness"] = FitnessAgent()
            self.agents["mood"] = MoodAgent()
            self.agents["itinerary"] = ItineraryAgent()
            self.agents["weather"] = WeatherAgent()
            self.agents["task"] = TaskAgent()
            
            # Initialize metadata for each agent
            self._initialize_metadata()
            
            logger.info(f"Successfully initialized {len(self.agents)} agents")
            
        except Exception as e:
            logger.error(f"Error initializing agents: {e}")
            raise
    
    def _initialize_metadata(self):
        """Initialize metadata for all agents"""
        for agent_key, agent in self.agents.items():
            self.agent_metadata[agent_key] = {
                "name": agent.name,
                "description": agent.description,
                "agent_type": getattr(agent, 'agent_type', AgentType.CUSTOM),
                "capabilities": agent.get_capabilities(),
                "keywords": self._get_agent_keywords(agent_key),
                "priority": self._get_agent_priority(agent_key),
                "status": "active"
            }
    
    def _get_agent_keywords(self, agent_key: str) -> List[str]:
        """Get keywords associated with each agent for routing"""
        keywords_map = {
            "music": ["music", "song", "playlist", "artist", "album", "spotify", "listen", "genre", "band", "singer", "track", "tune", "mood music"],
            "travel": ["travel", "flight", "trip", "vacation", "hotel", "destination", "booking", "airline", "airport", "journey"],
            "movie": ["movie", "film", "cinema", "theater", "ticket", "showtime", "actor", "director", "rating", "review", "watch", "recommend", "action", "comedy", "horror", "drama", "thriller", "sci-fi", "romance", "animation", "documentary"],
            "fitness": ["fitness", "diet", "exercise", "health", "nutrition", "workout", "restaurant", "healthy", "meal", "calories", "protein", "jogging", "running", "gym", "route"],
            "mood": ["mood", "feeling", "emotion", "happy", "sad", "stressed", "anxious", "activity", "cheer up", "boost mood"],
            "itinerary": ["itinerary", "plan trip", "schedule travel", "day plan", "activities", "sightseeing", "tourist", "attractions", "local tips", "hidden gems"],
            "weather": ["weather", "forecast", "temperature", "rain", "sunny", "cloudy", "climate", "alert", "storm", "conditions"],
            "task": ["task", "schedule", "todo", "deadline", "reminder", "productivity", "manage task", "complete task", "organize", "appointment", "meeting", "calendar"]
        }
        return keywords_map.get(agent_key, [])
    
    def _get_agent_priority(self, agent_key: str) -> int:
        """Get priority for agent routing (higher number = higher priority)"""
        priority_map = {
            "music": 8,
            "travel": 8,
            "movie": 8,
            "fitness": 7,
            "mood": 6,
            "itinerary": 7,
            "weather": 6,
            "task": 7
        }
        return priority_map.get(agent_key, 5)
    
    def get_agent(self, agent_key: str) -> BaseAgent:
        """Get agent by key"""
        return self.agents.get(agent_key)
    
    def get_all_agents(self) -> Dict[str, BaseAgent]:
        """Get all registered agents"""
        return self.agents.copy()
    
    def get_agent_metadata(self, agent_key: str = None) -> Union[Dict[str, Any], Dict[str, Dict[str, Any]]]:
        """Get metadata for specific agent or all agents"""
        if agent_key:
            return self.agent_metadata.get(agent_key, {})
        return self.agent_metadata.copy()
    
    def get_agents_by_capability(self, capability: str) -> List[str]:
        """Get agents that have a specific capability"""
        matching_agents = []
        for agent_key, metadata in self.agent_metadata.items():
            if any(capability.lower() in cap.lower() for cap in metadata.get("capabilities", [])):
                matching_agents.append(agent_key)
        return matching_agents
    
    def search_agents_by_keywords(self, text: str) -> List[tuple]:
        """Search agents by keywords in text, return sorted by relevance"""
        text_lower = text.lower()
        agent_scores = []
        
        for agent_key, metadata in self.agent_metadata.items():
            score = 0
            keywords = metadata.get("keywords", [])
            
            # Calculate relevance score
            for keyword in keywords:
                if keyword.lower() in text_lower:
                    # Exact match gets higher score
                    if keyword.lower() == text_lower.strip():
                        score += 10
                    # Phrase match gets medium score
                    elif len(keyword.split()) > 1 and keyword.lower() in text_lower:
                        score += 5
                    # Word match gets base score
                    else:
                        score += 2
            
            if score > 0:
                # Apply priority multiplier
                priority = metadata.get("priority", 5)
                final_score = score * (priority / 10)
                agent_scores.append((agent_key, final_score))
        
        # Sort by score (descending)
        agent_scores.sort(key=lambda x: x[1], reverse=True)
        return agent_scores
    
    def get_agent_suggestions(self, agent_key: str) -> List[str]:
        """Get related agent suggestions"""
        if agent_key not in self.agents:
            return []
        
        # Define agent relationships
        relationships = {
            "music": ["mood", "fitness"],
            "travel": ["itinerary", "weather"],
            "movie": ["mood"],
            "fitness": ["mood", "weather"],
            "mood": ["music", "fitness", "weather"],
            "itinerary": ["travel", "weather"],
            "weather": ["travel", "itinerary", "fitness"],
            "task": ["fitness"]
        }
        
        return relationships.get(agent_key, [])
    
    def is_agent_available(self, agent_key: str) -> bool:
        """Check if agent is available and active"""
        if agent_key not in self.agents:
            return False
        
        metadata = self.agent_metadata.get(agent_key, {})
        return metadata.get("status") == "active"
    
    def get_agent_stats(self) -> Dict[str, Any]:
        """Get statistics about registered agents"""
        total_agents = len(self.agents)
        active_agents = sum(1 for meta in self.agent_metadata.values() if meta.get("status") == "active")
        
        agents_by_type = {}
        for metadata in self.agent_metadata.values():
            agent_type = str(metadata.get("agent_type", "unknown"))
            agents_by_type[agent_type] = agents_by_type.get(agent_type, 0) + 1
        
        total_capabilities = sum(len(meta.get("capabilities", [])) for meta in self.agent_metadata.values())
        
        return {
            "total_agents": total_agents,
            "active_agents": active_agents,
            "agents_by_type": agents_by_type,
            "total_capabilities": total_capabilities,
            "average_capabilities_per_agent": round(total_capabilities / max(total_agents, 1), 1)
        }
    
    def health_check(self) -> Dict[str, Any]:
        """Perform health check on all agents"""
        health_status = {
            "overall_status": "healthy",
            "total_agents": len(self.agents),
            "agent_status": {},
            "issues": []
        }
        
        for agent_key, agent in self.agents.items():
            try:
                # Basic health check - try to get capabilities
                capabilities = agent.get_capabilities()
                health_status["agent_status"][agent_key] = {
                    "status": "healthy",
                    "capabilities_count": len(capabilities)
                }
            except Exception as e:
                health_status["agent_status"][agent_key] = {
                    "status": "unhealthy",
                    "error": str(e)
                }
                health_status["issues"].append(f"Agent {agent_key}: {str(e)}")
        
        # Determine overall status
        unhealthy_count = sum(1 for status in health_status["agent_status"].values() if status["status"] == "unhealthy")
        if unhealthy_count > 0:
            if unhealthy_count >= len(self.agents) / 2:
                health_status["overall_status"] = "critical"
            else:
                health_status["overall_status"] = "degraded"
        
        return health_status


# Global agent registry instance
agent_registry = AgentRegistry()