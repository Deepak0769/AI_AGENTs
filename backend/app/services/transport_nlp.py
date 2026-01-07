"""
Natural Language Processing for Transport queries
Uses LLM to understand user intent and extract route parameters
"""
from typing import Dict, Any, Optional, Tuple
import logging
import re
from datetime import datetime, timedelta

logger = logging.getLogger(__name__)


class TransportNLPProcessor:
    """Process natural language transport queries using LLM"""
    
    def __init__(self, llm=None):
        """Initialize with LLM instance"""
        self.llm = llm
        
    def process_query(self, user_query: str) -> Dict[str, Any]:
        """
        Process natural language transport query
        
        Args:
            user_query: Natural language query like "recommend transport from Bangalore to Mysore"
            
        Returns:
            Structured query parameters including origin, destination, preferences
        """
        logger.info(f"Processing transport query: {user_query}")
        
        # Extract basic information using regex patterns first
        extracted = self._extract_with_patterns(user_query)
        logger.info(f"Regex extraction result: {extracted}")
        
        # If LLM is available, use it to enhance extraction
        if self.llm:
            try:
                logger.info("Using LLM for enhanced extraction...")
                llm_extracted = self._extract_with_llm(user_query)
                logger.info(f"LLM extraction result: {llm_extracted}")
                # Merge LLM results with regex results, LLM takes precedence
                extracted.update({k: v for k, v in llm_extracted.items() if v})
            except Exception as e:
                logger.warning(f"LLM extraction failed: {e}, using regex only")
        else:
            logger.warning("LLM not available, using regex-only extraction")
        
        logger.info(f"Final extracted parameters: {extracted}")
        return extracted
    
    def _extract_with_patterns(self, query: str) -> Dict[str, Any]:
        """Extract transport parameters using regex patterns"""
        query_lower = query.lower()
        
        result = {
            "origin": None,
            "destination": None,
            "preference": "fastest",
            "depart_at": None,
            "original_query": query
        }
        
        # Extract origin and destination
        # Pattern: "from X to Y" or "X to Y"
        # More restrictive pattern that excludes common prefixes
        from_to_pattern = r'from\s+([a-zA-Z][a-zA-Z\s]+?)\s+to\s+([a-zA-Z][a-zA-Z\s]+?)(?:\s+with|\s+in|\s+by|\s+at|\s+tomorrow|\s+tonight|\s+now|$|[,.])'
        match = re.search(from_to_pattern, query, re.IGNORECASE)
        if match:
            result["origin"] = match.group(1).strip()
            result["destination"] = match.group(2).strip()
        
        # Extract preference
        if any(word in query_lower for word in ["cheap", "cheapest", "low cost", "minimal cost", "economical"]):
            result["preference"] = "cheapest"
        elif any(word in query_lower for word in ["fast", "fastest", "quick", "speedy"]):
            result["preference"] = "fastest"
        elif any(word in query_lower for word in ["comfort", "comfortable", "relaxed"]):
            result["preference"] = "comfortable"
        
        # Extract time preferences
        if any(word in query_lower for word in ["morning", "tomorrow morning"]):
            tomorrow = datetime.now() + timedelta(days=1)
            result["depart_at"] = tomorrow.replace(hour=9, minute=0, second=0).isoformat()
        elif any(word in query_lower for word in ["evening", "tonight"]):
            today = datetime.now()
            result["depart_at"] = today.replace(hour=18, minute=0, second=0).isoformat()
        elif "now" in query_lower or "immediately" in query_lower:
            result["depart_at"] = datetime.now().isoformat()
        
        return result
    
    def _extract_with_llm(self, query: str) -> Dict[str, Any]:
        """Extract transport parameters using LLM"""
        prompt = f"""Extract transport route information from this query:
"{query}"

Provide:
1. Origin city/location
2. Destination city/location
3. Preference (fastest/cheapest/comfortable)
4. Time (if mentioned, in ISO format or description)

Format your response as:
Origin: [city name]
Destination: [city name]
Preference: [fastest/cheapest/comfortable]
Time: [ISO timestamp or "now" or "not specified"]

Be concise and extract only what is explicitly mentioned."""

        try:
            if not self.llm:
                logger.error("LLM not initialized for transport query processing")
                return self._fallback_parse(query)
            
            response = self.llm.invoke(prompt)
            parsed = self._parse_llm_response(str(response))
            
            # If LLM parsing failed, use fallback
            if not parsed.get("origin") or not parsed.get("destination"):
                logger.warning("LLM parsing incomplete, using fallback")
                return self._fallback_parse(query)
            
            return parsed
        except Exception as e:
            logger.error(f"LLM invocation failed: {e}")
            # Fallback to regex parsing
            return self._fallback_parse(query)
    
    def _parse_llm_response(self, response: str) -> Dict[str, Any]:
        """Parse LLM response into structured format"""
        result = {}
        
        # Extract origin
        origin_match = re.search(r'Origin:\s*(.+?)(?:\n|$)', response, re.IGNORECASE)
        if origin_match:
            origin = origin_match.group(1).strip()
            if origin.lower() not in ["not specified", "none", "n/a"]:
                result["origin"] = origin
        
        # Extract destination
        dest_match = re.search(r'Destination:\s*(.+?)(?:\n|$)', response, re.IGNORECASE)
        if dest_match:
            destination = dest_match.group(1).strip()
            if destination.lower() not in ["not specified", "none", "n/a"]:
                result["destination"] = destination
        
        # Extract preference
        pref_match = re.search(r'Preference:\s*(.+?)(?:\n|$)', response, re.IGNORECASE)
        if pref_match:
            preference = pref_match.group(1).strip().lower()
            if "cheap" in preference:
                result["preference"] = "cheapest"
            elif "fast" in preference:
                result["preference"] = "fastest"
            elif "comfort" in preference:
                result["preference"] = "comfortable"
        
        # Extract time
        time_match = re.search(r'Time:\s*(.+?)(?:\n|$)', response, re.IGNORECASE)
        if time_match:
            time_str = time_match.group(1).strip()
            if "now" in time_str.lower():
                result["depart_at"] = datetime.now().isoformat()
            elif time_str.lower() not in ["not specified", "none", "n/a"]:
                # Try to parse ISO format
                try:
                    datetime.fromisoformat(time_str)
                    result["depart_at"] = time_str
                except ValueError:
                    pass
        
        return result
    
    def _fallback_parse(self, query: str) -> Dict[str, Any]:
        """Fallback regex-based parsing when LLM is unavailable"""
        result = {}
        query_lower = query.lower()
        
        # Extract origin and destination using regex
        # Pattern: "from X to Y"
        from_to_match = re.search(r'from\s+([a-z\s]+?)\s+to\s+([a-z\s]+?)(?:\s|$|with|for)', query_lower, re.IGNORECASE)
        if from_to_match:
            result["origin"] = from_to_match.group(1).strip().title()
            result["destination"] = from_to_match.group(2).strip().title()
        
        # Extract preference
        if any(word in query_lower for word in ["cheap", "cheapest", "low cost", "budget"]):
            result["preference"] = "cheapest"
        elif any(word in query_lower for word in ["fast", "fastest", "quick"]):
            result["preference"] = "fastest"
        elif any(word in query_lower for word in ["comfort", "comfortable"]):
            result["preference"] = "comfortable"
        else:
            result["preference"] = "fastest"
        
        # Extract time
        if "now" in query_lower or "immediately" in query_lower:
            result["depart_at"] = datetime.now().isoformat()
        elif "tomorrow" in query_lower:
            result["depart_at"] = (datetime.now() + timedelta(days=1)).isoformat()
        
        logger.info(f"Fallback parsing result: {result}")
        return result
    
    def generate_route_summary(self, routes: list, query_params: Dict[str, Any]) -> str:
        """Generate natural language summary of routes using LLM"""
        if not routes:
            return "No routes found for your query. Please try different locations."
        
        if not self.llm:
            logger.warning("LLM not available, using template-based summary")
            return self._generate_template_summary(routes, query_params)
        
        try:
            # Prepare route information for LLM
            route_info = []
            for idx, route in enumerate(routes[:3], 1):  # Top 3 routes
                # RouteCandidatePayload is a dataclass, use attribute access
                route_info.append(
                    f"Route {idx}: {' → '.join(route.modes)} - "
                    f"Duration: {route.eta_minutes:.0f} min, "
                    f"Cost: ₹{route.cost_inr:.0f}, "
                    f"Score: {route.score:.1f}"
                )
            
            prompt = f"""You are a helpful transport advisor. Analyze these routes and provide a clear, friendly recommendation.

Journey: From {query_params.get('origin')} to {query_params.get('destination')}
User Preference: {query_params.get('preference', 'fastest')}

Available Routes:
{chr(10).join(route_info)}

Provide a concise, helpful recommendation (3-4 sentences):
1. Recommend the best route based on the user's preference
2. Highlight key benefits (time saved, cost savings, or comfort)
3. Mention any notable alternatives
4. Keep it friendly and actionable

Generate ONLY the recommendation text, nothing else."""

            response = self.llm.invoke(prompt)
            
            # Extract content from response
            if hasattr(response, 'content'):
                summary = response.content.strip()
            else:
                summary = str(response).strip()
            
            # Clean up the response - remove any extra formatting
            summary = summary.replace('\n\n', ' ').replace('\n', ' ').strip()
            
            # Limit to reasonable length (800 chars for better context)
            if len(summary) > 800:
                summary = summary[:797] + "..."
            
            logger.info(f"Successfully generated transport summary using LLM ({len(summary)} chars)")
            return summary
            
        except Exception as e:
            logger.error(f"LLM summary generation failed: {e}, falling back to template")
            return self._generate_template_summary(routes, query_params)
    
    def _generate_template_summary(self, routes: list, query_params: Dict[str, Any]) -> str:
        """Generate template-based summary when LLM is unavailable"""
        if not routes:
            return "No routes found."
        
        best_route = routes[0]
        origin = query_params.get('origin', 'origin')
        destination = query_params.get('destination', 'destination')
        preference = query_params.get('preference', 'fastest')
        
        # RouteCandidatePayload is a dataclass, use attribute access
        modes = ' → '.join(best_route.modes)
        duration = best_route.eta_minutes
        cost = best_route.cost_inr
        
        summaries = {
            "fastest": f"The fastest route from {origin} to {destination} takes {duration:.0f} minutes via {modes}, costing approximately ₹{cost:.0f}.",
            "cheapest": f"The most economical route from {origin} to {destination} costs ₹{cost:.0f} via {modes}, taking about {duration:.0f} minutes.",
            "comfortable": f"For a comfortable journey from {origin} to {destination}, we recommend {modes}, taking {duration:.0f} minutes at ₹{cost:.0f}."
        }
        
        base_summary = summaries.get(preference, summaries["fastest"])
        
        if len(routes) > 1:
            base_summary += f" We found {len(routes)} alternative routes for you to choose from."
        
        return base_summary


# Global instance (will be initialized with LLM from enhanced_ai_manager)
transport_nlp_processor = TransportNLPProcessor()
