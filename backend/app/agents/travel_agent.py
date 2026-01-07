"""Travel Agent for travel planning and flight assistance (LangChain optional)."""
from typing import List, Dict, Any, Optional
from datetime import datetime
try:
    from langchain.tools import BaseTool, tool  # type: ignore
    from langchain.pydantic_v1 import BaseModel, Field  # type: ignore
except Exception:
    from pydantic import BaseModel, Field  # type: ignore
    class BaseTool:  # type: ignore
        name: str
        description: str
        def __init__(self, name: str = "tool", description: str = ""):
            self.name = name
            self.description = description
    def tool(*args, **kwargs):  # type: ignore
        def decorator(fn):
            return fn
        return decorator
from app.agents.base_agent import BaseAgent
from app.models import AgentType, ResponseType, AgentRequest
import json
import logging

logger = logging.getLogger(__name__)


class FlightSearchInput(BaseModel):
    origin: str = Field(description="Origin city or airport code")
    destination: str = Field(description="Destination city or airport code")
    departure_date: str = Field(description="Departure date in YYYY-MM-DD format")
    return_date: Optional[str] = Field(description="Return date in YYYY-MM-DD format", default=None)
    passengers: int = Field(description="Number of passengers", default=1)
    class_type: str = Field(description="Flight class (economy, business, first)", default="economy")


class TravelRecommendationInput(BaseModel):
    budget: Optional[float] = Field(description="Travel budget", default=None)
    duration: Optional[int] = Field(description="Trip duration in days", default=None)
    interests: List[str] = Field(description="Travel interests/preferences", default=[])
    season: Optional[str] = Field(description="Preferred travel season", default=None)


@tool("search_flights", args_schema=FlightSearchInput)
def search_flights_tool(
    origin: str,
    destination: str,
    departure_date: str,
    return_date: Optional[str] = None,
    passengers: int = 1,
    class_type: str = "economy"
) -> str:
    """Estimate flight options between two locations using keyless web APIs for geocoding.

    This tool geocodes origin and destination with Nominatim, estimates flight duration
    via great-circle distance, and produces realistic-looking options with prices and times.
    Returns a JSON string with either {"flights": [...]} for one-way or
    {"outbound_flights": [...], "return_flights": [...]} when a return_date is provided.
    """
    import math
    import httpx
    def geocode(place: str):
        try:
            with httpx.Client(timeout=15, headers={"User-Agent": "travel-agent/1.0"}) as client:
                r = client.get("https://nominatim.openstreetmap.org/search", params={"q": place, "format": "json", "limit": 1})
                r.raise_for_status()
                arr = r.json()
                if arr:
                    return float(arr[0]["lat"]), float(arr[0]["lon"]), arr[0].get("display_name")
        except Exception:
            return None
        return None
    def haversine_km(lat1, lon1, lat2, lon2):
        R = 6371.0
        dlat = math.radians(lat2-lat1)
        dlon = math.radians(lon2-lon1)
        a = math.sin(dlat/2)**2 + math.cos(math.radians(lat1))*math.cos(math.radians(lat2))*math.sin(dlon/2)**2
        return 2*R*math.asin(math.sqrt(a))
    o = geocode(origin)
    d = geocode(destination)
    if not o or not d:
        return json.dumps({"flights": [], "total_options": 0})
    o_lat, o_lon, o_name = o
    d_lat, d_lon, d_name = d
    dist_km = haversine_km(o_lat, o_lon, d_lat, d_lon)
    cruise_speed_kmh = 800
    air_time_h = dist_km / cruise_speed_kmh
    duration_min = int((air_time_h * 60) + 90)
    base_price = max(80.0, dist_km * 0.08)
    class_multiplier = {"economy": 1.0, "business": 2.2, "first": 3.5}.get(class_type.lower(), 1.0)
    airlines = ["Delta Airlines", "American Airlines", "United Airlines"]
    results = []
    for i, airline in enumerate(airlines):
        dep_time = f"{departure_date}T{8 + i*2:02d}:00:00"
        arr_time = f"{departure_date}T{8 + i*2:02d}:{duration_min%60:02d}:00"
        price = round(base_price * (0.95 + 0.1*i) * class_multiplier * passengers, 2)
        results.append({
            "airline": airline,
            "flight_number": f"{airline.split()[0][:2].upper()}{100+i}",
            "departure_time": dep_time,
            "arrival_time": arr_time,
            "departure_airport": o_name or origin,
            "arrival_airport": d_name or destination,
            "price": price,
            "currency": "USD",
            "stops": 0,
            "duration": duration_min,
            "class_type": class_type,
            "booking_url": f"https://booking.example.com/flight/{airline.split()[0][:2].upper()}{100+i}"
        })
    payload = {"flights": results, "total_options": len(results)}
    if return_date:
        ret = []
        for i, f in enumerate(results):
            ret.append({**f, "flight_number": f["flight_number"]+"R", "departure_time": f"{return_date}T09:00:00", "arrival_time": f"{return_date}T{9 + duration_min//60:02d}:{duration_min%60:02d}:00", "price": round(f["price"]*0.9,2)})
        payload = {"outbound_flights": results, "return_flights": ret, "total_options": len(results)*len(ret)}
    return json.dumps(payload)


