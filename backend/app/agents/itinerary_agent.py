"""Itinerary Agent (LangChain optional) for planning multi-day travel schedules."""
from typing import List, Dict, Any, Optional
from datetime import datetime, timezone
from urllib.parse import quote_plus, quote
import re
try:
    from langchain.tools import BaseTool, tool  # type: ignore
    from langchain.pydantic_v1 import BaseModel, Field  # type: ignore
except Exception:  # Lightweight fallback if langchain extras not available
    from pydantic import BaseModel, Field  # type: ignore
    class BaseTool:  # minimal placeholder to avoid import errors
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
from app.models import AgentType, ResponseType, AgentRequest, AgentResponse
from app.gemini_manager import gemini_manager
import json
import logging
import time
from collections import Counter
import httpx

logger = logging.getLogger(__name__)

_activity_enrichment_cache: Dict[str, Dict[str, Any]] = {}

OPEN_METEO_CODE_MAP = {
    0: "Clear sky",
    1: "Mainly clear",
    2: "Partly cloudy",
    3: "Overcast",
    45: "Fog",
    48: "Depositing rime fog",
    51: "Light drizzle",
    53: "Moderate drizzle",
    55: "Dense drizzle",
    56: "Light freezing drizzle",
    57: "Dense freezing drizzle",
    61: "Slight rain",
    63: "Moderate rain",
    65: "Heavy rain",
    66: "Light freezing rain",
    67: "Heavy freezing rain",
    71: "Slight snowfall",
    73: "Moderate snowfall",
    75: "Heavy snowfall",
    77: "Snow grains",
    80: "Rain showers",
    81: "Moderate rain showers",
    82: "Violent rain showers",
    85: "Light snow showers",
    86: "Heavy snow showers",
    95: "Thunderstorm",
    96: "Thunderstorm with light hail",
    99: "Thunderstorm with heavy hail"
}


class ItineraryPlanInput(BaseModel):
    """Input for itinerary planning"""
    destination: str = Field(description="Travel destination")
    duration_days: int = Field(description="Number of days for the trip")
    interests: List[str] = Field(description="Travel interests and preferences", default=[])
    budget: Optional[str] = Field(description="Budget level: low, medium, high", default="medium")
    travel_style: Optional[str] = Field(description="Travel style: relaxed, moderate, packed", default="moderate")
    group_size: int = Field(description="Number of travelers", default=1)


class ActivityOptimizationInput(BaseModel):
    """Input for activity optimization"""
    activities: List[Dict[str, Any]] = Field(description="List of activities to optimize")
    location: str = Field(description="Base location")
    transportation_mode: str = Field(description="Preferred transportation", default="walking")
    time_constraints: Optional[Dict[str, str]] = Field(description="Time constraints", default=None)


class LocalInsightsInput(BaseModel):
    """Input for local insights and recommendations"""
    destination: str = Field(description="Destination to get insights for")
    season: Optional[str] = Field(description="Travel season", default=None)
    interests: List[str] = Field(description="Specific interests", default=[])


@tool("create_itinerary", args_schema=ItineraryPlanInput)
def create_itinerary_tool(
    destination: str,
    duration_days: int,
    interests: List[str] = [],
    budget: str = "medium",
    travel_style: str = "moderate",
    group_size: int = 1
) -> str:
    """Create a detailed travel itinerary based on destination and preferences"""
    # Destination database with activities and attractions (used as fallback)
    destination_database = {
        "paris": {
            "must_see": ["Eiffel Tower", "Louvre Museum", "Notre-Dame Cathedral", "Arc de Triomphe", "Sacré-Cœur"],
            "cultural": ["Musée d'Orsay", "Versailles Palace", "Latin Quarter", "Montmartre", "Champs-Élysées"],
            "food": ["Local Bistros", "Wine Tasting", "Patisserie Tour", "Market Visit", "Cooking Class"],
            "nature": ["Luxembourg Gardens", "Tuileries Garden", "Seine River Walk", "Bois de Boulogne"],
            "shopping": ["Champs-Élysées", "Le Marais", "Galeries Lafayette", "Flea Markets"],
            "nightlife": ["Seine River Cruise", "Cabaret Shows", "Wine Bars", "Rooftop Bars"],
            "budget_info": {"low": 50, "medium": 100, "high": 200}
        },
        "tokyo": {
            "must_see": ["Tokyo Tower", "Senso-ji Temple", "Imperial Palace", "Shibuya Crossing", "Meiji Shrine"],
            "cultural": ["Traditional Tea Ceremony", "Kabuki Theater", "Sumo Wrestling", "Temples Tour"],
            "food": ["Sushi Experience", "Ramen Tour", "Street Food", "Izakaya Hopping", "Cooking Class"],
            "nature": ["Ueno Park", "Imperial Gardens", "Mount Fuji Day Trip", "Cherry Blossoms"],
            "shopping": ["Harajuku", "Ginza", "Akihabara", "Traditional Markets"],
            "nightlife": ["Karaoke", "Robot Restaurant", "Golden Gai", "Night Markets"],
            "budget_info": {"low": 60, "medium": 120, "high": 250}
        },
        "new york": {
            "must_see": ["Statue of Liberty", "Empire State Building", "Central Park", "Times Square", "Brooklyn Bridge"],
            "cultural": ["Metropolitan Museum", "Broadway Show", "9/11 Memorial", "High Line", "Museums"],
            "food": ["Pizza Tour", "Deli Experience", "Food Trucks", "Fine Dining", "Ethnic Neighborhoods"],
            "nature": ["Central Park", "High Line", "Brooklyn Bridge Park", "Staten Island Ferry"],
            "shopping": ["Fifth Avenue", "SoHo", "Brooklyn Markets", "Outlet Malls"],
            "nightlife": ["Rooftop Bars", "Jazz Clubs", "Comedy Shows", "Night Tours"],
            "budget_info": {"low": 80, "medium": 150, "high": 300}
        },
        "bali": {
            "must_see": ["Tanah Lot Temple", "Ubud Rice Terraces", "Mount Batur", "Uluwatu Temple", "Monkey Forest"],
            "cultural": ["Traditional Dance", "Art Villages", "Temple Tours", "Local Ceremonies"],
            "food": ["Cooking Classes", "Local Warungs", "Organic Farms", "Spice Tours"],
            "nature": ["Beach Hopping", "Volcano Hiking", "Waterfall Tours", "Jungle Trekking"],
            "shopping": ["Art Markets", "Traditional Crafts", "Ubud Markets", "Beach Markets"],
            "nightlife": ["Beach Clubs", "Traditional Performances", "Sunset Bars"],
            "budget_info": {"low": 30, "medium": 60, "high": 120}
        }
    }
    
    # Try dynamic POIs from OpenStreetMap (Nominatim + Overpass); fallback to static templates
    dest_key = destination.lower().strip()
    dynamic_activities: List[Dict[str, Any]] = []
    geo_details = None
    lat = None
    lon = None
    bbox = None
    try:
        geo_details = _geo_city(destination)
        if geo_details:
            lat = geo_details.get("lat")
            lon = geo_details.get("lon")
            bbox = geo_details.get("bbox")
            if lat is not None and lon is not None:
                dynamic_activities = _fetch_pois_overpass(lat, lon, bbox)
                wiki_points = _fetch_wikipedia_places(lat, lon, destination)
                if wiki_points:
                    dynamic_activities = _merge_activity_lists(dynamic_activities, wiki_points)
    except Exception as e:
        logger.warning(f"Dynamic POI fetch failed for {destination}: {e}")

    # If we found dynamic POIs, we'll build itinerary purely from them; otherwise use fallback database
    dest_data = None
    if not dynamic_activities:
        dest_data = destination_database.get(dest_key.replace(" ", "").replace(",", ""), {
            "must_see": ["Main Attraction 1", "Main Attraction 2", "Main Attraction 3"],
            "cultural": ["Cultural Site 1", "Cultural Site 2", "Museum Visit"],
            "food": ["Local Restaurant", "Food Tour", "Cooking Experience"],
            "nature": ["Park Visit", "Nature Walk", "Scenic Viewpoint"],
            "shopping": ["Local Market", "Shopping District", "Souvenir Shops"],
            "nightlife": ["Local Bar", "Evening Entertainment", "Night Tour"],
            "budget_info": {"low": 40, "medium": 80, "high": 160}
        })
    
    # Activity intensity based on travel style
    activities_per_day = {
        "relaxed": 2,
        "moderate": 3,
        "packed": 4
    }
    
    daily_activities = activities_per_day.get(travel_style.lower(), 3)
    # Derive budget per day
    if dest_data is not None:
        daily_budget = dest_data["budget_info"].get(budget.lower(), 80)
    else:
        # Heuristic: scale with travel_style when dynamic
        base = 80
        daily_budget = {"relaxed": base*0.9, "moderate": base, "packed": base*1.2}.get(travel_style.lower(), base)
    
    # Create itinerary
    itinerary = {
        "destination": destination,
        "duration_days": duration_days,
        "travel_style": travel_style,
        "budget_per_day": daily_budget,
        "total_estimated_cost": daily_budget * duration_days,
        "group_size": group_size,
        "daily_plans": []
    }
    
    # Build activities list (dynamic preferred)
    all_activities: List[Dict[str, Any]] = []
    if dynamic_activities:
        country_name = None
        if geo_details:
            country_name = (geo_details.get("address") or {}).get("country")
        # Filter by interests if provided
        if interests:
            wanted = set(i.lower() for i in interests)
            for a in dynamic_activities:
                cat = a.get("category", "general").lower()
                if (cat in wanted) or (cat in {"must_see", "cultural", "nature", "food", "shopping", "nightlife"} and not wanted):
                    all_activities.append(a)
        else:
            all_activities = dynamic_activities

        all_activities = [_enrich_activity_details(act, destination, country_name) for act in all_activities]
    else:
        # Static fallback using template database
        # Always include must-see attractions
        all_activities.extend([{"name": act, "category": "must_see", "priority": 5} for act in dest_data["must_see"]])
        # Add interest-based activities
        for interest in interests:
            interest_key = interest.lower()
            if interest_key in dest_data:
                all_activities.extend([{"name": act, "category": interest_key, "priority": 4} for act in dest_data[interest_key]])
        # Add other categories with lower priority
        for category, activities in dest_data.items():
            if category != "budget_info" and category not in [i.lower() for i in interests]:
                all_activities.extend([{"name": act, "category": category, "priority": 2} for act in activities])
    
    # Remove duplicates
    seen_activities = set()
    unique_activities = []
    for activity in all_activities:
        if activity["name"] not in seen_activities:
            seen_activities.add(activity["name"])
            unique_activities.append(activity)
    
    # Sort by priority
    unique_activities.sort(key=lambda x: x["priority"], reverse=True)
    
    # Create daily plans
    activity_index = 0
    for day in range(1, duration_days + 1):
        day_plan = {
            "day": day,
            "theme": _get_day_theme(day, duration_days, interests),
            "activities": [],
            "meals": _get_meal_suggestions(dest_data, budget, lat, lon, destination),
            "transportation": _get_transportation_tips(destination, lat, lon, geo_details),
            "estimated_cost": daily_budget,
            "tips": []
        }
        
        # Add activities for the day, assigning non-repeating best_time slots per day
        # Prepare per-day used time slots to avoid duplicates like multiple 'Afternoon' entries
        used_time_slots = set()
        geocoded_for_day = []
        for _ in range(daily_activities):
            if activity_index < len(unique_activities):
                activity = unique_activities[activity_index]

                # Determine preferred list and pick the first unused slot
                preferred_map = {
                    "must_see": ["Morning", "Late Afternoon"],
                    "cultural": ["Morning", "Afternoon"],
                    "food": ["Breakfast", "Lunch", "Dinner"],
                    "nature": ["Early Morning", "Late Afternoon"],
                    "shopping": ["Afternoon", "Late Afternoon"],
                    "nightlife": ["Evening", "Late Evening"]
                }

                prefs = preferred_map.get(activity.get("category", ""), ["Flexible"])
                chosen_time = None
                for slot in prefs:
                    if slot not in used_time_slots:
                        chosen_time = slot
                        used_time_slots.add(slot)
                        break

                # If all preferred slots are used, fallback to a round-robin selection (to keep things varied)
                if chosen_time is None:
                    # Try a broader ordered list of general time slots to avoid repeating 'Afternoon'/'Evening'
                    general_slots = ["Morning", "Late Morning", "Afternoon", "Late Afternoon", "Evening", "Late Evening", "Night"]
                    for slot in prefs + general_slots:
                        if slot not in used_time_slots:
                            chosen_time = slot
                            used_time_slots.add(chosen_time)
                            break

                    # Still not chosen? fallback to deterministic round-robin over prefs
                    if chosen_time is None:
                        chosen_time = prefs[activity_index % len(prefs)] if prefs else "Flexible"
                        used_time_slots.add(chosen_time)

                enhanced_activity = {
                    **activity,
                    "estimated_duration": activity.get("estimated_duration") or _get_activity_duration(activity.get("category", "")),
                    "estimated_cost": activity.get("estimated_cost") or _get_activity_cost(activity.get("category", ""), budget),
                    "best_time": chosen_time,
                    "tips": _get_activity_tips(activity["name"], activity["category"])
                }
                day_plan["activities"].append(enhanced_activity)
                if enhanced_activity.get("latitude") is not None and enhanced_activity.get("longitude") is not None:
                    geocoded_for_day.append(enhanced_activity)
                activity_index += 1
        
        # Add day-specific tips
        day_plan["tips"] = _get_daily_tips(day, duration_days, travel_style, destination)

        # Fetch OpenTripPlanner directions for consecutive geocoded activities
        if len(geocoded_for_day) >= 2:
            otp_segments = []
            for idx in range(len(geocoded_for_day) - 1):
                src = geocoded_for_day[idx]
                dst = geocoded_for_day[idx + 1]
                otp_plan = _fetch_open_trip_transit(
                    src_lat=src["latitude"],
                    src_lon=src["longitude"],
                    dst_lat=dst["latitude"],
                    dst_lon=dst["longitude"],
                    date_ref=None
                )
                if otp_plan:
                    otp_segments.append({
                        "from": src.get("name"),
                        "to": dst.get("name"),
                        "summary": otp_plan
                    })
            if otp_segments:
                day_plan["transit_recommendations"] = otp_segments
        
        itinerary["daily_plans"].append(day_plan)
    
    # Add general travel tips
    itinerary["general_tips"] = _get_general_tips(destination, duration_days, budget, group_size)
    itinerary["packing_suggestions"] = _get_packing_suggestions(destination, duration_days)

    destination_context = _collect_destination_context(destination, geo_details)
    if destination_context:
        itinerary["destination_context"] = destination_context
        weather_daily = (destination_context.get("weather") or {}).get("daily_forecast")
        if weather_daily:
            for idx, day_plan in enumerate(itinerary["daily_plans"]):
                if idx < len(weather_daily):
                    day_plan["weather_outlook"] = weather_daily[idx]
    
    return json.dumps(itinerary)


