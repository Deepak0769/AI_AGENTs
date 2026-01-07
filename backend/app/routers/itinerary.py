from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import List, Optional, Dict, Any
import httpx
import math
import time
from app.agents.itinerary_agent import ItineraryAgent
from app.gemini_manager import gemini_manager
from app.routers.hotels import get_hotels_from_free_apis, get_fallback_hotels
from app.models import AgentRequest, AgentType, ConversationContext
import json
import logging

logger = logging.getLogger(__name__)
router = APIRouter()

class ItineraryRequest(BaseModel):
    destination: str
    days: int
    interests: List[str] = []
    budget: Optional[str] = "medium"
    travel_style: Optional[str] = "moderate"
    group_size: Optional[int] = 1
    stateCapitalInfo: Optional[Dict[str, Any]] = None
    locationData: Optional[Dict[str, Any]] = None

class EnhancedActivity(BaseModel):
    name: str
    category: str
    description: str
    llm_enhanced_description: str
    estimated_duration: str
    estimated_cost: float
    best_time: str
    tips: List[str]
    priority: int
    image_url: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    map_url: Optional[str] = None
    info_url: Optional[str] = None
    weather_forecast: Optional[Dict[str, Any]] = None  # Weather for this activity's location/time

class MealSuggestion(BaseModel):
    name: str
    type: str  # breakfast/lunch/dinner/snack
    description: str
    local_origin: Optional[str] = None
    image_url: Optional[str] = None


class WeatherForecast(BaseModel):
    date: str
    weekday: Optional[str] = None
    summary: Optional[str] = None
    temperature_max_c: Optional[float] = None
    temperature_min_c: Optional[float] = None
    precipitation_probability_percent: Optional[float] = None


class WeatherOverview(BaseModel):
    current: Optional[Dict[str, Any]] = None
    daily_forecast: List[WeatherForecast] = []


class HotelRecommendation(BaseModel):
    id: Optional[str] = None
    name: str
    summary: Optional[str] = None
    star_rating: Optional[float] = None
    price_tier: Optional[str] = None
    estimated_price: Optional[float] = None
    distance_km: Optional[float] = None
    distance: Optional[float] = None
    amenities: List[str] = []
    image_url: Optional[str] = None
    map_url: Optional[str] = None
    address: Optional[str] = None
    neighborhood: Optional[Dict[str, Any]] = None
    type: Optional[str] = None
    price_range: Optional[Dict[str, float]] = None
    website: Optional[str] = None
    phone: Optional[str] = None

class EnhancedItineraryDay(BaseModel):
    day: int
    theme: str
    activities: List[EnhancedActivity]
    meals: List[MealSuggestion]
    transportation: List[str]
    estimated_cost: float
    tips: List[str]
    llm_day_summary: str
    weather: Optional[WeatherForecast] = None
    transit_segments: List[Dict[str, Any]] = []
    budget_breakdown: Dict[str, float]

class EnhancedItineraryResponse(BaseModel):
    destination: str
    duration_days: int
    travel_style: str
    budget_per_day: float
    total_estimated_cost: float
    group_size: int
    daily_plans: List[EnhancedItineraryDay]
    general_tips: List[str]
    packing_suggestions: List[str]
    llm_destination_overview: str
    llm_travel_insights: str
    recommended_hotels: List[HotelRecommendation] = []
    hotels: List[HotelRecommendation] = []
    destination_weather: Optional[WeatherOverview] = None
    weather: List[WeatherForecast] = []
    budget_summary: Dict[str, float]
    currency_rates: Optional[Dict[str, Any]] = None
    destination_media: Dict[str, Any] = {}