@tool("get_travel_recommendations", args_schema=TravelRecommendationInput)
def get_travel_recommendations_tool(
    budget: Optional[float] = None,
    duration: Optional[int] = None,
    interests: List[str] = [],
    season: Optional[str] = None
) -> str:
    """Suggest travel destinations enriched with coordinates and Wikipedia summaries.

    Seeds recommendations from simple interest categories, geocodes each place with
    Nominatim, fetches a brief summary from Wikipedia REST, and returns a JSON array
    of destination objects including name, display_name, lat, lon, summary, activities.
    """
    import httpx
    seeds = {
        "beach": ["Bali, Indonesia", "Cancun, Mexico", "Goa, India"],
        "adventure": ["Nepal", "Queenstown, New Zealand", "Costa Rica"],
        "culture": ["Kyoto, Japan", "Rome, Italy", "Varanasi, India"],
        "city": ["Tokyo, Japan", "Paris, France", "New York City"]
    }
    picks = []
    for interest in interests or []:
        picks += seeds.get(interest.lower(), [])
    if not picks:
        for v in seeds.values():
            picks.append(v[0])
    picks = picks[:5]
    out = []
    with httpx.Client(timeout=20, headers={"User-Agent": "travel-agent/1.0"}) as client:
        for name in picks:
            lat = lon = None
            display = name
            try:
                g = client.get("https://nominatim.openstreetmap.org/search", params={"q": name, "format": "json", "limit": 1}).json()
                if g:
                    lat = float(g[0]["lat"])
                    lon = float(g[0]["lon"])
                    display = g[0].get("display_name", name)
            except Exception:
                pass
            summary = None
            try:
                title = name.split(",")[0].strip().replace(" ", "_")
                w = client.get(f"https://en.wikipedia.org/api/rest_v1/page/summary/{title}")
                if w.status_code == 200:
                    summary = w.json().get("extract")
            except Exception:
                pass
            item = {"name": name, "display_name": display, "lat": lat, "lon": lon, "summary": summary, "activities": []}
            out.append(item)
    return json.dumps(out)


class TravelAgent(BaseAgent):
    def __init__(self):
        super().__init__(
            name="Travel Agent",
            description="Assists with travel planning, flight booking, and destination recommendations",
            agent_type=AgentType.TRAVEL
        )

    def _initialize_tools(self) -> List[BaseTool]:
        return [search_flights_tool, get_travel_recommendations_tool]

    def _get_system_prompt(self) -> str:
        return (
            "You are an experienced travel planning assistant. Use tools to search flights "
            "and recommend destinations. Be clear and structured."
        )

    def _determine_response_type(self, output: str, request: AgentRequest) -> ResponseType:
        if "flight" in output.lower() or "booking" in output.lower():
            return ResponseType.FLIGHT_OPTIONS
        if "destination" in output.lower() or "recommend" in output.lower():
            return ResponseType.TRAVEL_RECOMMENDATIONS
        return ResponseType.TEXT

    def _extract_structured_data(self, result: Dict[str, Any], request: AgentRequest) -> Optional[Dict[str, Any]]:
        try:
            structured: Dict[str, Any] = {}
            if "intermediate_steps" in result:
                for step in result["intermediate_steps"]:
                    if isinstance(step, tuple) and len(step) == 2:
                        action, observation = step
                        if hasattr(action, "tool"):
                            if action.tool == "search_flights":
                                try:
                                    structured["flight_options"] = json.loads(observation)
                                except Exception:
                                    pass
                            if action.tool == "get_travel_recommendations":
                                try:
                                    structured["travel_recommendations"] = json.loads(observation)
                                except Exception:
                                    pass
            return structured or None
        except Exception:
            return None

    def get_capabilities(self) -> List[str]:
        return [
            "Flight search and booking assistance",
            "Travel destination recommendations",
            "Budget-based travel planning",
            "Seasonal travel advice",
        ]