def _geo_city(location: str) -> Optional[Dict[str, Any]]:
    """Geocode city to structured metadata using Nominatim (sync)."""
    headers = {"User-Agent": "itinerary-agent/1.1"}
    urls = [
        ("https://nominatim.openstreetmap.org/search", {"q": location, "format": "json", "limit": 1}),
        ("https://nominatim.openstreetmap.org/search", {"city": location, "format": "json", "limit": 1}),
    ]
    for url, params in urls:
        try:
            with httpx.Client(timeout=15, headers=headers) as client:
                resp = client.get(url, params=params)
                resp.raise_for_status()
                data = resp.json()
                if not data:
                    continue
                first = data[0]
                lat = float(first["lat"])
                lon = float(first["lon"])
                bbox = first.get("boundingbox")
                bbox_dict = None
                if bbox and len(bbox) == 4:
                    south, north, west, east = map(float, bbox)
                    bbox_dict = {"south": south, "north": north, "west": west, "east": east}
                return {
                    "lat": lat,
                    "lon": lon,
                    "bbox": bbox_dict,
                    "display_name": first.get("display_name"),
                    "address": first.get("address", {}),
                    "raw": first
                }
        except Exception as exc:
            logger.debug(f"Geocoding attempt failed for {location} via {url}: {exc}")
            continue
    return None


def _classify_poi(tags: Dict[str, Any], name: str) -> str:
    name_l = (name or "").lower()
    t = {k: str(v).lower() for k, v in (tags or {}).items()}
    if t.get("tourism") in {"museum", "gallery", "attraction"}:
        return "cultural" if t.get("tourism") in {"museum", "gallery"} else "must_see"
    if t.get("historic"):
        return "cultural"
    if t.get("leisure") in {"park", "garden"} or t.get("natural") in {"beach", "wood"}:
        return "nature"
    if t.get("amenity") in {"marketplace", "food_court"} or "market" in name_l:
        return "food"
    if t.get("shop") in {"mall", "department_store"}:
        return "shopping"
    if t.get("tourism") == "viewpoint":
        return "nature"
    return "must_see"


def _poi_priority(tags: Dict[str, Any], category: str) -> int:
    base = {"must_see": 5, "cultural": 4, "nature": 4, "food": 3, "shopping": 2, "nightlife": 2}.get(category, 3)
    # Boost if has wikipedia/wikidata tag
    if tags.get("wikipedia") or tags.get("wikidata"):
        base += 1
    return min(base, 5)