@router.post("/plan", response_model=EnhancedItineraryResponse)
async def plan_itinerary(req: ItineraryRequest):
    """Enhanced itinerary planning with n8n webhook, Gemini LLM, and free APIs integration"""
    try:
        logger.info(f"Creating enhanced itinerary for {req.destination} ({req.days} days)")
        
        # Step 1: Call n8n webhook for itinerary processing with external APIs
        n8n_itinerary = None
        n8n_enrichment = {}
        try:
            from app.services.n8n_service import n8n_service
            from app.config import settings
            
            if settings.N8N_URL:
                logger.info("🔄 Calling n8n webhook at /webhook/trigger for itinerary generation...")
                
                # Prepare comprehensive payload for n8n to use with external APIs
                webhook_payload = {
                    "destination": req.destination,
                    "days": req.days,
                    "interests": req.interests,
                    "budget": req.budget,
                    "travel_style": req.travel_style,
                    "group_size": req.group_size,
                    "timestamp": time.time(),
                    "source": "itinerary_agent",
                    # Add API hints for n8n to call external services
                    "required_apis": {
                        "geocoding": "nominatim",
                        "pois": "overpass",
                        "weather": "open-meteo",
                        "photos": "pixabay_or_wikipedia",
                        "place_info": "wikipedia",
                        "hotels": "overpass"
                    }
                }
                
                # Call n8n webhook at /webhook/trigger
                n8n_response = await n8n_service.trigger_webhook_direct(webhook_payload)
                
                if n8n_response.get("success"):
                    n8n_data = n8n_response.get("data", {})
                    
                    # Check if n8n returned a complete itinerary
                    if "itinerary" in n8n_data:
                        n8n_itinerary = n8n_data["itinerary"]
                        logger.info(f"✅ n8n returned complete itinerary with {len(n8n_itinerary.get('daily_plans', []))} days")
                    elif isinstance(n8n_data, dict) and "daily_plans" in n8n_data:
                        # n8n returned itinerary at root level
                        n8n_itinerary = n8n_data
                        logger.info(f"✅ n8n returned itinerary at root level with {len(n8n_itinerary.get('daily_plans', []))} days")
                    
                    # Extract enrichment data (POIs, weather, hotels from APIs)
                    if "enrichment" in n8n_data:
                        n8n_enrichment = n8n_data["enrichment"]
                        logger.info(f"✅ n8n enrichment data: {list(n8n_enrichment.keys())}")
                    elif "api_data" in n8n_data:
                        n8n_enrichment = n8n_data["api_data"]
                        logger.info(f"✅ n8n API data: {list(n8n_enrichment.keys())}")
                    
                    logger.info(f"✅ n8n webhook successful - received data with keys: {list(n8n_data.keys())}")
                else:
                    error_msg = n8n_response.get("error", "Unknown error")
                    logger.warning(f"⚠️ n8n webhook failed: {error_msg}")
                    if "Cannot connect" in error_msg or "404" in error_msg:
                        logger.warning("💡 Make sure n8n webhook is created at http://localhost:5678/webhook/trigger")
                    
        except Exception as n8n_error:
            logger.warning(f"⚠️ n8n webhook error: {n8n_error}")
            logger.info("💡 Tip: Create webhook in n8n at http://localhost:5678 - path: 'trigger'")
        
        # Step 2: Use n8n webhook output directly if available
        base_itinerary = None
        
        if n8n_itinerary:
            # n8n webhook returned complete itinerary - USE IT DIRECTLY
            logger.info("✅ Using n8n webhook output directly (no local generation)")
            base_itinerary = n8n_itinerary
            base_itinerary['generated_by'] = 'n8n_webhook'
            base_itinerary['n8n_enriched'] = True
            base_itinerary['uses_external_apis'] = True
            
            # Merge any additional enrichment data from APIs
            if n8n_enrichment:
                base_itinerary['api_enrichment'] = n8n_enrichment
                logger.info(f"✅ Merged API enrichment: {list(n8n_enrichment.keys())}")
            
            # RETURN n8n result directly without any local processing
            logger.info("🎯 Returning n8n webhook output directly to frontend")
            return {
                "status": "success",
                "itinerary": base_itinerary,
                "message": "Itinerary generated by n8n webhook with external APIs",
                "source": "n8n_webhook"
            }
                
        else:
            # Only use local generation if n8n webhook failed/unavailable
            logger.warning("⚠️ n8n webhook not available - falling back to local generation")
            logger.info("📌 Note: To use n8n, create webhook at http://localhost:5678/webhook/trigger")
            itinerary_agent = ItineraryAgent()
            
            # Create AgentRequest object with all required fields
            agent_request = AgentRequest(
                content=f"Plan a {req.days}-day trip to {req.destination}",
                user_id="frontend_user",
                conversation_id="itinerary_session",
                context=ConversationContext(
                    current_agent="itinerary",
                    active_task="itinerary_planning",
                    user_intent="plan_trip",
                    session_data={
                        "destination": req.destination,
                        "duration_days": req.days,
                        "interests": req.interests,
                        "budget": req.budget,
                        "travel_style": req.travel_style,
                        "group_size": req.group_size,
                        "n8n_enrichment": n8n_enrichment
                    }
                )
            )
            
            # Create base itinerary using the agent's process_request method
            # (Uses Gemini + FAISS + OpenStreetMap + Wikipedia + Open-Meteo APIs)
            agent_response = await itinerary_agent.process_request(agent_request)
            
            try:
                base_itinerary = json.loads(agent_response.response)
                base_itinerary['generated_by'] = 'local_agent'
                base_itinerary['uses_external_apis'] = True
                
                # Merge n8n enrichment if available
                if n8n_enrichment:
                    base_itinerary['n8n_enriched'] = True
                    base_itinerary['api_enrichment'] = n8n_enrichment
                    logger.info("✅ Merged n8n API enrichment data into local itinerary")
                
            except (json.JSONDecodeError, AttributeError) as parse_error:
                # Fallback if JSON parsing fails
                logger.error(f"⚠️ JSON parsing failed: {parse_error}")
                base_itinerary = create_fallback_itinerary(req)
                base_itinerary['generated_by'] = 'fallback'
        
        # Step 4: Enhance with Gemini descriptions (only for local generation)
        enhanced_itinerary = await enhance_itinerary_with_llm(base_itinerary, req)
        
        return enhanced_itinerary
        
    except Exception as e:
        logger.error(f"Error creating enhanced itinerary: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to create itinerary: {str(e)}")

