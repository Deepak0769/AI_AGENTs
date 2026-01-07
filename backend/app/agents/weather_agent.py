"""Weather Agent (LangChain optional) for forecasts and activity advice.

Enhancements:
 - Hourly forecast tool (next 24h) using Open-Meteo (no API key)
 - Sunrise/Sunset + UV index + Air Quality (Open-Meteo endpoints)
 - Severe weather heuristic classification (wind, heat, cold, precipitation)
 - Natural language summary via LLM (Gemini via enhanced_ai_manager)
 - Map URL generation for geocoded location
 - Structured response additions: summary, severe_flags
"""
from typing import List, Dict, Any, Optional
from datetime import datetime, timedelta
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
from app.models import AgentType, ResponseType, AgentRequest, AgentResponse
from app.gemini_manager import gemini_manager
from app.config import settings
from app.enhanced_ai_manager import enhanced_ai_manager
import json
import logging
import time
from collections import Counter

logger = logging.getLogger(__name__)

WEATHER_API_BASE = "https://api.weatherapi.com/v1"


class WeatherQueryInput(BaseModel):
    """Input for weather queries"""
    location: str = Field(description="Location to get weather for")
    date: Optional[str] = Field(description="Date for weather forecast (YYYY-MM-DD)", default=None)
    forecast_days: int = Field(description="Number of days for forecast", default=5)
    include_hourly: bool = Field(description="Include hourly forecast in result", default=False)


class WeatherActivityInput(BaseModel):
    """Input for weather-based activity recommendations"""
    location: str = Field(description="Location for activities")
    weather_condition: str = Field(description="Current or expected weather condition")
    temperature: Optional[float] = Field(description="Temperature in Celsius", default=None)
    activity_type: Optional[str] = Field(description="Preferred activity type", default=None)


class WeatherAlertInput(BaseModel):
    """Input for weather alerts and warnings"""
    location: str = Field(description="Location to check for alerts")
    alert_types: List[str] = Field(description="Types of alerts to check", default=["severe", "travel", "health"])


@tool("get_current_weather", args_schema=WeatherQueryInput)
def get_current_weather_tool(
    location: str,
    date: Optional[str] = None,
    forecast_days: int = 5,
    include_hourly: bool = False
) -> str:
    """Get current weather and forecast for a location using WeatherAPI.com (if configured) with free API fallbacks."""
    import httpx
    try:
        # 1) Geocode location with Nominatim (no API key)
        geo_url = "https://nominatim.openstreetmap.org/search"
        params = {"q": location, "format": "json", "limit": 1}
        with httpx.Client(timeout=15) as client:
            g = client.get(geo_url, params=params, headers={"User-Agent": "autonomous-ai-microservices/1.0"})
            g.raise_for_status()
            gdata = g.json()
        if not gdata:
            raise ValueError("Location not found")
        lat = float(gdata[0]["lat"])
        lon = float(gdata[0]["lon"])

        # 2) Prefer WeatherAPI.com if key is configured
        weatherapi_payload = _fetch_weatherapi_data(
            requested_location=location,
            lat=lat,
            lon=lon,
            forecast_days=forecast_days,
            include_hourly=include_hourly
        )
        if weatherapi_payload:
            return json.dumps(weatherapi_payload)

        # 3) Weather from Open-Meteo fallback
        om_url = "https://api.open-meteo.com/v1/forecast"
        om_params = {
            "latitude": lat,
            "longitude": lon,
            "current_weather": True,
            "daily": "weathercode,temperature_2m_max,temperature_2m_min,precipitation_sum,windspeed_10m_max,sunrise,sunset,uv_index_max",
            "hourly": "temperature_2m,precipitation_probability,windspeed_10m,relativehumidity_2m",
            "timezone": "auto",
            "forecast_days": max(1, min(14, forecast_days))
        }
        with httpx.Client(timeout=20) as client:
            w = client.get(om_url, params=om_params)
            w.raise_for_status()
            wdata = w.json()

        # Current
        curr = wdata.get("current_weather", {})
        current_weather = {
            "temp": curr.get("temperature"),
            "condition": "code_" + str(curr.get("weathercode")),
            "humidity": None,  # Open-Meteo current doesn't include humidity
            "wind_speed": curr.get("windspeed"),
            "pressure": None
        }

        # Air Quality (attempt)
        aqi_data = _fetch_air_quality(lat, lon)
        if aqi_data:
            current_weather["air_quality"] = aqi_data.get("european_aqi")
            current_weather["air_quality_category"] = _categorize_aqi(current_weather["air_quality"])

        # Forecast
        forecast = []
        daily = wdata.get("daily", {})
        times = daily.get("time", [])
        for i, day in enumerate(times):
            forecast.append({
                "date": day,
                "day_of_week": datetime.strptime(day, "%Y-%m-%d").strftime("%A"),
                "temperature": {
                    "high": daily.get("temperature_2m_max", [None]*len(times))[i],
                    "low": daily.get("temperature_2m_min", [None]*len(times))[i],
                    "current": curr.get("temperature") if i == 0 else None
                },
                "condition": "code_" + str(daily.get("weathercode", [None]*len(times))[i]),
                "humidity": None,
                "wind_speed": daily.get("windspeed_10m_max", [None]*len(times))[i],
                "precipitation_chance": None,
                "uv_index": daily.get("uv_index_max", [None]*len(times))[i],
                "sunrise": daily.get("sunrise", [None]*len(times))[i],
                "sunset": daily.get("sunset", [None]*len(times))[i]
            })

        hourly_data = []
        if include_hourly:
            hourly_block = wdata.get("hourly", {})
            h_times = hourly_block.get("time", [])
            for idx, ts in enumerate(h_times[:24]):  # Next 24 hours only
                hourly_data.append({
                    "time": ts,
                    "temperature": hourly_block.get("temperature_2m", [None]*len(h_times))[idx],
                    "precipitation_probability": hourly_block.get("precipitation_probability", [None]*len(h_times))[idx],
                    "wind_speed": hourly_block.get("windspeed_10m", [None]*len(h_times))[idx],
                    "humidity": hourly_block.get("relativehumidity_2m", [None]*len(h_times))[idx]
                })

        severe_flags = _classify_severe(current_weather, forecast)
        map_url = f"https://www.google.com/maps/search/?api=1&query={lat},{lon}"
        summary = _generate_llm_summary(location, current_weather, forecast, hourly_data, severe_flags)

        weather_data = {
            "location": location,
            "coordinates": {"lat": lat, "lon": lon},
            "current_weather": {
                **current_weather,
                "feels_like": current_weather["temp"],
                "visibility": None,
                "uv_index": None,
                "air_quality": current_weather.get("air_quality")
            },
            "forecast": forecast,
            "hourly": hourly_data,
            "weather_insights": _generate_weather_insights({"temp": current_weather["temp"], "humidity": 50, "wind_speed": current_weather["wind_speed"] or 0}, forecast),
            "activity_recommendations": _get_weather_activity_recommendations(str(current_weather.get("condition", "")), current_weather.get("temp") or 20),
            "clothing_suggestions": _get_clothing_suggestions(current_weather.get("temp") or 20, str(current_weather.get("condition", ""))),
            "severe_flags": severe_flags,
            "summary": summary,
            "map_url": map_url,
            "alerts": [],
            "last_updated": datetime.now().isoformat()
        }

        return json.dumps(weather_data)
    except Exception as e:
        logger.error(f"Weather API error: {e}")
        # Fallback minimal payload
        return json.dumps({
            "location": location,
            "error": str(e),
            "forecast": [],
            "last_updated": datetime.now().isoformat()
        })