def _fetch_pois_overpass(lat: float, lon: float, bbox: Optional[Dict[str, float]] = None, limit: int = 50) -> List[Dict[str, Any]]:
    """Fetch POIs around the city using Overpass (sync). Prefer bbox if available."""
    if bbox:
        region = f"({bbox['south']},{bbox['west']},{bbox['north']},{bbox['east']})"
        spatial_filters = (
            f"node['tourism'~'attraction|museum|gallery|viewpoint']{region};"
            f"way['tourism'~'attraction|museum|gallery|viewpoint']{region};"
            f"node['leisure'~'park|garden']{region};"
            f"way['leisure'~'park|garden']{region};"
            f"node['amenity'~'marketplace|food_court']{region};"
            f"way['amenity'~'marketplace|food_court']{region};"
        )
    else:
        radius = 10000
        spatial_filters = (
            f"node['tourism'~'attraction|museum|gallery|viewpoint'](around:{radius},{lat},{lon});"
            f"way['tourism'~'attraction|museum|gallery|viewpoint'](around:{radius},{lat},{lon});"
            f"node['leisure'~'park|garden'](around:{radius},{lat},{lon});"
            f"way['leisure'~'park|garden'](around:{radius},{lat},{lon});"
            f"node['amenity'~'marketplace|food_court'](around:{radius},{lat},{lon});"
            f"way['amenity'~'marketplace|food_court'](around:{radius},{lat},{lon});"
        )
    query = f"""
    [out:json][timeout:25];
    (
      {spatial_filters}
    );
    out center meta;
    """
    endpoints = [
        "https://overpass-api.de/api/interpreter",
        "https://overpass.kumi.systems/api/interpreter",
        "https://overpass.openstreetmap.ru/api/interpreter"
    ]
    for ep in endpoints:
        try:
            with httpx.Client(timeout=30, headers={"Content-Type": "text/plain"}) as client:
                resp = client.post(ep, content=query)
                resp.raise_for_status()
                data = resp.json()
            activities: List[Dict[str, Any]] = []
            seen = set()
            for el in data.get("elements", [])[: 5*limit]:
                tags = el.get("tags", {})
                name = tags.get("name")
                if not name:
                    continue
                lat_h = el.get("lat") or (el.get("center") or {}).get("lat") or lat
                lon_h = el.get("lon") or (el.get("center") or {}).get("lon") or lon
                key = (name.strip().lower(), round(lat_h, 3), round(lon_h, 3))
                if key in seen:
                    continue
                seen.add(key)
                category = _classify_poi(tags, name)
                priority = _poi_priority(tags, category)
                activities.append({
                    "name": name,
                    "category": category,
                    "priority": priority,
                    "latitude": lat_h,
                    "longitude": lon_h,
                    "estimated_duration": _get_activity_duration(category),
                    "estimated_cost": _get_activity_cost(category, "medium"),
                })
            activities.sort(key=lambda x: (x.get("priority", 0)), reverse=True)
            if activities:
                return activities[:limit]
        except Exception as e:
            logger.warning(f"Overpass POI fetch failed via {ep}: {e}")
            # try next endpoint
            continue
    return []


def _fetch_wikipedia_places(lat: float, lon: float, destination: str, radius_km: float = 5.0, limit: int = 25) -> List[Dict[str, Any]]:
    params = {
        "action": "query",
        "list": "geosearch",
        "gscoord": f"{lat}|{lon}",
        "gsradius": min(int(radius_km * 1000), 10000),
        "gslimit": limit,
        "format": "json"
    }
    headers = {"User-Agent": "itinerary-agent/1.1"}
    url = "https://en.wikipedia.org/w/api.php"
    try:
        with httpx.Client(timeout=12, headers=headers) as client:
            resp = client.get(url, params=params)
            resp.raise_for_status()
            data = resp.json()
    except Exception as exc:
        logger.debug(f"Wikipedia geosearch failed near {destination}: {exc}")
        return []

    results = data.get("query", {}).get("geosearch", [])
    activities: List[Dict[str, Any]] = []
    for item in results:
        title = item.get("title")
        if not title:
            continue
        category = _infer_category_from_title(title)
        priority = {"must_see": 5, "cultural": 4, "nature": 4, "food": 3, "shopping": 2, "nightlife": 2}.get(category, 3)
        activities.append({
            "name": title,
            "category": category,
            "priority": priority,
            "latitude": item.get("lat", lat),
            "longitude": item.get("lon", lon),
            "distance_m": item.get("dist"),
            "source": "mediawiki"
        })
    return activities