async def enhance_itinerary_with_llm(base_itinerary: Dict[str, Any], req: ItineraryRequest) -> EnhancedItineraryResponse:
    """Enhance the base itinerary using Gemini prompts (FAISS removed)."""
    destination_prompt = (
        f"Write a captivating 2-3 sentence overview for {req.destination}, covering culture, cuisine, and vibe."
    )
    destination_overview = gemini_manager.generate_response(destination_prompt)

    insights_prompt = (
        f"Provide 2-3 concise, practical tips for visiting {req.destination} on a {req.days}-day trip. "
        "Include best times for attractions, customs, and a money-saving tip."
    )
    travel_insights = gemini_manager.generate_response(insights_prompt)

    destination_context = base_itinerary.get("destination_context", {}) or {}
    weather_context = destination_context.get("weather") or {}
    daily_weather_raw = weather_context.get("daily_forecast") or []
    current_weather_raw = weather_context.get("current")
    destination_weather = _build_weather_overview(current_weather_raw, daily_weather_raw)

    budget_level = (req.budget or "medium").lower()

    hotels = await _fetch_hotels_for_destination(req.destination, budget_level)
    avg_lodging_per_night = _compute_average_hotel_price(hotels, budget_level)

    enhanced_daily_plans: List[EnhancedItineraryDay] = []
    seen_names: set = set()
    daily_budget_details: List[Dict[str, float]] = []

    base_daily_plans = base_itinerary.get("daily_plans", []) or []

    for day_plan in base_daily_plans:
        day_number = day_plan.get("day", 1)
        activities_for_prompt = ", ".join([act.get("name", "Activity") for act in day_plan.get("activities", [])]) or "local highlights"
        day_summary_prompt = (
            f"Describe day {day_number} of a {req.days}-day trip to {req.destination}. "
            f"Theme: {day_plan.get('theme', 'Exploration')}. "
            f"Activities include: {activities_for_prompt}. "
            "Write an inspiring summary of this day in 1-2 sentences:"
        )
        day_summary = gemini_manager.generate_response(day_summary_prompt)

        raw_activities = day_plan.get("activities", []) or []
        slot_defaults = ["morning", "afternoon", "evening", "flex"]
        enriched_raw: List[Dict[str, Any]] = []
        for activity in raw_activities:
            activity_copy = dict(activity)
            if not (activity_copy.get("latitude") and activity_copy.get("longitude")):
                coords = await _geocode_place(activity_copy.get("name", ""), req.destination)
                if coords:
                    activity_copy["latitude"], activity_copy["longitude"] = coords
            enriched_raw.append(activity_copy)

        ordered_activities = _order_by_proximity(enriched_raw)
        enhanced_activities: List[EnhancedActivity] = []

        for idx, activity in enumerate(ordered_activities):
            activity_name = activity.get("name", "Attraction")
            norm_name = activity_name.strip().lower()
            if norm_name in seen_names:
                continue
            seen_names.add(norm_name)

            activity_prompt = (
                f"Describe visiting {activity_name} in {req.destination} in 1-2 sentences: what to expect and why it's special."
            )
            enhanced_description = gemini_manager.generate_response(activity_prompt)

            best_time = activity.get("best_time") or (slot_defaults[idx] if idx < len(slot_defaults) else "morning")
            lat = activity.get("latitude")
            lon = activity.get("longitude")
            map_url = f"https://www.google.com/maps/search/?api=1&query={lat},{lon}" if lat and lon else None

            image_url = activity.get("image") or await _fetch_place_image(activity_name, req.destination)

            # Fetch Wikipedia info for this specific attraction
            wiki_info = await _fetch_place_wikipedia_info(activity_name)
            if wiki_info:
                # Enhance description with Wikipedia extract if available
                if not description or description.startswith("Discover"):
                    description = wiki_info.get("extract", description)

            est_cost = activity.get("estimated_cost", 20.0)
            if isinstance(est_cost, str):
                est_cost = _parse_cost_to_float(est_cost)

            description = activity.get("description") or activity.get("summary") or f"Discover {activity_name} in {req.destination}."
            tips = activity.get("tips") or []
            if isinstance(tips, str):
                tips = [tips]

            # Fetch weather for this specific activity location
            activity_weather = None
            if lat and lon:
                # Try to get weather for the specific day (if we have day_weather_raw with date)
                target_date = None
                if day_weather_raw and isinstance(day_weather_raw, dict):
                    target_date = day_weather_raw.get("date")
                activity_weather = await _fetch_activity_weather(lat, lon, target_date)
                
                # Add weather info to tips for better visibility
                if activity_weather:
                    weather_condition = activity_weather.get("condition", "").lower()
                    temp_info = ""
                    if activity_weather.get("temperature_c"):
                        temp_info = f"{activity_weather.get('temperature_c'):.1f}°C"
                    elif activity_weather.get("temperature_max_c"):
                        temp_info = f"{activity_weather.get('temperature_min_c'):.0f}-{activity_weather.get('temperature_max_c'):.0f}°C"
                    
                    if temp_info and weather_condition:
                        weather_tip = f"Weather: {weather_condition.capitalize()}, {temp_info}"
                        if activity_weather.get("precipitation_chance") and activity_weather["precipitation_chance"] > 40:
                            weather_tip += f" (Rain: {activity_weather['precipitation_chance']:.0f}%)"
                        tips = [weather_tip] + tips  # Add weather as first tip

            enhanced_activity = EnhancedActivity(
                name=activity_name,
                category=activity.get("category", "general"),
                description=description,
                llm_enhanced_description=enhanced_description,
                estimated_duration=activity.get("estimated_duration", "2-3 hours"),
                estimated_cost=float(est_cost),
                best_time=best_time,
                tips=tips,
                priority=activity.get("priority", 3),
                image_url=image_url,
                latitude=lat,
                longitude=lon,
                map_url=map_url,
                info_url=activity.get("info_url") or activity.get("infoUrl"),
                weather_forecast=activity_weather
            )
            enhanced_activities.append(enhanced_activity)

        meal_suggestions = await _generate_meal_suggestions(req.destination, idx=day_number)
        raw_transport = day_plan.get("transportation", "Walking/Public transport")
        if isinstance(raw_transport, str):
            transport_list = [raw_transport]
        elif isinstance(raw_transport, list):
            transport_list = [str(t) for t in raw_transport]
        else:
            transport_list = ["Walking/Public transport"]

        transit_segments = _format_transit_segments(day_plan.get("transit_recommendations"))

        day_weather_raw = day_plan.get("weather_outlook")
        if not day_weather_raw and daily_weather_raw:
            idx_weather = day_number - 1
            if 0 <= idx_weather < len(daily_weather_raw):
                day_weather_raw = daily_weather_raw[idx_weather]
        day_weather = _to_weather_forecast(day_weather_raw)

        activity_cost_total = sum(a.estimated_cost for a in enhanced_activities)
        meal_costs = _estimate_meal_costs(budget_level)
        meal_cost_total = sum(meal_costs.values())
        transport_cost_estimate = _estimate_transport_cost(budget_level, transport_list, transit_segments)
        misc_cost_estimate = _estimate_misc_cost(activity_cost_total, meal_cost_total, transport_cost_estimate, budget_level)
        lodging_cost_estimate = avg_lodging_per_night or 0.0

        budget_breakdown = {
            "lodging": round(lodging_cost_estimate, 2),
            "activities": round(activity_cost_total, 2),
            "food": round(meal_cost_total, 2),
            "transport": round(transport_cost_estimate, 2),
            "misc": round(misc_cost_estimate, 2)
        }
        budget_breakdown["per_day_total"] = round(sum(budget_breakdown.values()), 2)
        daily_budget_details.append(budget_breakdown)

        day_tips = day_plan.get("tips", [])
        if isinstance(day_tips, str):
            day_tips = [day_tips]

        enhanced_day = EnhancedItineraryDay(
            day=day_number,
            theme=day_plan.get("theme", "Exploration"),
            activities=enhanced_activities,
            meals=meal_suggestions,
            transportation=transport_list,
            estimated_cost=budget_breakdown["per_day_total"],
            tips=day_tips,
            llm_day_summary=day_summary,
            weather=day_weather,
            transit_segments=transit_segments,
            budget_breakdown=budget_breakdown
        )
        enhanced_daily_plans.append(enhanced_day)

    budget_summary = _aggregate_budget_details(daily_budget_details, len(enhanced_daily_plans) or req.days)

    baseline_budget = base_itinerary.get("budget_per_day", 80.0)
    budget_per_day_value = budget_summary.get("average_daily_spend") or baseline_budget
    total_estimated_cost_value = budget_summary.get("total_trip_cost") or base_itinerary.get("total_estimated_cost", baseline_budget * req.days)

    budget_summary = {k: float(round(v, 2)) for k, v in budget_summary.items()}
    budget_per_day_value = float(round(budget_per_day_value, 2))
    total_estimated_cost_value = float(round(total_estimated_cost_value, 2))

    general_tips = base_itinerary.get("general_tips", [
        "Stay hydrated",
        "Keep important documents safe",
        "Learn basic local phrases"
    ])
    packing_suggestions = base_itinerary.get("packing_suggestions", [
        "Comfortable walking shoes",
        "Weather-appropriate clothing",
        "Camera"
    ])

    currency_rates = destination_context.get("currency_rates") if isinstance(destination_context, dict) else None
    destination_media = destination_context.get("media") if isinstance(destination_context, dict) else {}

    enhanced_response = EnhancedItineraryResponse(
        destination=base_itinerary.get("destination", req.destination),
        duration_days=base_itinerary.get("duration_days", req.days),
        travel_style=base_itinerary.get("travel_style", req.travel_style),
        budget_per_day=budget_per_day_value,
        total_estimated_cost=total_estimated_cost_value,
        group_size=base_itinerary.get("group_size", req.group_size),
        daily_plans=enhanced_daily_plans,
        general_tips=general_tips,
        packing_suggestions=packing_suggestions,
        llm_destination_overview=destination_overview,
        llm_travel_insights=travel_insights,
        recommended_hotels=hotels,
        hotels=hotels,
        destination_weather=destination_weather,
        weather=destination_weather.daily_forecast if destination_weather else [],
        budget_summary=budget_summary,
        currency_rates=currency_rates,
        destination_media=destination_media or {}
    )

    return enhanced_response