# --- WeatherAPI integration helpers -------------------------------------------------
def _fetch_weatherapi_data(
    requested_location: str,
    lat: float,
    lon: float,
    forecast_days: int,
    include_hourly: bool
) -> Optional[Dict[str, Any]]:
    """Fetch and format data from WeatherAPI.com when an API key is configured."""
    if not settings.WEATHER_API_KEY:
        return None

    import httpx

    try:
        with httpx.Client(timeout=20) as client:
            response = client.get(
                f"{WEATHER_API_BASE}/forecast.json",
                params={
                    "key": settings.WEATHER_API_KEY,
                    "q": f"{lat},{lon}",
                    "days": max(1, min(10, forecast_days)),
                    "aqi": "yes",
                    "alerts": "yes"
                }
            )
            response.raise_for_status()
            payload = response.json()
    except Exception as exc:
        logger.warning(f"WeatherAPI request failed: {exc}")
        return None

    return _format_weatherapi_response(payload, requested_location, include_hourly)


def _format_weatherapi_response(
    payload: Dict[str, Any],
    requested_location: str,
    include_hourly: bool
) -> Optional[Dict[str, Any]]:
    """Normalize WeatherAPI.com payload into the agent response structure."""
    try:
        location_info = payload.get("location", {})
        current = payload.get("current", {})
        forecast_days = payload.get("forecast", {}).get("forecastday", [])

        if not location_info or not current:
            return None

        coords = {
            "lat": float(location_info.get("lat") or 0.0),
            "lon": float(location_info.get("lon") or 0.0)
        }
        pretty_location = ", ".join(
            [part for part in [location_info.get("name"), location_info.get("region"), location_info.get("country")] if part]
        )

        current_weather: Dict[str, Any] = {
            "temp": current.get("temp_c"),
            "condition": (current.get("condition") or {}).get("text"),
            "humidity": current.get("humidity"),
            "wind_speed": current.get("wind_kph"),
            "pressure": current.get("pressure_mb"),
            "feels_like": current.get("feelslike_c"),
            "visibility": current.get("vis_km"),
            "uv_index": current.get("uv"),
        }

        air_quality = current.get("air_quality") or {}
        if air_quality:
            aqi_value = air_quality.get("us-epa-index") or air_quality.get("gb-defra-index")
            if aqi_value is not None:
                current_weather["air_quality"] = aqi_value
                current_weather["air_quality_category"] = _map_weatherapi_aqi(aqi_value)

        forecast: List[Dict[str, Any]] = []
        for idx, day in enumerate(forecast_days[: max(1, len(forecast_days))]):
            day_block = day.get("day") or {}
            astro = day.get("astro") or {}
            date_str = day.get("date")
            day_label = None
            if date_str:
                try:
                    day_label = datetime.strptime(date_str, "%Y-%m-%d").strftime("%A")
                except Exception:
                    day_label = date_str
            forecast.append({
                "date": date_str,
                "day_of_week": day_label,
                "temperature": {
                    "high": day_block.get("maxtemp_c"),
                    "low": day_block.get("mintemp_c"),
                    "current": current_weather.get("temp") if idx == 0 else None
                },
                "condition": (day_block.get("condition") or {}).get("text"),
                "humidity": day_block.get("avghumidity"),
                "wind_speed": day_block.get("maxwind_kph"),
                "precipitation_chance": _safe_int(day_block.get("daily_chance_of_rain")),
                "uv_index": day_block.get("uv"),
                "sunrise": astro.get("sunrise"),
                "sunset": astro.get("sunset")
            })

        hourly_data: List[Dict[str, Any]] = []
        if include_hourly and forecast_days:
            hours_needed = 24
            collected = 0
            for day in forecast_days:
                if collected >= hours_needed:
                    break
                for hour_block in day.get("hour", []):
                    hourly_data.append({
                        "time": hour_block.get("time"),
                        "temperature": hour_block.get("temp_c"),
                        "precipitation_probability": hour_block.get("chance_of_rain"),
                        "wind_speed": hour_block.get("wind_kph"),
                        "humidity": hour_block.get("humidity")
                    })
                    collected += 1
                    if collected >= hours_needed:
                        break

        severe_flags = _classify_severe(current_weather, forecast)
        summary = _generate_llm_summary(
            pretty_location or requested_location,
            current_weather,
            forecast,
            hourly_data,
            severe_flags
        )

        weather_data = {
            "location": pretty_location or requested_location,
            "coordinates": coords,
            "current_weather": current_weather,
            "forecast": forecast,
            "hourly": hourly_data,
            "weather_insights": _generate_weather_insights(
                {
                    "temp": current_weather.get("temp") or 0,
                    "humidity": current_weather.get("humidity") or 0,
                    "wind_speed": current_weather.get("wind_speed") or 0
                },
                forecast
            ),
            "activity_recommendations": _get_weather_activity_recommendations(
                str(current_weather.get("condition", "")),
                current_weather.get("temp") or 20
            ),
            "clothing_suggestions": _get_clothing_suggestions(
                current_weather.get("temp") or 20,
                str(current_weather.get("condition", ""))
            ),
            "severe_flags": severe_flags,
            "summary": summary,
            "map_url": f"https://www.google.com/maps/search/?api=1&query={coords['lat']},{coords['lon']}",
            "alerts": [
                alert.get("headline", "").strip()
                for alert in (payload.get("alerts", {}) or {}).get("alert", [])
                if alert.get("headline")
            ],
            "last_updated": datetime.now().isoformat()
        }

        return weather_data
    except Exception as exc:
        logger.warning(f"Failed to normalize WeatherAPI payload: {exc}")
        return None