def _merge_activity_lists(primary: List[Dict[str, Any]], secondary: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    merged: List[Dict[str, Any]] = []
    seen = set()

    def _key(act: Dict[str, Any]) -> tuple:
        lat = act.get("latitude")
        lon = act.get("longitude")
        return (
            (act.get("name") or "").strip().lower(),
            round(lat, 3) if isinstance(lat, (int, float)) else lat,
            round(lon, 3) if isinstance(lon, (int, float)) else lon
        )

    for collection in (primary, secondary):
        for act in collection or []:
            key = _key(act)
            if key in seen:
                continue
            seen.add(key)
            merged.append(act)
    return merged


def _infer_category_from_title(title: str) -> str:
    lower = title.lower()
    if any(term in lower for term in ["museum", "gallery", "heritage", "memorial", "palace", "cathedral", "church"]):
        return "cultural"
    if any(term in lower for term in ["park", "garden", "forest", "beach", "mount", "lake", "river"]):
        return "nature"
    if any(term in lower for term in ["market", "bazaar", "mall"]):
        return "shopping"
    if any(term in lower for term in ["restaurant", "cafe", "bakery"]):
        return "food"
    if any(term in lower for term in ["night", "club", "bar"]):
        return "nightlife"
    if any(term in lower for term in ["tower", "square", "bridge", "monument", "castle", "temple"]):
        return "must_see"
    return "must_see"


def _enrich_activity_details(activity: Dict[str, Any], destination: str, country_name: Optional[str]) -> Dict[str, Any]:
    name = activity.get("name") or ""
    key = name.strip().lower()
    cached = _activity_enrichment_cache.get(key)
    enriched = dict(activity)

    if cached:
        enriched.update(cached)
        return enriched

    summary = None
    url = None
    image = enriched.get("image")

    candidate_titles = []
    if destination:
        candidate_titles.append(f"{name} ({destination})")
        candidate_titles.append(f"{name}, {destination}")
    if country_name:
        candidate_titles.append(f"{name}, {country_name}")
    candidate_titles.append(name)

    for title in candidate_titles:
        data = _fetch_wikipedia_summary(title)
        if data:
            summary = data.get("extract") or summary
            url = data.get("url") or url
            image = data.get("thumbnail") or image
            if summary:
                break

    if not summary:
        summary = "Explore this highlighted spot in your destination for a memorable experience."
    if not url and candidate_titles:
        fallback = _fetch_wikipedia_summary(candidate_titles[-1])
        if fallback:
            url = fallback.get("url")
            image = image or fallback.get("thumbnail")

    if not image:
        image = _fetch_unsplash_image(f"{name} {destination}")

    detail_block = {
        "description": summary,
        "info_url": url,
        "image": image
    }

    enriched.update(detail_block)
    _activity_enrichment_cache[key] = detail_block
    return enriched


def _fetch_open_trip_transit(
    src_lat: float,
    src_lon: float,
    dst_lat: float,
    dst_lon: float,
    date_ref: Optional[datetime] = None
) -> Optional[Dict[str, Any]]:
    if any(value is None for value in [src_lat, src_lon, dst_lat, dst_lon]):
        return None

    # Skip unrealistic long-haul hops which the sample OTP server will reject
    if abs(src_lat - dst_lat) > 5 or abs(src_lon - dst_lon) > 5:
        return None

    base_url = "https://otp.openplannerteam.org/otp/routers/default/plan"
    when = date_ref or datetime.utcnow()
    params = {
        "fromPlace": f"{src_lat},{src_lon}",
        "toPlace": f"{dst_lat},{dst_lon}",
        "mode": "TRANSIT,WALK",
        "arriveBy": "false",
        "date": when.strftime("%Y-%m-%d"),
        "time": when.strftime("%H:%M"),
        "numItineraries": 1
    }
    headers = {"User-Agent": "itinerary-agent/1.1"}

    try:
        with httpx.Client(timeout=20, headers=headers) as client:
            resp = client.get(base_url, params=params)
            if resp.status_code == 404:
                return None
            resp.raise_for_status()
            data = resp.json()
    except Exception as exc:
        logger.debug(f"OpenTripPlanner fetch failed: {exc}")
        return None

    plan = data.get("plan") or {}
    itineraries = plan.get("itineraries") or []
    if not itineraries:
        return None

    itinerary = itineraries[0]
    legs = itinerary.get("legs") or []
    leg_summaries = []
    for leg in legs:
        leg_summaries.append({
            "mode": leg.get("mode"),
            "duration": _seconds_to_duration(leg.get("duration")),
            "distance_m": leg.get("distance"),
            "from": (leg.get("from") or {}).get("name"),
            "to": (leg.get("to") or {}).get("name"),
            "start_time": _epoch_ms_to_iso(leg.get("startTime")),
            "end_time": _epoch_ms_to_iso(leg.get("endTime")),
            "agency": (leg.get("agencyName")),
            "route": leg.get("routeShortName") or leg.get("routeLongName")
        })

    return {
        "duration": _seconds_to_duration(itinerary.get("duration")),
        "transit_time": _seconds_to_duration(itinerary.get("transitTime")),
        "walking_time": _seconds_to_duration(itinerary.get("walkingTime")),
        "waiting_time": _seconds_to_duration(itinerary.get("waitingTime")),
        "leg_count": len(leg_summaries),
        "legs": leg_summaries,
        "fare": (itinerary.get("fare") or {}).get("fare"),
        "elevation_lost": itinerary.get("elevationLost"),
        "elevation_gained": itinerary.get("elevationGained"),
        "source": "open-trip-planner"
    }


def _fetch_sample_transit(lat: Optional[float], lon: Optional[float]) -> Optional[Dict[str, Any]]:
    if lat is None or lon is None:
        return None
    offsets = [(0.01, 0.0), (0.0, 0.01), (-0.015, 0.012)]
    for dlat, dlon in offsets:
        plan = _fetch_open_trip_transit(lat, lon, lat + dlat, lon + dlon, None)
        if plan:
            plan["note"] = "Sample transit leg generated via OpenTripPlanner"
            return plan
    return None


def _collect_destination_context(destination: str, geo_data: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    context: Dict[str, Any] = {
        "destination": destination,
        "generated_at": datetime.utcnow().isoformat() + "Z"
    }
    if not geo_data:
        return context

    lat = geo_data.get("lat")
    lon = geo_data.get("lon")
    if lat is not None and lon is not None:
        context["coordinates"] = {"latitude": lat, "longitude": lon}
    if geo_data.get("bbox"):
        context["bounding_box"] = geo_data["bbox"]
    if geo_data.get("display_name"):
        context["geocode_display"] = geo_data["display_name"]
    if geo_data.get("address"):
        context["address_components"] = geo_data["address"]

    country_name = (geo_data.get("address") or {}).get("country")
    country_code = (geo_data.get("address") or {}).get("country_code")
    country_info = _fetch_country_info(country_name, country_code)
    if country_info:
        context["country"] = country_info

    if lat is not None and lon is not None:
        weather = _fetch_weather_outlook(lat, lon)
        if weather:
            context["weather"] = weather

    currency_code = None
    if country_info:
        currency_code = country_info.get("currency_code")
    if currency_code:
        rates = _fetch_exchange_rates(currency_code)
        if rates:
            context["currency_rates"] = rates

    wiki_summary = _fetch_wikipedia_summary(destination)
    if not wiki_summary and country_name:
        wiki_summary = _fetch_wikipedia_summary(country_name)
    if wiki_summary:
        context["wikipedia"] = wiki_summary

    media: Dict[str, str] = {}
    unsplash_url = _fetch_unsplash_image(destination)
    if unsplash_url:
        media["unsplash"] = unsplash_url
    pixabay_url = _fetch_pixabay_image(destination)
    if pixabay_url:
        media["pixabay"] = pixabay_url
    if media:
        context["media"] = media

    sample_transit = _fetch_sample_transit(lat, lon)
    if sample_transit:
        context["transit_samples"] = sample_transit
    return context


def _fetch_country_info(country_name: Optional[str], country_code: Optional[str]) -> Optional[Dict[str, Any]]:
    if not country_name and not country_code:
        return None

    fields = "name,capital,currencies,languages,region,subregion,population,idd,timezones,flags,cca2,cca3,maps"
    headers = {"User-Agent": "itinerary-agent/1.1"}
    endpoints = []
    if country_code:
        endpoints.append((f"https://restcountries.com/v3.1/alpha/{quote(country_code)}", {"fields": fields}))
    if country_name:
        endpoints.append((f"https://restcountries.com/v3.1/name/{quote(country_name)}", {"fullText": "true", "fields": fields}))
        endpoints.append((f"https://restcountries.com/v3.1/name/{quote(country_name)}", {"fields": fields}))

    for url, params in endpoints:
        try:
            with httpx.Client(timeout=15, headers=headers) as client:
                resp = client.get(url, params=params)
                if resp.status_code == 404:
                    continue
                resp.raise_for_status()
                payload = resp.json()
        except Exception as exc:
            logger.debug(f"Country info fetch failed via {url}: {exc}")
            continue

        records = payload if isinstance(payload, list) else [payload]
        if not records:
            continue

        record = records[0]
        currencies = record.get("currencies", {}) or {}
        currency_code_detected = next(iter(currencies.keys()), None)
        currency_block = None
        if currency_code_detected:
            details = currencies.get(currency_code_detected, {})
            currency_block = {
                "code": currency_code_detected.upper(),
                "name": details.get("name"),
                "symbol": details.get("symbol")
            }

        languages = list((record.get("languages") or {}).values())
        idd = record.get("idd") or {}
        suffixes = idd.get("suffixes") or []
        calling_codes = []
        for suffix in suffixes:
            root = idd.get("root", "") or ""
            code = f"{root}{suffix}".strip()
            if code:
                calling_codes.append(code)

        return {
            "name": (record.get("name") or {}).get("common") or country_name,
            "official_name": (record.get("name") or {}).get("official"),
            "capital": record.get("capital", []),
            "region": record.get("region"),
            "subregion": record.get("subregion"),
            "population": record.get("population"),
            "timezones": record.get("timezones"),
            "languages": languages,
            "calling_codes": calling_codes,
            "currency": currency_block,
            "currency_code": currency_block.get("code") if currency_block else None,
            "flag": (record.get("flags") or {}).get("png") or (record.get("flags") or {}).get("svg"),
            "maps": (record.get("maps") or {}).get("googleMaps"),
            "cca2": record.get("cca2"),
            "cca3": record.get("cca3"),
            "source": "restcountries"
        }

    return None


def _fetch_weather_outlook(lat: float, lon: float) -> Optional[Dict[str, Any]]:
    """Fetch weather outlook using WeatherAPI.com (with free Open-Meteo fallback)."""
    from app.config import settings
    
    # Try WeatherAPI.com first if configured (more accurate, richer data)
    if settings.WEATHER_API_KEY:
        weatherapi_result = _fetch_weatherapi_outlook(lat, lon)
        if weatherapi_result:
            return weatherapi_result
    
    # Fallback to Open-Meteo (free, no key required)
    params = {
        "latitude": lat,
        "longitude": lon,
        "current_weather": "true",
        "hourly": "temperature_2m,precipitation_probability",
        "daily": "weathercode,temperature_2m_max,temperature_2m_min,precipitation_probability_max",
        "timezone": "auto"
    }
    headers = {"User-Agent": "itinerary-agent/1.1"}
    try:
        with httpx.Client(timeout=20, headers=headers) as client:
            resp = client.get("https://api.open-meteo.com/v1/forecast", params=params)
            resp.raise_for_status()
            data = resp.json()
    except Exception as exc:
        logger.debug(f"Open-Meteo fetch failed: {exc}")
        return None

    weather: Dict[str, Any] = {"source": "open-meteo"}
    current = data.get("current_weather")
    if current:
        weather["current"] = {
            "temperature_c": current.get("temperature"),
            "wind_speed_kmh": current.get("windspeed"),
            "weather_code": current.get("weathercode"),
            "summary": _weather_code_to_summary(current.get("weathercode")),
            "observation_time": current.get("time")
        }

    daily = data.get("daily") or {}
    dates = daily.get("time") or []
    codes = daily.get("weathercode") or []
    highs = daily.get("temperature_2m_max") or []
    lows = daily.get("temperature_2m_min") or []
    precip = daily.get("precipitation_probability_max") or []
    outlook: List[Dict[str, Any]] = []
    for idx, date_str in enumerate(dates):
        code = codes[idx] if idx < len(codes) else None
        entry = {
            "date": date_str,
            "weekday": _weekday_from_iso(date_str),
            "temperature_max_c": highs[idx] if idx < len(highs) else None,
            "temperature_min_c": lows[idx] if idx < len(lows) else None,
            "precipitation_probability_percent": precip[idx] if idx < len(precip) else None,
            "weather_code": code,
            "summary": _weather_code_to_summary(code)
        }
        outlook.append(entry)
    if outlook:
        weather["daily_forecast"] = outlook

    return weather if len(weather) > 1 else None


def _fetch_weatherapi_outlook(lat: float, lon: float) -> Optional[Dict[str, Any]]:
    """Fetch weather outlook from OpenWeatherMap (using existing API key)."""
    from app.config import settings
    
    if not settings.WEATHER_API_KEY:
        return None
    
    OPENWEATHER_BASE = "https://api.openweathermap.org/data/2.5"
    headers = {"User-Agent": "itinerary-agent/1.1"}
    
    try:
        with httpx.Client(timeout=20, headers=headers) as client:
            # Fetch current weather
            current_resp = client.get(
                f"{OPENWEATHER_BASE}/weather",
                params={
                    "lat": lat,
                    "lon": lon,
                    "appid": settings.WEATHER_API_KEY,
                    "units": "metric"
                }
            )
            current_resp.raise_for_status()
            current_data = current_resp.json()
            
            # Fetch 7-day forecast
            forecast_resp = client.get(
                f"{OPENWEATHER_BASE}/forecast",
                params={
                    "lat": lat,
                    "lon": lon,
                    "appid": settings.WEATHER_API_KEY,
                    "units": "metric",
                    "cnt": 40  # 5 days, 8 times per day
                }
            )
            forecast_resp.raise_for_status()
            forecast_data = forecast_resp.json()
    except Exception as exc:
        logger.warning(f"OpenWeatherMap fetch failed (lat={lat}, lon={lon}): {exc}")
        return None
    
    # Parse OpenWeatherMap response into standardized format
    weather: Dict[str, Any] = {"source": "openweathermap"}
    
    # Current weather
    if current_data:
        main = current_data.get("main", {})
        wind = current_data.get("wind", {})
        weather_info = (current_data.get("weather") or [{}])[0]
        
        weather["current"] = {
            "temperature_c": main.get("temp"),
            "wind_speed_kmh": wind.get("speed", 0) * 3.6 if wind.get("speed") else None,  # m/s to km/h
            "weather_code": weather_info.get("id"),
            "summary": weather_info.get("description", "Unknown").capitalize(),
            "observation_time": current_data.get("dt"),
            "humidity": main.get("humidity"),
            "feels_like_c": main.get("feels_like"),
            "pressure": main.get("pressure")
        }
    
    # Daily forecast - aggregate 3-hour forecasts into daily summaries
    forecast_list = forecast_data.get("list", [])
    daily_forecasts: Dict[str, Dict[str, Any]] = {}
    
    for item in forecast_list:
        dt = item.get("dt")
        if not dt:
            continue
        
        date_str = datetime.fromtimestamp(dt, tz=timezone.utc).strftime("%Y-%m-%d")
        
        if date_str not in daily_forecasts:
            daily_forecasts[date_str] = {
                "date": date_str,
                "temps": [],
                "humidity": [],
                "wind_speeds": [],
                "descriptions": [],
                "pop": []  # probability of precipitation
            }
        
        main = item.get("main", {})
        wind = item.get("wind", {})
        weather_info = (item.get("weather") or [{}])[0]
        
        daily_forecasts[date_str]["temps"].append(main.get("temp"))
        daily_forecasts[date_str]["humidity"].append(main.get("humidity"))
        wind_speed_ms = wind.get("speed", 0)
        daily_forecasts[date_str]["wind_speeds"].append(wind_speed_ms * 3.6)  # m/s to km/h
        daily_forecasts[date_str]["descriptions"].append(weather_info.get("description", ""))
        daily_forecasts[date_str]["pop"].append(item.get("pop", 0) * 100)  # Convert to percentage
    
    outlook: List[Dict[str, Any]] = []
    for date_str in sorted(daily_forecasts.keys())[:7]:  # Limit to 7 days
        day_data = daily_forecasts[date_str]
        temps = [t for t in day_data["temps"] if t is not None]
        humidity = [h for h in day_data["humidity"] if h is not None]
        wind_speeds = [w for w in day_data["wind_speeds"] if w is not None]
        pop = day_data["pop"]
        
        # Most common weather description
        from collections import Counter
        descriptions = [d for d in day_data["descriptions"] if d]
        common_desc = Counter(descriptions).most_common(1)[0][0] if descriptions else "Unknown"
        
        entry = {
            "date": date_str,
            "weekday": _weekday_from_iso(date_str),
            "temperature_max_c": max(temps) if temps else None,
            "temperature_min_c": min(temps) if temps else None,
            "precipitation_probability_percent": max(pop) if pop else None,
            "weather_code": None,
            "summary": common_desc.capitalize(),
            "avg_humidity": sum(humidity) / len(humidity) if humidity else None,
            "max_wind_kph": max(wind_speeds) if wind_speeds else None
        }
        outlook.append(entry)
    
    if outlook:
        weather["daily_forecast"] = outlook
    
    return weather if len(weather) > 1 else None


def _weather_code_to_summary(code: Optional[int]) -> str:
    if code is None:
        return "Unknown conditions"
    return OPEN_METEO_CODE_MAP.get(int(code), "Unknown conditions")


def _weekday_from_iso(date_str: str) -> Optional[str]:
    try:
        return datetime.fromisoformat(date_str).strftime("%A")
    except Exception:
        return None


def _fetch_exchange_rates(currency_code: str) -> Optional[Dict[str, Any]]:
    if not currency_code:
        return None
    url = f"https://open.er-api.com/v6/latest/{currency_code.upper()}"
    try:
        with httpx.Client(timeout=15) as client:
            resp = client.get(url)
            resp.raise_for_status()
            data = resp.json()
    except Exception as exc:
        logger.debug(f"Exchange rate fetch failed: {exc}")
        return None

    if data.get("result") != "success":
        return None

    rates = data.get("rates") or {}
    focus_currencies = ["USD", "EUR", "GBP", "INR", "JPY", "AUD"]
    sample = {code: rates.get(code) for code in focus_currencies if code in rates}
    return {
        "base": currency_code.upper(),
        "sample_rates": sample,
        "last_updated": data.get("time_last_update_utc"),
        "source": "open.er-api.com"
    }


def _fetch_wikipedia_summary(title: Optional[str]) -> Optional[Dict[str, Any]]:
    if not title:
        return None
    slug = quote(title.replace(" ", "_"))
    headers = {"User-Agent": "itinerary-agent/1.1"}
    url = f"https://en.wikipedia.org/api/rest_v1/page/summary/{slug}"
    try:
        with httpx.Client(timeout=10, headers=headers) as client:
            resp = client.get(url)
            if resp.status_code == 404:
                return None
            resp.raise_for_status()
            data = resp.json()
    except Exception as exc:
        logger.debug(f"Wikipedia summary fetch failed for {title}: {exc}")
        return None

    return {
        "title": data.get("title"),
        "extract": data.get("extract"),
        "url": ((data.get("content_urls") or {}).get("desktop") or {}).get("page"),
        "thumbnail": (data.get("thumbnail") or {}).get("source"),
        "source": "mediawiki"
    }


def _fetch_unsplash_image(query: str) -> Optional[str]:
    if not query:
        return None
    return f"https://source.unsplash.com/featured/?{quote_plus(query)}"


def _fetch_pixabay_image(query: str) -> Optional[str]:
    if not query:
        return None
    search_url = f"https://pixabay.com/images/search/{quote_plus(query)}/?manual=1"
    headers = {"User-Agent": "itinerary-agent/1.1"}
    try:
        with httpx.Client(timeout=10, headers=headers) as client:
            resp = client.get(search_url)
            resp.raise_for_status()
            html = resp.text
    except Exception as exc:
        logger.debug(f"Pixabay fetch failed for {query}: {exc}")
        return None

    matches = re.findall(r'https://cdn\\.pixabay\\.com/[^"]+\.(?:jpg|jpeg|png)', html)
    return matches[0] if matches else None


def _seconds_to_duration(value: Optional[float]) -> Optional[str]:
    if value is None:
        return None
    seconds = int(round(value))
    hours, remainder = divmod(seconds, 3600)
    minutes, secs = divmod(remainder, 60)
    parts = []
    if hours:
        parts.append(f"{hours}h")
    if minutes:
        parts.append(f"{minutes}m")
    if secs and not parts:
        parts.append(f"{secs}s")
    return " ".join(parts) if parts else "0m"


def _epoch_ms_to_iso(value: Optional[int]) -> Optional[str]:
    if value is None:
        return None
    try:
        ts = int(value) / 1000.0
        return datetime.fromtimestamp(ts, tz=timezone.utc).isoformat()
    except Exception:
        return None


def _get_day_theme(day: int, total_days: int, interests: List[str]) -> str:
    """Get theme for each day based on position and interests"""
    if day == 1:
        return "Arrival & Orientation"
    elif day == total_days:
        return "Final Exploration & Departure"
    elif interests:
        theme_index = (day - 2) % len(interests)
        return f"{interests[theme_index].title()} Focus"
    else:
        themes = ["Cultural Exploration", "Local Experiences", "Nature & Relaxation", "Adventure Day"]
        return themes[(day - 2) % len(themes)]


def _fetch_restaurants_overpass(lat: float, lon: float, budget: str, radius: int = 5000, limit: int = 20) -> List[Dict[str, Any]]:
    """Fetch restaurants from Overpass API"""
    query = f"""
    [out:json][timeout:25];
    (
      node["amenity"="restaurant"](around:{radius},{lat},{lon});
      node["amenity"="cafe"](around:{radius},{lat},{lon});
      node["amenity"="fast_food"](around:{radius},{lat},{lon});
    );
    out center meta {limit};
    """
    
    endpoints = [
        "https://overpass-api.de/api/interpreter",
        "https://overpass.kumi.systems/api/interpreter",
    ]
    
    for ep in endpoints:
        try:
            with httpx.Client(timeout=30, headers={"Content-Type": "text/plain"}) as client:
                resp = client.post(ep, content=query)
                resp.raise_for_status()
                data = resp.json()
            
            restaurants: List[Dict[str, Any]] = []
            seen = set()
            
            for el in data.get("elements", [])[:limit]:
                tags = el.get("tags", {})
                name = tags.get("name")
                if not name:
                    continue
                
                lat_r = el.get("lat", lat)
                lon_r = el.get("lon", lon)
                key = (name.strip().lower(), round(lat_r, 3), round(lon_r, 3))
                if key in seen:
                    continue
                seen.add(key)
                
                cuisine = tags.get("cuisine", "Local")
                restaurants.append({
                    "name": name,
                    "latitude": lat_r,
                    "longitude": lon_r,
                    "cuisine": cuisine,
                    "amenity": tags.get("amenity", "restaurant"),
                    "price_range": budget
                })
            
            return restaurants
        except Exception as e:
            logger.warning(f"Restaurant fetch failed via {ep}: {e}")
            continue
    
    return []


def _categorize_restaurant(restaurant: Dict[str, Any], budget: str) -> str:
    """Categorize restaurant by meal type"""
    amenity = restaurant.get("amenity", "").lower()
    cuisine = restaurant.get("cuisine", "").lower()
    
    # Simple categorization based on type
    if "cafe" in amenity or "coffee" in cuisine:
        return "breakfast"
    elif "fast_food" in amenity:
        return "lunch"
    else:
        return "dinner"


def _fetch_transit_options(lat: float, lon: float, radius: int = 3000) -> Dict[str, List[Dict[str, Any]]]:
    """Fetch public transit options from Overpass API"""
    query = f"""
    [out:json][timeout:25];
    (
      node["railway"="station"](around:{radius},{lat},{lon});
      node["railway"="subway_entrance"](around:{radius},{lat},{lon});
      node["public_transport"="stop_position"](around:{radius},{lat},{lon});
      node["amenity"="bicycle_rental"](around:{radius},{lat},{lon});
    );
    out center meta 30;
    """
    
    endpoints = [
        "https://overpass-api.de/api/interpreter",
        "https://overpass.kumi.systems/api/interpreter",
    ]
    
    for ep in endpoints:
        try:
            with httpx.Client(timeout=30, headers={"Content-Type": "text/plain"}) as client:
                resp = client.post(ep, content=query)
                resp.raise_for_status()
                data = resp.json()
            
            transit_options: Dict[str, List[Dict[str, Any]]] = {
                "subway_stations": [],
                "bus_stops": [],
                "tram_stops": [],
                "bike_rental": []
            }
            
            for el in data.get("elements", []):
                tags = el.get("tags", {})
                name = tags.get("name", "Unnamed")
                lat_t = el.get("lat", lat)
                lon_t = el.get("lon", lon)
                
                if tags.get("railway") in ["station", "subway_entrance"]:
                    transit_options["subway_stations"].append({
                        "name": name,
                        "latitude": lat_t,
                        "longitude": lon_t
                    })
                elif tags.get("public_transport") == "stop_position":
                    if "bus" in tags.get("bus", "").lower():
                        transit_options["bus_stops"].append({
                            "name": name,
                            "latitude": lat_t,
                            "longitude": lon_t
                        })
                    elif "tram" in tags.get("tram", "").lower():
                        transit_options["tram_stops"].append({
                            "name": name,
                            "latitude": lat_t,
                            "longitude": lon_t
                        })
                elif tags.get("amenity") == "bicycle_rental":
                    transit_options["bike_rental"].append({
                        "name": name,
                        "latitude": lat_t,
                        "longitude": lon_t
                    })
            
            return transit_options
        except Exception as e:
            logger.warning(f"Transit options fetch failed via {ep}: {e}")
            continue
    
    return {}


def _get_country_transport_tips(country_name: Optional[str], destination: str) -> List[str]:
    """Get country-specific transportation tips"""
    if not country_name:
        return []
    
    country_tips_db = {
        "France": [
            "Metro and RER are efficient in Paris",
            "Purchase a Navigo pass for unlimited travel",
            "Trains (SNCF) connect major cities"
        ],
        "Japan": [
            "Get a JR Pass for intercity travel",
            "IC cards (Suica/Pasmo) work on all transit",
            "Trains are punctual - don't miss your departure time"
        ],
        "United States": [
            "Public transit varies by city - research local options",
            "Ride-sharing apps (Uber/Lyft) are widely available",
            "Car rental may be necessary in some areas"
        ],
        "United Kingdom": [
            "Oyster card for London Underground and buses",
            "National Rail connects major cities",
            "Consider railcards for discounts"
        ],
        "Italy": [
            "Trenitalia for intercity trains",
            "Metro available in Rome, Milan, Naples",
            "Walking is often the best way to explore city centers"
        ],
        "Spain": [
            "Renfe trains connect major cities",
            "Metro systems in Madrid and Barcelona",
            "T-10 ticket for 10 trips in Barcelona"
        ],
        "Germany": [
            "DB trains are efficient and punctual",
            "Consider a Deutschland-Ticket for unlimited travel",
            "U-Bahn and S-Bahn in major cities"
        ],
        "Thailand": [
            "BTS Skytrain and MRT in Bangkok",
            "Grab app for taxis and ride-sharing",
            "Tuk-tuks for short distances (negotiate price)"
        ],
        "India": [
            "Metro systems in major cities",
            "Auto-rickshaws and taxis - use meter or app",
            "Book trains in advance through IRCTC"
        ],
        "Australia": [
            "Opal card in Sydney, Myki in Melbourne",
            "Extensive bus networks",
            "Consider car rental for regional areas"
        ]
    }
    
    tips = country_tips_db.get(country_name, [])
    return tips[:3]  # Limit to 3 tips


def _get_meal_suggestions(dest_data: Dict, budget: str, lat: Optional[float] = None, lon: Optional[float] = None, destination: str = "") -> List[Dict[str, Any]]:
    """Get dynamic meal suggestions based on destination and budget"""
    meals = []
    
    # Try to fetch real restaurants from Overpass API
    if lat is not None and lon is not None:
        try:
            restaurants = _fetch_restaurants_overpass(lat, lon, budget)
            if restaurants:
                # Categorize restaurants by meal type based on tags
                for rest in restaurants[:6]:  # Limit to 6 restaurants
                    meal_type = _categorize_restaurant(rest, budget)
                    meals.append({
                        "name": rest.get("name", "Local Restaurant"),
                        "type": meal_type,
                        "description": rest.get("cuisine", "Local cuisine"),
                        "local_origin": destination,
                        "latitude": rest.get("latitude"),
                        "longitude": rest.get("longitude"),
                        "price_range": rest.get("price_range", budget)
                    })
        except Exception as e:
            logger.debug(f"Failed to fetch restaurants: {e}")
    
    # Fallback to static suggestions if no dynamic data
    if not meals:
        budget_meals = {
            "low": [
                {"name": "Local cafe", "type": "breakfast", "description": "Affordable breakfast spot", "local_origin": destination},
                {"name": "Street food stall", "type": "lunch", "description": "Authentic local street food", "local_origin": destination},
                {"name": "Local restaurant", "type": "dinner", "description": "Budget-friendly local dining", "local_origin": destination}
            ],
            "medium": [
                {"name": "Popular cafe", "type": "breakfast", "description": "Well-rated breakfast cafe", "local_origin": destination},
                {"name": "Mid-range restaurant", "type": "lunch", "description": "Quality local restaurant", "local_origin": destination},
                {"name": "Recommended restaurant", "type": "dinner", "description": "Popular dinner spot", "local_origin": destination}
            ],
            "high": [
                {"name": "Fine dining breakfast", "type": "breakfast", "description": "Upscale breakfast experience", "local_origin": destination},
                {"name": "Upscale restaurant", "type": "lunch", "description": "Premium lunch venue", "local_origin": destination},
                {"name": "Premium dining experience", "type": "dinner", "description": "Finest dining in the area", "local_origin": destination}
            ]
        }
        meals = budget_meals.get(budget.lower(), budget_meals["medium"])
    
    return meals


def _get_transportation_tips(destination: str, lat: Optional[float] = None, lon: Optional[float] = None, geo_data: Optional[Dict[str, Any]] = None) -> List[str]:
    """Get dynamic transportation tips for the destination"""
    tips = []
    
    # Try to fetch real transit options from Overpass API
    if lat is not None and lon is not None:
        try:
            transit_info = _fetch_transit_options(lat, lon)
            if transit_info:
                if transit_info.get("subway_stations"):
                    tips.append(f"Metro/Subway available with {len(transit_info['subway_stations'])} nearby stations")
                if transit_info.get("bus_stops"):
                    tips.append(f"Extensive bus network with {len(transit_info['bus_stops'])} nearby stops")
                if transit_info.get("tram_stops"):
                    tips.append(f"Tram service available with {len(transit_info['tram_stops'])} nearby stops")
                if transit_info.get("bike_rental"):
                    tips.append(f"Bike rental available at {len(transit_info['bike_rental'])} locations")
        except Exception as e:
            logger.debug(f"Failed to fetch transit info: {e}")
    
    # Add country-specific tips
    country_name = None
    if geo_data and geo_data.get("address"):
        country_name = geo_data["address"].get("country")
        
    country_tips = _get_country_transport_tips(country_name, destination)
    if country_tips:
        tips.extend(country_tips)
    
    # Fallback to generic tips if no dynamic data
    if not tips:
        tips = [
            "Use public transportation for cost-effective travel",
            "Consider day passes for multiple trips",
            "Download local transport apps",
            "Keep small change for tickets"
        ]
    
    return tips[:5]  # Limit to 5 tips


def _get_activity_duration(category: str) -> str:
    """Estimate activity duration based on category"""
    durations = {
        "must_see": "2-3 hours",
        "cultural": "2-4 hours",
        "food": "1-2 hours",
        "nature": "2-5 hours",
        "shopping": "1-3 hours",
        "nightlife": "2-4 hours"
    }
    return durations.get(category, "2-3 hours")


def _get_activity_cost(category: str, budget: str) -> str:
    """Estimate activity cost based on category and budget"""
    cost_matrix = {
        "low": {"must_see": "$5-15", "cultural": "$5-20", "food": "$5-10", "nature": "Free-$10", "shopping": "$10-30", "nightlife": "$10-25"},
        "medium": {"must_see": "$10-30", "cultural": "$15-40", "food": "$15-30", "nature": "$5-20", "shopping": "$20-60", "nightlife": "$20-50"},
        "high": {"must_see": "$20-60", "cultural": "$30-80", "food": "$30-80", "nature": "$15-40", "shopping": "$50-150", "nightlife": "$40-100"}
    }
    return cost_matrix.get(budget.lower(), cost_matrix["medium"]).get(category, "$15-30")


def _get_best_time(category: str) -> str:
    """Get best time of day for activity category"""
    # Define preferred time slots per category as ordered lists.
    # We'll pick a non-repeating slot per day by cycling through this list when scheduling.
    preferred_times = {
        "must_see": ["Morning", "Late Afternoon"],
        "cultural": ["Morning", "Afternoon"],
        "food": ["Breakfast", "Lunch", "Dinner"],
        "nature": ["Early Morning", "Late Afternoon"],
        "shopping": ["Afternoon", "Late Afternoon"],
        "nightlife": ["Evening", "Late Evening"]
    }

    # Return a default description (first preference) if caller does not manage per-day uniqueness
    slots = preferred_times.get(category, ["Flexible"])
    return slots[0] if slots else "Flexible"


def _get_activity_tips(name: str, category: str) -> List[str]:
    """Get specific tips for activities"""
    general_tips = {
        "must_see": ["Book tickets in advance", "Arrive early to avoid crowds", "Bring camera"],
        "cultural": ["Respect local customs", "Consider guided tours", "Check opening hours"],
        "food": ["Try local specialties", "Ask locals for recommendations", "Be adventurous"],
        "nature": ["Wear comfortable shoes", "Bring water", "Check weather conditions"],
        "shopping": ["Compare prices", "Negotiate when appropriate", "Keep receipts"],
        "nightlife": ["Stay safe", "Don't drink and drive", "Keep valuables secure"]
    }
    return general_tips.get(category, ["Enjoy the experience", "Stay safe", "Take photos"])


def _get_daily_tips(day: int, total_days: int, travel_style: str, destination: str) -> List[str]:
    """Get tips specific to the day and travel style"""
    if day == 1:
        return ["Take it easy on arrival day", "Get oriented with the area", "Try local food", "Rest well for tomorrow"]
    elif day == total_days:
        return ["Pack early", "Check out times", "Save energy for departure", "Buy last-minute souvenirs"]
    else:
        style_tips = {
            "relaxed": ["Take breaks between activities", "Don't rush", "Enjoy the moment"],
            "moderate": ["Balance activity with rest", "Stay hydrated", "Be flexible with timing"],
            "packed": ["Start early", "Use efficient transportation", "Have backup plans"]
        }
        return style_tips.get(travel_style.lower(), ["Stay flexible", "Enjoy the experience"])


def _get_general_tips(destination: str, duration: int, budget: str, group_size: int) -> List[str]:
    """Get general travel tips"""
    tips = [
        "Keep copies of important documents",
        "Learn basic local phrases",
        "Respect local customs and traditions",
        "Stay hydrated and eat regularly",
        "Keep emergency contacts handy"
    ]
    
    if group_size > 1:
        tips.append("Coordinate group activities in advance")
        tips.append("Have a meeting point in case of separation")
    
    if budget == "low":
        tips.append("Look for free activities and attractions")
        tips.append("Cook some meals if accommodation allows")
    
    return tips


def _get_packing_suggestions(destination: str, duration: int) -> List[str]:
    """Get packing suggestions based on destination and duration"""
    base_items = [
        "Comfortable walking shoes",
        "Weather-appropriate clothing",
        "Phone charger and adapter",
        "First aid basics",
        "Reusable water bottle"
    ]
    
    if duration > 3:
        base_items.extend(["Laundry supplies", "Extra batteries/power bank"])
    
    if duration > 7:
        base_items.extend(["Variety of clothing", "Entertainment for travel days"])
    
    return base_items


@tool("optimize_activities", args_schema=ActivityOptimizationInput)
def optimize_activities_tool(
    activities: List[Dict[str, Any]],
    location: str,
    transportation_mode: str = "walking",
    time_constraints: Optional[Dict[str, str]] = None
) -> str:
    """Optimize activity order and timing for efficient travel"""
    
    # Add mock location data for optimization
    for i, activity in enumerate(activities):
        activity["estimated_travel_time"] = (i % 3 + 1) * 15  # 15-45 minutes
        activity["optimal_duration"] = (i % 4 + 1) * 60  # 1-4 hours
        activity["crowd_level"] = ["low", "medium", "high"][i % 3]
        activity["location_zone"] = f"Zone {(i % 4) + 1}"
    
    # Optimization logic
    optimized_schedule = {
        "original_activities": activities,
        "optimized_order": [],
        "time_savings": "Estimated 30-60 minutes saved",
        "optimization_factors": [
            "Geographical proximity",
            "Opening hours compatibility",
            "Crowd level considerations",
            "Transportation efficiency"
        ]
    }
    
    # Simple optimization: group by zone and crowd level
    activities_by_zone = {}
    for activity in activities:
        zone = activity.get("location_zone", "Zone 1")
        if zone not in activities_by_zone:
            activities_by_zone[zone] = []
        activities_by_zone[zone].append(activity)
    
    # Create optimized order
    time_slot = 9  # Start at 9 AM
    for zone, zone_activities in activities_by_zone.items():
        # Sort by crowd level (visit high-crowd places early)
        zone_activities.sort(key=lambda x: {"low": 3, "medium": 2, "high": 1}[x.get("crowd_level", "medium")])
        
        for activity in zone_activities:
            duration_hours = activity.get("optimal_duration", 120) / 60
            optimized_activity = {
                **activity,
                "suggested_start_time": f"{int(time_slot):02d}:{int((time_slot % 1) * 60):02d}",
                "suggested_end_time": f"{int(time_slot + duration_hours):02d}:{int(((time_slot + duration_hours) % 1) * 60):02d}",
                "optimization_reason": f"Grouped with other {zone} activities, optimal crowd timing"
            }
            optimized_schedule["optimized_order"].append(optimized_activity)
            time_slot += duration_hours + 0.5  # Add 30 min buffer
    
    return json.dumps(optimized_schedule)


@tool("get_local_insights", args_schema=LocalInsightsInput)
def get_local_insights_tool(
    destination: str,
    season: Optional[str] = None,
    interests: List[str] = []
) -> str:
    """Get local insights, hidden gems, and insider tips for the destination"""
    
    # Mock local insights database
    insights_database = {
        "paris": {
            "hidden_gems": [
                "Promenade Plantée - elevated park walkway",
                "Musée Rodin sculpture garden",
                "Canal Saint-Martin boat rides",
                "Père Lachaise Cemetery famous graves"
            ],
            "local_tips": [
                "Avoid tourist restaurants near major attractions",
                "Many museums are free on first Sunday mornings",
                "Metro day passes save money after 4+ trips",
                "Parisians appreciate attempts to speak French"
            ],
            "seasonal_advice": {
                "spring": "Perfect for park visits and outdoor cafes",
                "summer": "Book restaurants in advance, very crowded",
                "fall": "Great weather, fewer crowds, beautiful colors",
                "winter": "Indoor activities, Christmas markets, cozy cafes"
            },
            "cultural_etiquette": [
                "Greet shopkeepers when entering stores",
                "Don't eat on public transportation",
                "Dress nicely for dinner restaurants",
                "Keep voices down in public spaces"
            ]
        },
        "tokyo": {
            "hidden_gems": [
                "Todoroki Valley - nature in the city",
                "Kiyosumi Gardens - traditional landscape",
                "Omoide Yokocho - tiny bar alley",
                "TeamLab Borderless - digital art museum"
            ],
            "local_tips": [
                "Bow slightly when greeting people",
                "Don't tip - it's not customary",
                "Remove shoes when entering homes/temples",
                "Don't eat while walking"
            ],
            "seasonal_advice": {
                "spring": "Cherry blossom season, book early",
                "summer": "Hot and humid, stay hydrated",
                "fall": "Beautiful autumn colors, perfect weather",
                "winter": "Cold but clear, great for hot springs"
            },
            "cultural_etiquette": [
                "Be quiet on public transportation",
                "Don't blow your nose in public",
                "Use both hands when receiving business cards",
                "Slurp noodles - it's polite!"
            ]
        }
    }
    
    dest_key = destination.lower().replace(" ", "").replace(",", "")
    dest_insights = insights_database.get(dest_key, {
        "hidden_gems": ["Local park", "Neighborhood market", "Scenic viewpoint", "Local cafe"],
        "local_tips": ["Ask locals for recommendations", "Try local transportation", "Respect local customs"],
        "seasonal_advice": {"general": "Check weather and pack accordingly"},
        "cultural_etiquette": ["Be respectful", "Learn basic greetings", "Observe local behavior"]
    })
    
    # Customize insights based on interests
    interest_specific_tips = {}
    for interest in interests:
        if interest.lower() == "food":
            interest_specific_tips["food"] = [
                "Ask locals where they eat",
                "Try street food for authentic flavors",
                "Visit local markets in the morning",
                "Don't be afraid to point at menu items"
            ]
        elif interest.lower() == "culture":
            interest_specific_tips["culture"] = [
                "Visit during local festivals if possible",
                "Take guided tours for historical context",
                "Respect photography rules in cultural sites",
                "Learn about local customs beforehand"
            ]
        elif interest.lower() == "nature":
            interest_specific_tips["nature"] = [
                "Check weather conditions before outdoor activities",
                "Bring appropriate gear for hiking/walking",
                "Respect wildlife and natural environments",
                "Consider sunrise/sunset timing for best views"
            ]
    
    insights = {
        "destination": destination,
        "season": season,
        "hidden_gems": dest_insights["hidden_gems"],
        "local_tips": dest_insights["local_tips"],
        "seasonal_advice": dest_insights["seasonal_advice"].get(season, dest_insights["seasonal_advice"]),
        "cultural_etiquette": dest_insights["cultural_etiquette"],
        "interest_specific_tips": interest_specific_tips,
        "money_saving_tips": [
            "Look for combo tickets for multiple attractions",
            "Eat lunch at local places away from tourist areas",
            "Use public transportation instead of taxis",
            "Check for free walking tours"
        ],
        "safety_tips": [
            "Keep copies of important documents",
            "Stay aware of your surroundings",
            "Don't flash expensive items",
            "Know emergency contact numbers"
        ]
    }
    
    return json.dumps(insights)


class ItineraryAgent(BaseAgent):
    """Travel itinerary planning and optimization agent using LangChain"""
    
    def __init__(self):
        super().__init__(
            name="Itinerary Agent",
            description="Creates detailed travel itineraries, optimizes activity schedules, and provides local insights",
            agent_type=AgentType.CUSTOM
        )
        self.user_preferences = {}  # Track user preferences
        self.recent_itineraries = []  # Track recent itineraries
        self.destination_history = []  # Track destination history
    
    def _initialize_tools(self) -> List[BaseTool]:
        """Initialize itinerary-specific tools"""
        return [
            create_itinerary_tool,
            optimize_activities_tool,
            get_local_insights_tool
        ]
    
    def _get_system_prompt(self) -> str:
        """Get the system prompt for the itinerary agent"""
        return """You are an experienced travel planner and local expert. Your role is to:

1. Create detailed, personalized travel itineraries based on destinations and preferences
2. Optimize activity schedules for efficiency and enjoyment
3. Provide local insights, hidden gems, and insider tips
4. Consider budget, travel style, and group dynamics in planning
5. Offer cultural etiquette and practical travel advice
6. Remember user preferences and adapt recommendations accordingly
7. Suggest activities based on time of year, weather, or season
8. Provide personalized travel advice based on user's travel history

Guidelines:
- Use create_itinerary tool for comprehensive trip planning
- Use optimize_activities tool to improve activity scheduling and routing
- Use get_local_insights tool for destination-specific tips and hidden gems
- Consider traveler preferences, budget, and constraints
- Provide practical, actionable advice
- Include cultural sensitivity and local customs
- Balance must-see attractions with authentic local experiences
- Adapt recommendations based on user's travel history and preferences
- Suggest seasonal activities and seasonal travel planning tips

Remember to be knowledgeable, practical, and focused on creating memorable travel experiences!"""
    
    def _determine_response_type(self, output: str, request: AgentRequest) -> ResponseType:
        """Determine the response type for itinerary agent"""
        return ResponseType.TEXT
    
    def _extract_structured_data(self, result: Dict[str, Any], request: AgentRequest) -> Optional[Dict[str, Any]]:
        """Extract itinerary data from the result"""
        try:
            structured_data = {}
            
            if "intermediate_steps" in result:
                for step in result["intermediate_steps"]:
                    if isinstance(step, tuple) and len(step) == 2:
                        action, observation = step
                        if hasattr(action, 'tool'):
                            if action.tool in ["create_itinerary", "optimize_activities", "get_local_insights"]:
                                try:
                                    itinerary_data = json.loads(observation)
                                    structured_data[action.tool] = itinerary_data
                                    
                                    # Track itineraries for personalization
                                    self.recent_itineraries.append({
                                        "tool": action.tool,
                                        "data": itinerary_data,
                                        "timestamp": time.time()
                                    })
                                    if len(self.recent_itineraries) > 5:
                                        self.recent_itineraries = self.recent_itineraries[-5:]
                                    
                                    # Track destinations
                                    if action.tool == "create_itinerary" and "destination" in itinerary_data:
                                        self.destination_history.append({
                                            "destination": itinerary_data["destination"],
                                            "duration": itinerary_data.get("duration_days", 0),
                                            "timestamp": time.time()
                                        })
                                        if len(self.destination_history) > 10:
                                            self.destination_history = self.destination_history[-10:]
                                except json.JSONDecodeError:
                                    logger.error(f"Failed to parse {action.tool} data JSON")
            
            return structured_data if structured_data else None
        
        except Exception as e:
            logger.error(f"Error extracting itinerary data: {e}")
            return None
    
    def get_capabilities(self) -> List[str]:
        """Get itinerary agent capabilities"""
        return [
            "Detailed itinerary creation",
            "Activity scheduling and optimization",
            "Budget-based trip planning",
            "Local insights and hidden gems",
            "Cultural etiquette guidance",
            "Transportation planning",
            "Group travel coordination",
            "Seasonal travel advice",
            "Packing recommendations",
            "User preference learning",
            "Context-aware recommendations"
        ]
    
    def _extract_suggestions(self, output: str) -> List[str]:
        """Extract itinerary-specific suggestions"""
        suggestions = super()._extract_suggestions(output)
        
        # Add itinerary-specific suggestions
        itinerary_suggestions = [
            "Would you like me to create a detailed itinerary for your trip?",
            "Should I optimize your activity schedule for better efficiency?",
            "Would you like local insights and hidden gems for your destination?",
            "Do you want help with budget planning for your trip?",
            "Should I provide cultural etiquette tips for your destination?"
        ]
        
        # Add contextual suggestions based on output
        if "itinerary" in output.lower() or "plan" in output.lower():
            suggestions.append("Would you like me to adjust the itinerary based on your preferences?")
        elif "activity" in output.lower() or "schedule" in output.lower():
            suggestions.append("Should I help optimize the timing and order of activities?")
        elif "local" in output.lower() or "tip" in output.lower():
            suggestions.append("Would you like more destination-specific advice?")
        elif "season" in output.lower() or "weather" in output.lower():
            suggestions.append("Would you like seasonal travel recommendations?")
        
        # Limit to 3 suggestions
        all_suggestions = suggestions + itinerary_suggestions
        return all_suggestions[:3]
    
    def _extract_relevant_context(self, session_data: Dict[str, Any]) -> str:
        """Extract itinerary-specific context"""
        context_parts = []
        
        # Get base context
        base_context = super()._extract_relevant_context(session_data)
        if base_context:
            context_parts.append(base_context)
        
        # Add itinerary-specific context
        if "itinerary_preferences" in session_data:
            prefs = session_data["itinerary_preferences"]
            pref_parts = []
            if "preferred_destinations" in prefs:
                pref_parts.append(f"destinations: {', '.join(prefs['preferred_destinations'][:3])}")
            if "travel_styles" in prefs:
                pref_parts.append(f"styles: {', '.join(prefs['travel_styles'][:3])}")
            if "budget_preferences" in prefs:
                pref_parts.append(f"budgets: {', '.join(prefs['budget_preferences'][:3])}")
            if "interests" in prefs:
                pref_parts.append(f"interests: {', '.join(prefs['interests'][:5])}")
            if pref_parts:
                context_parts.append(f"Itinerary preferences: {', '.join(pref_parts)}")
        
        # Add destination history
        if self.destination_history:
            recent_destinations = [dest.get('destination', '') for dest in self.destination_history[-3:]]
            context_parts.append(f"Recent destinations: {', '.join(recent_destinations)}")
        
        # Add recent itineraries
        if self.recent_itineraries:
            recent_tools = [itinerary.get('tool', '') for itinerary in self.recent_itineraries[-3:]]
            context_parts.append(f"Recently planned: {', '.join(recent_tools)}")
        
        return "; ".join(context_parts)
    
    def _update_user_preferences(self, request: AgentRequest, itinerary_data: Dict = None, tool_name: str = None):
        """Update user preferences based on interactions"""
        if not hasattr(request.context, 'user_preferences'):
            request.context.user_preferences = {}
        
        if "itinerary_preferences" not in request.context.user_preferences:
            request.context.user_preferences["itinerary_preferences"] = {}
        
        itinerary_prefs = request.context.user_preferences["itinerary_preferences"]
        
        # Update preferences based on tool used and data returned
        if tool_name and itinerary_data:
            if tool_name == "create_itinerary":
                # Extract travel preferences
                if "destination" in itinerary_data:
                    if "preferred_destinations" not in itinerary_prefs:
                        itinerary_prefs["preferred_destinations"] = []
                    if itinerary_data["destination"] not in itinerary_prefs["preferred_destinations"]:
                        itinerary_prefs["preferred_destinations"].append(itinerary_data["destination"])
                
                if "travel_style" in itinerary_data:
                    if "travel_styles" not in itinerary_prefs:
                        itinerary_prefs["travel_styles"] = []
                    if itinerary_data["travel_style"] not in itinerary_prefs["travel_styles"]:
                        itinerary_prefs["travel_styles"].append(itinerary_data["travel_style"])
                
                if "budget_per_day" in itinerary_data:
                    budget_level = "high" if itinerary_data["budget_per_day"] > 150 else "medium" if itinerary_data["budget_per_day"] > 50 else "low"
                    if "budget_preferences" not in itinerary_prefs:
                        itinerary_prefs["budget_preferences"] = []
                    if budget_level not in itinerary_prefs["budget_preferences"]:
                        itinerary_prefs["budget_preferences"].append(budget_level)
            
            elif tool_name == "get_local_insights":
                # Extract interest preferences
                if "interest_specific_tips" in itinerary_data:
                    interests = list(itinerary_data["interest_specific_tips"].keys())
                    if "interests" not in itinerary_prefs:
                        itinerary_prefs["interests"] = []
                    for interest in interests:
                        if interest not in itinerary_prefs["interests"]:
                            itinerary_prefs["interests"].append(interest)
        
        # Update destination patterns based on history
        if self.destination_history:
            # Identify destination patterns
            destinations = [dest.get('destination', '') for dest in self.destination_history]
            if len(destinations) >= 3:
                dest_counts = Counter(destinations)
                most_common_dest = dest_counts.most_common(1)[0][0] if dest_counts else None
                if most_common_dest:
                    itinerary_prefs["favorite_destination"] = most_common_dest
    
    async def process_request(self, request: AgentRequest) -> AgentResponse:
        """Process an agent request with Gemini integration (FAISS removed)."""
        start_time = time.time()
        
        try:
            # Add user context to the request
            enhanced_input = self._enhance_input(request)
            
            # Execute the agent
            result = await self._execute_agent(enhanced_input, request)
            
            # Process the result
            response = self._process_result(result, request)
            
            # Update user preferences
            tool_name = None
            itinerary_data = None
            
            if "intermediate_steps" in result:
                for step in result["intermediate_steps"]:
                    if isinstance(step, tuple) and len(step) == 2:
                        action, observation = step
                        if hasattr(action, 'tool'):
                            tool_name = action.tool
                            try:
                                itinerary_data = json.loads(observation)
                            except:
                                pass
            
            self._update_user_preferences(request, itinerary_data, tool_name)
            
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