def _build_weather_overview(
    current_weather: Optional[Dict[str, Any]],
    daily_forecast_raw: List[Dict[str, Any]]
) -> Optional[WeatherOverview]:
    if not current_weather and not daily_forecast_raw:
        return None

    daily_forecast: List[WeatherForecast] = []
    for entry in daily_forecast_raw:
        forecast = _to_weather_forecast(entry)
        if forecast:
            daily_forecast.append(forecast)

    return WeatherOverview(current=current_weather, daily_forecast=daily_forecast)


def _to_weather_forecast(raw: Optional[Dict[str, Any]]) -> Optional[WeatherForecast]:
    if not raw:
        return None
    date_value = raw.get("date") or raw.get("time") or ""
    return WeatherForecast(
        date=str(date_value),
        weekday=raw.get("weekday"),
        summary=raw.get("summary"),
        temperature_max_c=_safe_float(
            raw.get("temperature_max_c") or raw.get("temperature_2m_max")
        ),
        temperature_min_c=_safe_float(
            raw.get("temperature_min_c") or raw.get("temperature_2m_min")
        ),
        precipitation_probability_percent=_safe_float(
            raw.get("precipitation_probability_percent")
            or raw.get("precipitation_probability_max")
        )
    )


def _format_transit_segments(raw_segments: Optional[List[Dict[str, Any]]]) -> List[Dict[str, Any]]:
    formatted: List[Dict[str, Any]] = []
    for segment in raw_segments or []:
        summary = segment.get("summary") or {}
        legs = summary.get("legs") or []
        formatted.append({
            "from": segment.get("from"),
            "to": segment.get("to"),
            "duration": summary.get("duration"),
            "transit_time": summary.get("transit_time"),
            "walking_time": summary.get("walking_time"),
            "modes": [leg.get("mode") for leg in legs if leg.get("mode")],
            "legs": [
                {
                    "mode": leg.get("mode"),
                    "route": leg.get("route"),
                    "start_time": leg.get("start_time"),
                    "end_time": leg.get("end_time"),
                    "duration": leg.get("duration")
                }
                for leg in legs
            ]
        })
    return formatted