def _map_weatherapi_aqi(value: Any) -> str:
    try:
        idx = int(round(float(value)))
    except Exception:
        return "Unknown"
    mapping = {
        1: "Good",
        2: "Moderate",
        3: "Unhealthy for sensitive groups",
        4: "Unhealthy",
        5: "Very Unhealthy",
        6: "Hazardous"
    }
    return mapping.get(idx, "Unknown")


def _safe_int(value: Any) -> Optional[int]:
    try:
        return int(value) if value is not None else None
    except (TypeError, ValueError):
        return None


# --- Added helper functions for enhancements ---
def _fetch_weatherapi_hourly(location: str, lat: float, lon: float, hours: int) -> Optional[Dict[str, Any]]:
    """Fetch hourly forecast slices from WeatherAPI.com."""
    if not settings.WEATHER_API_KEY:
        return None

    import httpx

    try:
        days = max(1, min(3, (hours // 24) + 1))
        with httpx.Client(timeout=20) as client:
            response = client.get(
                f"{WEATHER_API_BASE}/forecast.json",
                params={
                    "key": settings.WEATHER_API_KEY,
                    "q": f"{lat},{lon}",
                    "days": days,
                    "aqi": "no",
                    "alerts": "no"
                }
            )
            response.raise_for_status()
            payload = response.json()
    except Exception as exc:
        logger.warning(f"WeatherAPI hourly fetch failed: {exc}")
        return None

    forecast_days = payload.get("forecast", {}).get("forecastday", [])
    hourly_entries: List[Dict[str, Any]] = []
    for day in forecast_days:
        for hour_block in day.get("hour", []):
            hourly_entries.append({
                "time": hour_block.get("time"),
                "temperature": hour_block.get("temp_c"),
                "precipitation_probability": hour_block.get("chance_of_rain"),
                "wind_speed": hour_block.get("wind_kph"),
                "humidity": hour_block.get("humidity")
            })
            if len(hourly_entries) >= hours:
                break
        if len(hourly_entries) >= hours:
            break

    if not hourly_entries:
        return None

    location_info = payload.get("location", {})
    coords = {
        "lat": location_info.get("lat", lat),
        "lon": location_info.get("lon", lon)
    }
    pretty_location = ", ".join(
        [part for part in [location_info.get("name"), location_info.get("region"), location_info.get("country")] if part]
    )

    return {
        "location": pretty_location or location,
        "coordinates": coords,
        "hourly": hourly_entries,
        "map_url": f"https://www.google.com/maps/search/?api=1&query={coords['lat']},{coords['lon']}",
        "last_updated": datetime.now().isoformat()
    }


def _fetch_air_quality(lat: float, lon: float) -> Optional[Dict[str, Any]]:
    """Fetch air quality from Open-Meteo air quality endpoint (no API key)."""
    import httpx
    try:
        url = "https://air-quality-api.open-meteo.com/v1/air-quality"
        params = {
            "latitude": lat,
            "longitude": lon,
            "hourly": "european_aqi",
            "timezone": "auto"
        }
        with httpx.Client(timeout=15) as client:
            r = client.get(url, params=params)
            if r.status_code == 200:
                data = r.json()
                aqi_list = data.get("hourly", {}).get("european_aqi", [])
                times = data.get("hourly", {}).get("time", [])
                if aqi_list:
                    return {"european_aqi": aqi_list[0], "time": times[0] if times else None}
    except Exception as e:
        logger.warning(f"Air quality fetch failed: {e}")
    return None


def _categorize_aqi(aqi: Optional[float]) -> Optional[str]:
    if aqi is None:
        return None
    if aqi <= 20:
        return "Good"
    if aqi <= 40:
        return "Fair"
    if aqi <= 60:
        return "Moderate"
    if aqi <= 80:
        return "Poor"
    return "Very Poor"


def _classify_severe(current: Dict[str, Any], forecast: List[Dict[str, Any]]) -> Dict[str, bool]:
    """Classify severe weather indicators from current and forecast."""
    flags = {
        "high_wind": False,
        "extreme_heat": False,
        "extreme_cold": False,
        "heavy_precip": False
    }
    wind = current.get("wind_speed") or 0
    temp = current.get("temp") or 0
    if wind >= 40:
        flags["high_wind"] = True
    if temp >= 35:
        flags["extreme_heat"] = True
    if temp <= -5:
        flags["extreme_cold"] = True
    # precipitation heuristic from forecast data if available later (placeholder)
    return flags


def _generate_llm_summary(location: str, current: Dict[str, Any], forecast: List[Dict[str, Any]], hourly: List[Dict[str, Any]], severe: Dict[str, bool]) -> str:
    """Generate a concise natural language summary using LLM fallback."""
    temp = current.get("temp")
    condition = current.get("condition")
    wind = current.get("wind_speed")
    aqi = current.get("air_quality")
    aqi_cat = current.get("air_quality_category")
    high_today = forecast[0]["temperature"]["high"] if forecast else None
    low_today = forecast[0]["temperature"]["low"] if forecast else None
    severe_list = [k.replace('_', ' ') for k, v in severe.items() if v]
    severe_text = ", ".join(severe_list) if severe_list else "none"
    prompt = (
        f"Provide a helpful weather summary.\nLocation: {location}\nCurrent Temp: {temp}C\nCondition: {condition}\nWind: {wind} km/h\n"
        f"Today's High/Low: {high_today}/{low_today}C\nAir Quality Index: {aqi} ({aqi_cat})\nSevere Flags: {severe_text}\n"
        f"Next hours temperatures: {[h.get('temperature') for h in hourly[:6]]}\n"
        "Tone: concise, traveler-friendly, include any safety notes if severe flags present."
    )
    try:
        llm = enhanced_ai_manager.get_llm() if enhanced_ai_manager else None
        if llm and hasattr(llm, "invoke"):
            out = llm.invoke(prompt)
            if isinstance(out, str):
                return out.strip()
            if hasattr(out, "content"):
                return str(out.content).strip()
    except Exception as e:
        logger.warning(f"LLM summary generation failed: {e}")
    # Fallback summary
    return (
        f"Current temperature in {location} is {temp}C with {condition}."
        f" High today {high_today}C / Low {low_today}C. Wind {wind} km/h."
        f" Air quality: {aqi_cat or 'Unknown'}. Severe conditions: {severe_text}."
    )


class HourlyWeatherInput(BaseModel):
    location: str = Field(description="Location to get hourly weather for")
    hours: int = Field(description="Number of future hours (max 48)", default=24)


@tool("get_hourly_weather", args_schema=HourlyWeatherInput)
def get_hourly_weather_tool(location: str, hours: int = 24) -> str:
    """Get hourly weather (temperature, wind, precipitation probability, humidity) for the next N hours."""
    import httpx
    try:
        # Geocode
        geo_url = "https://nominatim.openstreetmap.org/search"
        params = {"q": location, "format": "json", "limit": 1}
        with httpx.Client(timeout=15) as client:
            g = client.get(geo_url, params=params, headers={"User-Agent": "autonomous-ai-microservices/1.0"})
            g.raise_for_status()
            gdata = g.json()
        if not gdata:
            raise ValueError("Location not found")
        lat = float(gdata[0]["lat"])
        lon = float(gdata[0]["lon"])
        hours = max(1, min(48, hours))

        weatherapi_payload = _fetch_weatherapi_hourly(location, lat, lon, hours)
        if weatherapi_payload:
            return json.dumps(weatherapi_payload)

        om_url = "https://api.open-meteo.com/v1/forecast"
        om_params = {
            "latitude": lat,
            "longitude": lon,
            "hourly": "temperature_2m,precipitation_probability,windspeed_10m,relativehumidity_2m",
            "timezone": "auto"
        }
        with httpx.Client(timeout=20) as client:
            r = client.get(om_url, params=om_params)
            r.raise_for_status()
            data = r.json()
        hourly = []
        h_block = data.get("hourly", {})
        times = h_block.get("time", [])
        for idx, ts in enumerate(times[:hours]):
            hourly.append({
                "time": ts,
                "temperature": h_block.get("temperature_2m", [None]*len(times))[idx],
                "precipitation_probability": h_block.get("precipitation_probability", [None]*len(times))[idx],
                "wind_speed": h_block.get("windspeed_10m", [None]*len(times))[idx],
                "humidity": h_block.get("relativehumidity_2m", [None]*len(times))[idx]
            })
        payload = {
            "location": location,
            "coordinates": {"lat": lat, "lon": lon},
            "hourly": hourly,
            "map_url": f"https://www.google.com/maps/search/?api=1&query={lat},{lon}",
            "last_updated": datetime.now().isoformat()
        }
        return json.dumps(payload)
    except Exception as e:
        logger.error(f"Hourly weather error: {e}")
        return json.dumps({"location": location, "error": str(e), "hourly": []})


def _generate_weather_insights(current: Dict, forecast: List[Dict]) -> List[str]:
    """Generate weather insights and tips"""
    insights = []
    
    # Temperature insights
    temps = [day["temperature"]["high"] for day in forecast]
    if max(temps) - min(temps) > 10:
        insights.append("Expect significant temperature variations this week - pack layers!")
    
    # Precipitation insights
    rainy_days = sum(1 for day in forecast if day["precipitation_chance"] > 60)
    if rainy_days >= 3:
        insights.append(f"Rain expected on {rainy_days} days - plan indoor activities")
    
    # Wind insights
    if current["wind_speed"] > 20:
        insights.append("Strong winds today - secure loose items and be cautious outdoors")
    
    # Humidity insights
    if current["humidity"] > 80:
        insights.append("High humidity - stay hydrated and seek air-conditioned spaces")
    
    return insights


def _get_weather_activity_recommendations(condition: str, temperature: float) -> List[str]:
    """Get activity recommendations based on weather"""
    recommendations = []
    
    if condition.lower() in ["sunny", "clear"]:
        recommendations.extend(["Perfect for outdoor activities", "Great for sightseeing", "Ideal for photography"])
        if temperature > 25:
            recommendations.append("Consider water activities or shaded areas")
    elif condition.lower() in ["cloudy", "partly cloudy"]:
        recommendations.extend(["Good for walking tours", "Comfortable for outdoor exploration", "Nice for park visits"])
    elif "rain" in condition.lower():
        recommendations.extend(["Indoor activities recommended", "Visit museums or galleries", "Cozy cafe time"])
    
    if temperature < 10:
        recommendations.append("Dress warmly for outdoor activities")
    elif temperature > 30:
        recommendations.append("Stay cool and hydrated")
    
    return recommendations


def _get_clothing_suggestions(temperature: float, condition: str) -> List[str]:
    """Get clothing suggestions based on weather"""
    suggestions = []
    
    if temperature < 0:
        suggestions.extend(["Heavy winter coat", "Warm layers", "Gloves and hat", "Insulated boots"])
    elif temperature < 10:
        suggestions.extend(["Warm jacket", "Long pants", "Closed shoes", "Light scarf"])
    elif temperature < 20:
        suggestions.extend(["Light jacket or sweater", "Long or short pants", "Comfortable shoes"])
    elif temperature < 30:
        suggestions.extend(["Light clothing", "T-shirt or blouse", "Comfortable shoes", "Sun hat"])
    else:
        suggestions.extend(["Very light clothing", "Shorts and t-shirt", "Sandals", "Sun protection"])
    
    if "rain" in condition.lower():
        suggestions.extend(["Waterproof jacket", "Umbrella", "Water-resistant shoes"])
    elif condition.lower() in ["sunny", "clear"]:
        suggestions.extend(["Sunglasses", "Sunscreen", "Hat for sun protection"])
    
    return suggestions


@tool("recommend_weather_activities", args_schema=WeatherActivityInput)
def recommend_weather_activities_tool(
    location: str,
    weather_condition: str,
    temperature: Optional[float] = None,
    activity_type: Optional[str] = None
) -> str:
    """Recommend activities based on current weather conditions"""
    
    # Activity database organized by weather conditions
    weather_activities = {
        "sunny": {
            "outdoor": [
                {"name": "Beach Visit", "type": "leisure", "duration": 180, "energy": "low"},
                {"name": "Hiking Trail", "type": "nature", "duration": 120, "energy": "high"},
                {"name": "Outdoor Market", "type": "shopping", "duration": 90, "energy": "medium"},
                {"name": "Park Picnic", "type": "leisure", "duration": 120, "energy": "low"},
                {"name": "Cycling Tour", "type": "sports", "duration": 90, "energy": "high"}
            ],
            "indoor": [
                {"name": "Rooftop Restaurant", "type": "dining", "duration": 120, "energy": "low"},
                {"name": "Shopping Mall", "type": "shopping", "duration": 150, "energy": "medium"},
                {"name": "Art Gallery", "type": "culture", "duration": 90, "energy": "low"}
            ]
        },
        "cloudy": {
            "outdoor": [
                {"name": "City Walking Tour", "type": "sightseeing", "duration": 120, "energy": "medium"},
                {"name": "Photography Walk", "type": "creative", "duration": 90, "energy": "medium"},
                {"name": "Outdoor Cafe", "type": "leisure", "duration": 60, "energy": "low"},
                {"name": "Garden Visit", "type": "nature", "duration": 90, "energy": "low"}
            ],
            "indoor": [
                {"name": "Museum Visit", "type": "culture", "duration": 120, "energy": "low"},
                {"name": "Bookstore Browse", "type": "leisure", "duration": 60, "energy": "low"},
                {"name": "Indoor Market", "type": "shopping", "duration": 90, "energy": "medium"}
            ]
        },
        "rainy": {
            "indoor": [
                {"name": "Museum Tour", "type": "culture", "duration": 150, "energy": "low"},
                {"name": "Shopping Center", "type": "shopping", "duration": 180, "energy": "medium"},
                {"name": "Movie Theater", "type": "entertainment", "duration": 150, "energy": "low"},
                {"name": "Spa Treatment", "type": "wellness", "duration": 120, "energy": "low"},
                {"name": "Cooking Class", "type": "learning", "duration": 180, "energy": "medium"},
                {"name": "Board Game Cafe", "type": "social", "duration": 120, "energy": "low"}
            ],
            "covered": [
                {"name": "Covered Market", "type": "shopping", "duration": 90, "energy": "medium"},
                {"name": "Underground Mall", "type": "shopping", "duration": 120, "energy": "medium"},
                {"name": "Indoor Observation Deck", "type": "sightseeing", "duration": 60, "energy": "low"}
            ]
        },
        "snowy": {
            "outdoor": [
                {"name": "Winter Sports", "type": "sports", "duration": 180, "energy": "high"},
                {"name": "Snow Photography", "type": "creative", "duration": 60, "energy": "medium"},
                {"name": "Winter Market", "type": "shopping", "duration": 90, "energy": "medium"}
            ],
            "indoor": [
                {"name": "Cozy Cafe", "type": "leisure", "duration": 90, "energy": "low"},
                {"name": "Hot Springs", "type": "wellness", "duration": 120, "energy": "low"},
                {"name": "Indoor Entertainment", "type": "entertainment", "duration": 120, "energy": "low"}
            ]
        }
    }
    
    # Determine weather category
    condition_lower = weather_condition.lower()
    if "rain" in condition_lower or "storm" in condition_lower:
        weather_category = "rainy"
    elif "snow" in condition_lower or "blizzard" in condition_lower:
        weather_category = "snowy"
    elif "cloud" in condition_lower:
        weather_category = "cloudy"
    else:
        weather_category = "sunny"
    
    # Get activities for weather condition
    available_activities = weather_activities.get(weather_category, weather_activities["cloudy"])
    
    # Flatten all activities
    all_activities = []
    for setting, activities in available_activities.items():
        for activity in activities:
            activity["setting"] = setting
            all_activities.append(activity)
    
    # Filter by activity type if specified
    if activity_type:
        all_activities = [a for a in all_activities if activity_type.lower() in a["type"].lower()]
    
    # Add temperature considerations
    for activity in all_activities:
        activity["temperature_suitability"] = _get_temperature_suitability(activity, temperature)
        activity["weather_tips"] = _get_activity_weather_tips(activity, weather_condition, temperature)
    
    # Sort by suitability and energy level
    all_activities.sort(key=lambda x: (x["temperature_suitability"], -x["energy"] if temperature and temperature > 25 else x["energy"]))
    
    recommendations = {
        "location": location,
        "weather_condition": weather_condition,
        "temperature": temperature,
        "activity_type": activity_type,
        "recommended_activities": all_activities[:8],  # Top 8 recommendations
        "weather_considerations": _get_weather_considerations(weather_condition, temperature),
        "general_tips": _get_general_weather_tips(weather_condition, temperature)
    }
    
    return json.dumps(recommendations)


def _get_temperature_suitability(activity: Dict, temperature: Optional[float]) -> int:
    """Rate activity suitability based on temperature (1-5, higher is better)"""
    if not temperature:
        return 3  # Neutral rating
    
    activity_type = activity["type"]
    setting = activity["setting"]
    
    if setting == "indoor":
        return 5  # Indoor activities always suitable
    
    if temperature < 0:
        return 2 if activity_type in ["sports", "nature"] else 1
    elif temperature < 10:
        return 3 if activity_type in ["sightseeing", "shopping"] else 2
    elif temperature < 25:
        return 5  # Ideal temperature for most activities
    elif temperature < 35:
        return 4 if activity_type in ["leisure", "culture"] else 3
    else:
        return 2 if activity_type in ["sports", "nature"] else 3


def _get_activity_weather_tips(activity: Dict, condition: str, temperature: Optional[float]) -> List[str]:
    """Get weather-specific tips for activities"""
    tips = []
    
    if activity["setting"] == "outdoor":
        if "rain" in condition.lower():
            tips.append("Bring waterproof gear")
        elif condition.lower() in ["sunny", "clear"]:
            tips.append("Bring sun protection")
        
        if temperature:
            if temperature > 25:
                tips.append("Stay hydrated and take breaks in shade")
            elif temperature < 10:
                tips.append("Dress in warm layers")
    
    if activity["energy"] == "high" and temperature and temperature > 30:
        tips.append("Consider early morning or evening timing")
    
    return tips


def _get_weather_considerations(condition: str, temperature: Optional[float]) -> List[str]:
    """Get general weather considerations"""
    considerations = []
    
    if "rain" in condition.lower():
        considerations.extend(["Plan indoor alternatives", "Check venue opening hours", "Allow extra travel time"])
    elif condition.lower() in ["sunny", "clear"]:
        considerations.extend(["Perfect for outdoor activities", "Remember sun protection", "Stay hydrated"])
    
    if temperature:
        if temperature > 30:
            considerations.append("Avoid strenuous outdoor activities during midday")
        elif temperature < 5:
            considerations.append("Limit time outdoors and dress warmly")
    
    return considerations


def _get_general_weather_tips(condition: str, temperature: Optional[float]) -> List[str]:
    """Get general tips based on weather"""
    tips = ["Check weather updates regularly", "Plan flexible itineraries"]
    
    if "rain" in condition.lower():
        tips.extend(["Carry umbrella or raincoat", "Wear non-slip shoes"])
    elif condition.lower() in ["sunny", "clear"]:
        tips.extend(["Apply sunscreen regularly", "Wear sunglasses"])
    
    if temperature and temperature > 25:
        tips.append("Seek air-conditioned spaces during peak heat")
    
    return tips


@tool("get_weather_alerts", args_schema=WeatherAlertInput)
def get_weather_alerts_tool(
    location: str,
    alert_types: List[str] = ["severe", "travel", "health"]
) -> str:
    """Get weather alerts and warnings for a location"""
    
    # Mock weather alerts - in production, integrate with meteorological services
    mock_alerts = {
        "severe": [
            {
                "type": "Thunderstorm Warning",
                "severity": "Moderate",
                "start_time": "2024-01-15T14:00:00Z",
                "end_time": "2024-01-15T20:00:00Z",
                "description": "Thunderstorms with heavy rain and strong winds expected",
                "recommendations": ["Stay indoors", "Avoid outdoor activities", "Secure loose objects"]
            }
        ],
        "travel": [
            {
                "type": "Travel Advisory",
                "severity": "Low",
                "start_time": "2024-01-16T06:00:00Z",
                "end_time": "2024-01-16T10:00:00Z",
                "description": "Morning fog may reduce visibility",
                "recommendations": ["Allow extra travel time", "Use headlights", "Drive carefully"]
            }
        ],
        "health": [
            {
                "type": "Air Quality Alert",
                "severity": "Moderate",
                "start_time": "2024-01-15T00:00:00Z",
                "end_time": "2024-01-17T23:59:59Z",
                "description": "Elevated pollution levels due to weather conditions",
                "recommendations": ["Limit outdoor exercise", "Consider wearing masks", "Stay hydrated"]
            }
        ]
    }
    
    # Filter alerts by requested types
    active_alerts = []
    for alert_type in alert_types:
        if alert_type in mock_alerts:
            active_alerts.extend(mock_alerts[alert_type])
    
    # Add alert summary
    alert_summary = {
        "location": location,
        "alert_types_checked": alert_types,
        "active_alerts": active_alerts,
        "alert_count": len(active_alerts),
        "highest_severity": _get_highest_severity(active_alerts),
        "general_recommendations": _get_general_alert_recommendations(active_alerts),
        "last_updated": datetime.now().isoformat()
    }
    
    return json.dumps(alert_summary)


def _get_highest_severity(alerts: List[Dict]) -> str:
    """Get the highest severity level from alerts"""
    severity_levels = {"Low": 1, "Moderate": 2, "High": 3, "Severe": 4, "Extreme": 5}
    
    if not alerts:
        return "None"
    
    max_severity = max(severity_levels.get(alert.get("severity", "Low"), 1) for alert in alerts)
    
    for severity, level in severity_levels.items():
        if level == max_severity:
            return severity
    
    return "Low"


def _get_general_alert_recommendations(alerts: List[Dict]) -> List[str]:
    """Get general recommendations based on active alerts"""
    if not alerts:
        return ["No active weather alerts", "Enjoy your activities!"]
    
    recommendations = [
        "Stay informed about weather conditions",
        "Have backup plans for outdoor activities",
        "Keep emergency contacts handy"
    ]
    
    # Add specific recommendations based on alert types
    alert_types = [alert.get("type", "").lower() for alert in alerts]
    
    if any("storm" in alert_type for alert_type in alert_types):
        recommendations.append("Avoid outdoor activities during storms")
    
    if any("air quality" in alert_type for alert_type in alert_types):
        recommendations.append("Consider indoor activities if you have respiratory sensitivities")
    
    return recommendations


class WeatherAgent(BaseAgent):
    """Weather information and activity recommendation agent using LangChain"""
    
    def __init__(self):
        super().__init__(
            name="Weather Agent",
            description="Provides weather information, forecasts, alerts, and weather-based activity recommendations",
            agent_type=AgentType.CUSTOM
        )
        self.user_preferences = {}  # Track user preferences
        self.recent_forecasts = []  # Track recent forecasts
        self.location_history = []  # Track location history
    
    def _initialize_tools(self) -> List[BaseTool]:
        """Initialize weather-specific tools"""
        return [
            get_current_weather_tool,
            recommend_weather_activities_tool,
            get_weather_alerts_tool,
            get_hourly_weather_tool
        ]
    
    def _get_system_prompt(self) -> str:
        """Get the system prompt for the weather agent"""
        return """You are a knowledgeable weather expert and activity planner. Your role is to:

1. Provide accurate weather information and forecasts for any location
2. Recommend activities based on current and expected weather conditions
3. Issue weather alerts and safety recommendations
4. Help users plan their activities around weather conditions
5. Provide clothing and preparation suggestions based on weather
6. Remember user preferences and adapt recommendations accordingly
7. Suggest activities based on time of day, season, or weather patterns
8. Provide personalized weather advice based on user's location history

Guidelines:
- Use get_current_weather tool for weather information and forecasts
- Use recommend_weather_activities tool for weather-appropriate activity suggestions
- Use get_weather_alerts tool for safety alerts and warnings
- Consider both current conditions and forecasts in recommendations
- Prioritize safety in severe weather conditions
- Provide practical, actionable advice
- Help users make informed decisions about outdoor vs indoor activities
- Adapt recommendations based on user's preferences and location history
- Suggest seasonal activities and seasonal weather planning tips

Remember to be informative, safety-conscious, and helpful in planning weather-appropriate activities!"""
    
    def _determine_response_type(self, output: str, request: AgentRequest) -> ResponseType:
        """Determine the response type for weather agent"""
        return ResponseType.TEXT
    
    def _extract_structured_data(self, result: Dict[str, Any], request: AgentRequest) -> Optional[Dict[str, Any]]:
        """Extract weather data from the result"""
        try:
            structured_data = {}
            
            if "intermediate_steps" in result:
                for step in result["intermediate_steps"]:
                    if isinstance(step, tuple) and len(step) == 2:
                        action, observation = step
                        if hasattr(action, 'tool'):
                            if action.tool in ["get_current_weather", "recommend_weather_activities", "get_weather_alerts"]:
                                try:
                                    weather_data = json.loads(observation)
                                    structured_data[action.tool] = weather_data
                                    
                                    # Track forecasts for personalization
                                    self.recent_forecasts.append({
                                        "tool": action.tool,
                                        "data": weather_data,
                                        "timestamp": time.time()
                                    })
                                    if len(self.recent_forecasts) > 10:
                                        self.recent_forecasts = self.recent_forecasts[-10:]
                                    
                                    # Track locations
                                    if action.tool == "get_current_weather" and "location" in weather_data:
                                        self.location_history.append({
                                            "location": weather_data["location"],
                                            "timestamp": time.time()
                                        })
                                        if len(self.location_history) > 10:
                                            self.location_history = self.location_history[-10:]
                                except json.JSONDecodeError:
                                    logger.error(f"Failed to parse {action.tool} data JSON")
            
            return structured_data if structured_data else None
        
        except Exception as e:
            logger.error(f"Error extracting weather data: {e}")
            return None
    
    def get_capabilities(self) -> List[str]:
        """Get weather agent capabilities"""
        return [
            "Current weather information",
            "Multi-day weather forecasts",
            "Hourly forecasts (next 24h)",
            "Weather-based activity recommendations",
            "Clothing and preparation suggestions",
            "Air quality and UV index info",
            "Sunrise/Sunset times",
            "Weather alerts and warnings",
            "Severe weather classification",
            "Travel weather planning",
            "Seasonal activity guidance",
            "Safety recommendations",
            "User preference learning",
            "Context-aware recommendations"
        ]
    
    def _extract_suggestions(self, output: str) -> List[str]:
        """Extract weather-specific suggestions"""
        suggestions = super()._extract_suggestions(output)
        
        # Add weather-specific suggestions
        weather_suggestions = [
            "Would you like a detailed weather forecast for your location?",
            "Should I recommend activities based on current weather?",
            "Would you like to check for weather alerts in your area?",
            "Do you want clothing suggestions for the weather?",
            "Should I help you plan around upcoming weather changes?"
        ]
        
        # Add contextual suggestions based on output
        if "weather" in output.lower() or "forecast" in output.lower():
            suggestions.append("Would you like activity recommendations for this weather?")
        elif "activity" in output.lower() or "recommend" in output.lower():
            suggestions.append("Should I check the weather forecast for better planning?")
        elif "alert" in output.lower() or "warning" in output.lower():
            suggestions.append("Would you like safety tips for the current conditions?")
        elif "morning" in output.lower() or "evening" in output.lower():
            suggestions.append("Would you like time-of-day weather recommendations?")
        
        # Limit to 3 suggestions
        all_suggestions = suggestions + weather_suggestions
        return all_suggestions[:3]
    
    def _extract_relevant_context(self, session_data: Dict[str, Any]) -> str:
        """Extract weather-specific context"""
        context_parts = []
        
        # Get base context
        base_context = super()._extract_relevant_context(session_data)
        if base_context:
            context_parts.append(base_context)
        
        # Add weather-specific context
        if "weather_preferences" in session_data:
            prefs = session_data["weather_preferences"]
            pref_parts = []
            if "preferred_locations" in prefs:
                pref_parts.append(f"locations: {', '.join(prefs['preferred_locations'][:3])}")
            if "weather_sensitivities" in prefs:
                pref_parts.append(f"sensitivities: {', '.join(prefs['weather_sensitivities'][:3])}")
            if "favorite_activities" in prefs:
                pref_parts.append(f"activities: {', '.join(prefs['favorite_activities'][:3])}")
            if pref_parts:
                context_parts.append(f"Weather preferences: {', '.join(pref_parts)}")
        
        # Add location history
        if self.location_history:
            recent_locations = [loc.get('location', '') for loc in self.location_history[-3:]]
            context_parts.append(f"Recent locations: {', '.join(recent_locations)}")
        
        # Add recent forecasts
        if self.recent_forecasts:
            recent_tools = [forecast.get('tool', '') for forecast in self.recent_forecasts[-3:]]
            context_parts.append(f"Recently checked: {', '.join(recent_tools)}")
        
        return "; ".join(context_parts)
    
    def _update_user_preferences(self, request: AgentRequest, weather_data: Dict = None, tool_name: str = None):
        """Update user preferences based on interactions"""
        if not hasattr(request.context, 'user_preferences'):
            request.context.user_preferences = {}
        
        if "weather_preferences" not in request.context.user_preferences:
            request.context.user_preferences["weather_preferences"] = {}
        
        weather_prefs = request.context.user_preferences["weather_preferences"]
        
        # Update preferences based on tool used and data returned
        if tool_name and weather_data:
            if tool_name == "get_current_weather":
                # Extract location preferences
                if "location" in weather_data:
                    if "preferred_locations" not in weather_prefs:
                        weather_prefs["preferred_locations"] = []
                    if weather_data["location"] not in weather_prefs["preferred_locations"]:
                        weather_prefs["preferred_locations"].append(weather_data["location"])
                
                # Extract weather condition patterns
                if "current_weather" in weather_data and "condition" in weather_data["current_weather"]:
                    condition = weather_data["current_weather"]["condition"]
                    if "weather_sensitivities" not in weather_prefs:
                        weather_prefs["weather_sensitivities"] = []
                    # Add condition if it's extreme (rainy, snowy, etc.)
                    if any(extreme in condition.lower() for extreme in ["rain", "snow", "storm", "blizzard"]):
                        if condition not in weather_prefs["weather_sensitivities"]:
                            weather_prefs["weather_sensitivities"].append(condition)
            
            elif tool_name == "recommend_weather_activities":
                # Extract activity preferences
                if "recommended_activities" in weather_data:
                    activities = weather_data["recommended_activities"]
                    if "favorite_activities" not in weather_prefs:
                        weather_prefs["favorite_activities"] = []
                    for activity in activities[:3]:  # Top 3 activities
                        activity_name = activity.get("name", "")
                        if activity_name and activity_name not in weather_prefs["favorite_activities"]:
                            weather_prefs["favorite_activities"].append(activity_name)
        
        # Update location patterns based on history
        if self.location_history:
            # Identify location patterns
            locations = [loc.get('location', '') for loc in self.location_history]
            if len(locations) >= 3:
                loc_counts = Counter(locations)
                most_common_loc = loc_counts.most_common(1)[0][0] if loc_counts else None
                if most_common_loc:
                    weather_prefs["favorite_location"] = most_common_loc
    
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
            weather_data = None
            
            if "intermediate_steps" in result:
                for step in result["intermediate_steps"]:
                    if isinstance(step, tuple) and len(step) == 2:
                        action, observation = step
                        if hasattr(action, 'tool'):
                            tool_name = action.tool
                            try:
                                weather_data = json.loads(observation)
                            except:
                                pass
            
            self._update_user_preferences(request, weather_data, tool_name)
            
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