async def _fetch_hotels_for_destination(destination: str, budget_level: str) -> List[HotelRecommendation]:
    preferred_tier = _map_budget_to_price_tier(budget_level)
    results: List[Dict[str, Any]] = []
    try:
        payload = await get_hotels_from_free_apis(
            destination,
            preferred_price_tier=preferred_tier,
            include_neighborhood=True
        )
        results = ((((payload or {}).get("data") or {}).get("body") or {}).get("searchResults") or {}).get("results", [])
    except Exception as exc:
        logger.debug(f"Free hotel lookup failed for {destination}: {exc}")

    if not results:
        try:
            results = get_fallback_hotels(destination)
        except Exception:
            results = []

    recommendations: List[HotelRecommendation] = []
    for entry in results:
        converted = _convert_hotel_result(entry)
        if converted:
            recommendations.append(converted)
        if len(recommendations) >= 6:
            break
    return recommendations


def _convert_hotel_result(hotel: Dict[str, Any]) -> Optional[HotelRecommendation]:
    name = hotel.get("name")
    if not name:
        return None

    price_block = (hotel.get("ratePlan") or {}).get("price") or {}
    estimated_price = _safe_float(price_block.get("exactCurrent"))
    if estimated_price is None:
        estimated_price = _safe_float(price_block.get("current"))

    image_url = None
    for image in hotel.get("images") or []:
        image_url = image.get("url") or image.get("thumbnail")
        if image_url:
            break
    if not image_url and isinstance(hotel.get("image"), str):
        image_url = hotel.get("image")

    address = _format_address_block(hotel.get("address") or {})
    distance_km = hotel.get("distanceKm")
    if distance_km is None:
        for landmark in hotel.get("landmarks") or []:
            dist = landmark.get("distance")
            if isinstance(dist, str) and "km" in dist.lower():
                try:
                    distance_km = float(dist.lower().replace("km", "").strip())
                    break
                except Exception:
                    continue

    price_tier = hotel.get("priceTier") or _map_budget_to_price_tier_from_price(estimated_price)
    summary = hotel.get("summary") or hotel.get("shortDescription")
    distance_value = None
    distance_km_value = _safe_float(distance_km)
    if distance_km_value is not None:
        distance_value = int(round(distance_km_value * 1000))

    price_range = None
    if estimated_price:
        price_range = {
            "min": round(max(40.0, estimated_price * 0.85), 2),
            "max": round(estimated_price * 1.15, 2)
        }

    identifier = hotel.get("id") or hotel.get("hotelId") or name

    return HotelRecommendation(
        id=str(identifier),
        name=name,
        summary=summary,
        star_rating=_safe_float(hotel.get("starRating")),
        price_tier=price_tier,
        estimated_price=estimated_price,
        distance_km=distance_km_value,
        distance=distance_value,
        amenities=hotel.get("amenities", []),
        image_url=image_url,
        map_url=hotel.get("mapUrl"),
        address=address,
        neighborhood=hotel.get("neighborhood"),
        type=price_tier,
        price_range=price_range,
        website=hotel.get("website"),
        phone=hotel.get("phone")
    )


def _map_budget_to_price_tier(budget: str) -> str:
    mapping = {
        "low": "budget",
        "budget": "budget",
        "medium": "mid-range",
        "moderate": "mid-range",
        "mid": "mid-range",
        "high": "luxury",
        "luxury": "luxury"
    }
    return mapping.get(budget.lower(), "mid-range")


def _map_budget_to_price_tier_from_price(price: Optional[float]) -> Optional[str]:
    if price is None:
        return None
    if price < 120:
        return "budget"
    if price < 220:
        return "mid-range"
    return "luxury"


def _compute_average_hotel_price(hotels: List[HotelRecommendation], budget_level: str) -> float:
    prices = [hotel.estimated_price for hotel in hotels if hotel.estimated_price]
    if prices:
        return sum(prices) / len(prices)
    fallback = {"low": 85.0, "medium": 135.0, "moderate": 135.0, "high": 230.0, "luxury": 230.0}
    return fallback.get(budget_level, 135.0)


def _estimate_meal_costs(budget_level: str) -> Dict[str, float]:
    presets = {
        "low": {"breakfast": 8.0, "lunch": 12.0, "dinner": 18.0},
        "budget": {"breakfast": 8.0, "lunch": 12.0, "dinner": 18.0},
        "medium": {"breakfast": 12.0, "lunch": 18.0, "dinner": 28.0},
        "moderate": {"breakfast": 12.0, "lunch": 18.0, "dinner": 28.0},
        "high": {"breakfast": 20.0, "lunch": 30.0, "dinner": 45.0},
        "luxury": {"breakfast": 22.0, "lunch": 35.0, "dinner": 55.0}
    }
    return presets.get(budget_level, presets["medium"])


def _estimate_transport_cost(
    budget_level: str,
    transport_list: List[str],
    transit_segments: List[Dict[str, Any]]
) -> float:
    base = {
        "low": 8.0,
        "budget": 8.0,
        "medium": 15.0,
        "moderate": 15.0,
        "high": 25.0,
        "luxury": 32.0
    }.get(budget_level, 15.0)

    if transit_segments:
        base += 4.0  # tickets or day-pass add-on

    if any("ride" in t.lower() or "taxi" in t.lower() for t in transport_list):
        base += 10.0

    return base


def _estimate_misc_cost(
    activity_cost: float,
    meal_cost: float,
    transport_cost: float,
    budget_level: str
) -> float:
    ratio = {
        "low": 0.07,
        "budget": 0.07,
        "medium": 0.1,
        "moderate": 0.1,
        "high": 0.15,
        "luxury": 0.18
    }.get(budget_level, 0.1)
    subtotal = activity_cost + meal_cost + transport_cost
    return max(5.0, subtotal * ratio)


def _aggregate_budget_details(breakdowns: List[Dict[str, float]], day_count: int) -> Dict[str, float]:
    if not breakdowns:
        return {
            "lodging_total": 0.0,
            "activities_total": 0.0,
            "food_total": 0.0,
            "transport_total": 0.0,
            "misc_total": 0.0,
            "total_trip_cost": 0.0,
            "average_daily_spend": 0.0,
            "lodging_per_night": 0.0,
            "activities_per_day": 0.0,
            "food_per_day": 0.0,
            "transport_per_day": 0.0,
            "misc_per_day": 0.0
        }

    totals = {key: 0.0 for key in ["lodging", "activities", "food", "transport", "misc"]}
    for entry in breakdowns:
        for key in totals:
            totals[key] += entry.get(key, 0.0)

    days = max(day_count, len(breakdowns), 1)
    total_trip_cost = sum(totals.values())

    summary = {
        "lodging_total": totals["lodging"],
        "activities_total": totals["activities"],
        "food_total": totals["food"],
        "transport_total": totals["transport"],
        "misc_total": totals["misc"],
        "total_trip_cost": total_trip_cost,
        "average_daily_spend": total_trip_cost / days,
        "lodging_per_night": totals["lodging"] / days,
        "activities_per_day": totals["activities"] / days,
        "food_per_day": totals["food"] / days,
        "transport_per_day": totals["transport"] / days,
        "misc_per_day": totals["misc"] / days
    }
    return summary


def _format_address_block(address: Dict[str, Any]) -> Optional[str]:
    if not address:
        return None
    parts = [
        address.get("streetAddress"),
        address.get("locality"),
        address.get("region"),
        address.get("postalCode"),
        address.get("country")
    ]
    filtered = [p for p in parts if p]
    return ", ".join(filtered) if filtered else None


def _safe_float(value: Any) -> Optional[float]:
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        cleaned = value.replace("$", "").replace(",", "").strip()
        try:
            return float(cleaned)
        except ValueError:
            return None
    return None


def _parse_cost_to_float(cost: str) -> float:
    """Parse cost strings like "$10-30" or "$20" to a representative float.
    Picks the midpoint for ranges, or numeric value if single.
    Fallback: 20.0
    """
    import re
    if not isinstance(cost, str):
        return float(cost or 20.0)
    nums = [float(x) for x in re.findall(r"\d+\.?\d*", cost)]
    if not nums:
        return 20.0
    if len(nums) == 1:
        return nums[0]
    return sum(nums) / len(nums)


async def _fetch_place_image(name: str, destination: str) -> Optional[str]:
    """Fetch a representative image URL for a specific tourist place.

    Strategy (in order):
    1) Wikipedia image for the specific attraction
    2) Unsplash for the exact place name
    3) Pixabay for the exact place name
    4) Fallback to generic destination image
    """
    # Try Wikipedia first - search for the exact attraction
    place_query = name.strip()
    search_url = "https://en.wikipedia.org/w/api.php"
    headers = {"User-Agent": "itinerary-agent/1.0 (https://example.local)"}
    
    try:
        async with httpx.AsyncClient(timeout=10.0, headers=headers) as client:
            # Search for exact place name first
            resp = await client.get(search_url, params={
                "action": "query",
                "list": "search",
                "srsearch": place_query,
                "format": "json",
                "srlimit": 3,
                "utf8": 1
            })
            resp.raise_for_status()
            data = resp.json()
            hits = data.get("query", {}).get("search", [])
            
            # Try each result to find one with an image
            for hit in hits:
                title = hit.get("title")
                if not title:
                    continue
                    
                # Get page image thumbnail
                img_resp = await client.get(search_url, params={
                    "action": "query",
                    "titles": title,
                    "prop": "pageimages|pageterms",
                    "format": "json",
                    "piprop": "thumbnail",
                    "pithumbsize": 640
                })
                img_resp.raise_for_status()
                img_data = img_resp.json()
                pages = img_data.get("query", {}).get("pages", {})
                
                for _pid, page in pages.items():
                    thumb = page.get("thumbnail")
                    if thumb and thumb.get("source"):
                        logger.debug(f"Found Wikipedia image for {name}: {title}")
                        return thumb["source"]
    except Exception as exc:
        logger.debug(f"Wikipedia image search failed for {name}: {exc}")
    
    # Try Unsplash (free, no key required for basic usage)
    try:
        unsplash_query = f"{name} {destination}".replace(" ", "+")
        async with httpx.AsyncClient(timeout=8.0) as client:
            resp = await client.get(
                f"https://source.unsplash.com/featured/800x600/?{unsplash_query}",
                follow_redirects=True
            )
            if resp.status_code == 200 and resp.url:
                logger.debug(f"Found Unsplash image for {name}")
                return str(resp.url)
    except Exception as exc:
        logger.debug(f"Unsplash image search failed for {name}: {exc}")
    
    # Try Pixabay (requires API key but has free tier)
    # Note: This would need PIXABAY_API_KEY in settings
    # Skipping for now unless key is configured
    
    # Final fallback: generic destination image
    try:
        fallback_query = destination.replace(" ", "+")
        async with httpx.AsyncClient(timeout=8.0) as client:
            resp = await client.get(
                f"https://source.unsplash.com/featured/800x600/?{fallback_query}",
                follow_redirects=True
            )
            if resp.status_code == 200 and resp.url:
                logger.debug(f"Using fallback destination image for {name}")
                return str(resp.url)
    except Exception:
        pass
    
    return None

async def _fetch_place_wikipedia_info(place_name: str) -> Optional[Dict[str, Any]]:
    """Fetch Wikipedia summary/extract for a specific tourist place.
    Returns dict with title, extract, url if found, else None."""
    search_url = "https://en.wikipedia.org/w/api.php"
    headers = {"User-Agent": "itinerary-agent/1.0"}
    
    try:
        async with httpx.AsyncClient(timeout=8.0, headers=headers) as client:
            # Search for the exact place
            search_resp = await client.get(search_url, params={
                "action": "query",
                "list": "search",
                "srsearch": place_name,
                "format": "json",
                "srlimit": 1
            })
            search_resp.raise_for_status()
            search_data = search_resp.json()
            
            hits = search_data.get("query", {}).get("search", [])
            if not hits:
                return None
            
            title = hits[0].get("title")
            if not title:
                return None
            
            # Get extract (summary)
            extract_resp = await client.get(search_url, params={
                "action": "query",
                "prop": "extracts|info",
                "exintro": True,
                "explaintext": True,
                "titles": title,
                "format": "json",
                "inprop": "url"
            })
            extract_resp.raise_for_status()
            extract_data = extract_resp.json()
            
            pages = extract_data.get("query", {}).get("pages", {})
            for page_id, page_info in pages.items():
                if page_id == "-1":  # Page not found
                    continue
                    
                extract = page_info.get("extract", "")
                page_url = page_info.get("fullurl", f"https://en.wikipedia.org/wiki/{title.replace(' ', '_')}")
                
                # Limit extract to 2-3 sentences for activity description
                sentences = extract.split(". ")
                short_extract = ". ".join(sentences[:2]) + "." if len(sentences) >= 2 else extract
                
                return {
                    "title": title,
                    "extract": short_extract,
                    "full_extract": extract,
                    "url": page_url
                }
    except Exception as exc:
        logger.debug(f"Wikipedia info fetch failed for {place_name}: {exc}")
    
    return None

async def _geocode_place(name: str, destination: str) -> Optional[tuple]:
    """Geocode a place using Nominatim (OpenStreetMap) public API (no key).
    Returns (lat, lon) or None."""
    query = f"{name} {destination}".strip()
    url = "https://nominatim.openstreetmap.org/search"
    headers = {"User-Agent": "itinerary-agent/1.0"}
    try:
        async with httpx.AsyncClient(timeout=8.0, headers=headers) as client:
            resp = await client.get(url, params={"q": query, "format": "json", "limit": 1})
            resp.raise_for_status()
            data = resp.json()
            if data:
                return float(data[0]["lat"]), float(data[0]["lon"])
    except Exception:
        return None
    return None

async def _fetch_activity_weather(lat: float, lon: float, date: Optional[str] = None) -> Optional[Dict[str, Any]]:
    """Fetch weather forecast for a specific location using OpenWeatherMap (with Open-Meteo fallback).
    Returns simplified weather data suitable for activity planning."""
    if not lat or not lon:
        return None
    
    # Try OpenWeatherMap first if configured
    if settings.WEATHER_API_KEY:
        try:
            OPENWEATHER_BASE = "https://api.openweathermap.org/data/2.5"
            async with httpx.AsyncClient(timeout=10) as client:
                # Fetch current weather
                current_resp = await client.get(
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
                
                # Fetch 5-day forecast
                forecast_resp = await client.get(
                    f"{OPENWEATHER_BASE}/forecast",
                    params={
                        "lat": lat,
                        "lon": lon,
                        "appid": settings.WEATHER_API_KEY,
                        "units": "metric"
                    }
                )
                forecast_resp.raise_for_status()
                forecast_data = forecast_resp.json()
                
                # If date specified, find matching forecast
                if date and forecast_data.get("list"):
                    daily_summary = {}
                    for item in forecast_data.get("list", []):
                        dt = item.get("dt")
                        if not dt:
                            continue
                        item_date = datetime.fromtimestamp(dt, tz=timezone.utc).strftime("%Y-%m-%d")
                        
                        if item_date == date:
                            if item_date not in daily_summary:
                                daily_summary[item_date] = {"temps": [], "humidity": [], "wind": [], "pop": [], "desc": []}
                            
                            main = item.get("main", {})
                            wind = item.get("wind", {})
                            weather_info = (item.get("weather") or [{}])[0]
                            
                            daily_summary[item_date]["temps"].append(main.get("temp"))
                            daily_summary[item_date]["humidity"].append(main.get("humidity"))
                            daily_summary[item_date]["wind"].append(wind.get("speed", 0) * 3.6)  # m/s to km/h
                            daily_summary[item_date]["pop"].append(item.get("pop", 0) * 100)
                            daily_summary[item_date]["desc"].append(weather_info.get("description", ""))
                    
                    if date in daily_summary:
                        day_data = daily_summary[date]
                        temps = [t for t in day_data["temps"] if t is not None]
                        humidity = [h for h in day_data["humidity"] if h is not None]
                        wind = day_data["wind"]
                        pop = day_data["pop"]
                        
                        from collections import Counter
                        descriptions = [d for d in day_data["desc"] if d]
                        common_desc = Counter(descriptions).most_common(1)[0][0] if descriptions else "Unknown"
                        
                        return {
                            "temperature_max_c": max(temps) if temps else None,
                            "temperature_min_c": min(temps) if temps else None,
                            "condition": common_desc.capitalize(),
                            "precipitation_chance": max(pop) if pop else None,
                            "humidity": sum(humidity) / len(humidity) if humidity else None,
                            "max_wind_kph": max(wind) if wind else None,
                            "source": "openweathermap"
                        }
                
                # Use current weather if no date or date not found
                main = current_data.get("main", {})
                wind = current_data.get("wind", {})
                weather_info = (current_data.get("weather") or [{}])[0]
                
                return {
                    "temperature_c": main.get("temp"),
                    "condition": weather_info.get("description", "Unknown").capitalize(),
                    "feels_like_c": main.get("feels_like"),
                    "humidity": main.get("humidity"),
                    "wind_kph": wind.get("speed", 0) * 3.6 if wind.get("speed") else None,
                    "source": "openweathermap"
                }
        except Exception as exc:
            logger.debug(f"OpenWeatherMap activity fetch failed: {exc}")
    
    # Fallback to Open-Meteo (free, no key)
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            resp = await client.get(
                "https://api.open-meteo.com/v1/forecast",
                params={
                    "latitude": lat,
                    "longitude": lon,
                    "current_weather": "true",
                    "daily": "temperature_2m_max,temperature_2m_min,precipitation_probability_max",
                    "timezone": "auto",
                    "forecast_days": 3
                }
            )
            resp.raise_for_status()
            data = resp.json()
            
            current = data.get("current_weather", {})
            return {
                "temperature_c": current.get("temperature"),
                "wind_kph": current.get("windspeed"),
                "weather_code": current.get("weathercode"),
                "source": "open-meteo"
            }
    except Exception as exc:
        logger.debug(f"Open-Meteo activity fetch failed: {exc}")
        return None

def _order_by_proximity(activities: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Order activities by a simple nearest-neighbor heuristic based on lat/lon.
    Activities lacking coordinates are appended at the end preserving original order."""
    coords = [a for a in activities if a.get('latitude') and a.get('longitude')]
    if len(coords) < 2:
        return activities  # Nothing to optimize
    # Start with first having coords; then greedy nearest selection.
    ordered = []
    remaining = coords.copy()
    current = remaining.pop(0)
    ordered.append(current)
    def dist(a,b):
        return math.hypot(a['latitude']-b['latitude'], a['longitude']-b['longitude'])
    while remaining:
        next_idx = min(range(len(remaining)), key=lambda i: dist(current, remaining[i]))
        current = remaining.pop(next_idx)
        ordered.append(current)
    # Add those without coords
    no_coords = [a for a in activities if not (a.get('latitude') and a.get('longitude'))]
    # Preserve their original relative order by extending
    ordered.extend(no_coords)
    return ordered

async def _generate_meal_suggestions(destination: str, idx: int) -> List[MealSuggestion]:
    """Create 3 meal suggestions (breakfast, lunch, dinner) using destination cuisine info.
    Pull a short extract via Wikipedia for '<destination> cuisine' and derive popular dishes.
    Fallback to generic items if not found."""
    query = f"{destination} cuisine".strip()
    headers = {"User-Agent": "itinerary-agent/1.0"}
    search_url = "https://en.wikipedia.org/w/api.php"
    dishes: List[str] = []
    extract_text: Optional[str] = None
    try:
        async with httpx.AsyncClient(timeout=10.0, headers=headers) as client:
            # Search page
            resp = await client.get(search_url, params={
                "action": "query","list": "search","srsearch": query,
                "format": "json","srlimit": 1,"utf8": 1
            })
            resp.raise_for_status()
            hits = resp.json().get("query", {}).get("search", [])
            if hits:
                title = hits[0].get("title")
                # Get page extract
                ext_resp = await client.get(search_url, params={
                    "action": "query","prop": "extracts","explaintext": 1,
                    "titles": title,"format": "json","exintro": 1
                })
                ext_resp.raise_for_status()
                pages = ext_resp.json().get("query", {}).get("pages", {})
                for _pid, page in pages.items():
                    extract_text = page.get("extract")
                    break
    except Exception:
        extract_text = None

    if extract_text:
        # Naive dish extraction: take capitalized words followed by optional word (e.g., 'Coq au Vin')
        import re
        candidates = re.findall(r'\b([A-Z][a-z]+(?:\s[a-z]+)?(?:\s[A-Z][a-z]+)?)\b', extract_text)
        # Filter by length and uniqueness
        for c in candidates:
            c_clean = c.strip()
            if 3 <= len(c_clean) <= 30 and ' ' in c_clean:
                if c_clean.lower() not in {d.lower() for d in dishes}:
                    dishes.append(c_clean)
            if len(dishes) >= 6:
                break
    if not dishes:
        dishes = ["Local pastry", "Traditional stew", "Regional specialty"]

    # Select three representative items
    breakfast = dishes[0] if dishes else "Local breakfast item"
    lunch = dishes[1] if len(dishes) > 1 else "Hearty local lunch"
    dinner = dishes[2] if len(dishes) > 2 else "Signature dinner dish"

    def build(name: str, meal_type: str) -> MealSuggestion:
        return MealSuggestion(
            name=name,
            type=meal_type,
            description=f"Enjoy {name}, a local {meal_type} option reflecting {destination}'s cuisine.",
            local_origin=destination,
            image_url=None  # Could extend with image fetch for dish
        )

    return [
        build(breakfast, "breakfast"),
        build(lunch, "lunch"),
        build(dinner, "dinner")
    ]

def create_fallback_itinerary(req: ItineraryRequest) -> Dict[str, Any]:
    """Create a fallback itinerary if the agent fails"""
    return {
        "destination": req.destination,
        "duration_days": req.days,
        "travel_style": req.travel_style or "moderate",
        "budget_per_day": 80.0,
        "total_estimated_cost": 80.0 * req.days,
        "group_size": req.group_size or 1,
        "daily_plans": [
            {
                "day": i + 1,
                "theme": f"Day {i + 1} Exploration",
                "activities": [
                    {"name": "Main Attraction", "category": "must_see", "priority": 5},
                    {"name": "Cultural Site", "category": "cultural", "priority": 4},
                    {"name": "Local Experience", "category": "food", "priority": 3}
                ],
                "meals": ["Local restaurant", "Street food", "Fine dining"],
                "transportation": "Walking/Public transport",
                "estimated_cost": 80.0,
                "tips": [f"Enjoy exploring {req.destination} on day {i + 1}"]
            }
            for i in range(req.days)
        ],
        "general_tips": ["Stay hydrated", "Keep important documents safe", "Learn basic local phrases"],
        "packing_suggestions": ["Comfortable walking shoes", "Weather-appropriate clothing", "Camera"]
    }


