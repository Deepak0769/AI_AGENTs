"""Fitness Agent (LangChain optional) for diet, restaurants, and fitness routes."""
from typing import List, Dict, Any, Optional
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
import json
import logging
import time
from collections import Counter
import httpx
import random
import re

WGER_API_BASE = "https://wger.de/api/v2"
WIKIPEDIA_SUMMARY_URL = "https://en.wikipedia.org/api/rest_v1/page/summary"

logger = logging.getLogger(__name__)


class DietPlanInput(BaseModel):
    """Input for diet plan generation"""
    goal: str = Field(description="Fitness goal: muscle_gain, weight_loss, maintenance")
    vegetarian: bool = Field(description="Vegetarian preference", default=True)
    budget_limit: Optional[float] = Field(description="Budget limit in local currency", default=None)
    allergies: List[str] = Field(description="Food allergies or restrictions", default=[])
    activity_level: str = Field(description="Activity level: sedentary, moderate, active", default="moderate")


class RestaurantSearchInput(BaseModel):
    """Input for restaurant recommendations"""
    location: str = Field(description="City or area to search")
    diet_type: Optional[str] = Field(description="Diet type: keto, vegan, low-carb, high-protein", default=None)
    cuisine_preference: Optional[str] = Field(description="Preferred cuisine type", default=None)
    budget_range: Optional[str] = Field(description="Budget range: low, medium, high", default="medium")


class FitnessRouteInput(BaseModel):
    """Input for fitness route recommendations"""
    location: str = Field(description="Starting location or area")
    activity_type: str = Field(description="Activity type: jogging, walking, cycling", default="jogging")
    distance_preference: str = Field(description="Distance preference: short, medium, long", default="medium")
    difficulty_level: str = Field(description="Difficulty level: easy, moderate, hard", default="moderate")


class WorkoutPlanInput(BaseModel):
    """Input model for structured workout plan generation"""
    goal: str = Field(description="Primary fitness goal: strength, endurance, fat_loss, mobility, general")
    focus_area: Optional[str] = Field(description="Optional focus area such as upper_body, lower_body, core, full_body", default=None)
    fitness_level: str = Field(description="Experience level: beginner, intermediate, advanced", default="beginner")
    available_time: int = Field(description="Session length in minutes", default=45, ge=15, le=120)
    equipment: Optional[str] = Field(description="Available equipment such as dumbbells, resistance bands, bodyweight", default=None)


MUSCLE_GROUP_KEYWORDS = {
    "upper_body": ["pectoralis major", "deltoid", "biceps brachii", "triceps brachii", "latissimus dorsi"],
    "lower_body": ["quadriceps femoris", "gluteus maximus", "hamstrings", "adductor", "soleus", "gastrocnemius"],
    "core": ["rectus abdominis", "obliquus externus abdominis", "obliquus internus abdominis"],
    "full_body": [],
    "mobility": [],
}

GOAL_TO_FOCUS = {
    "strength": "upper_body",
    "muscle_gain": "upper_body",
    "hypertrophy": "upper_body",
    "fat_loss": "full_body",
    "weight_loss": "full_body",
    "endurance": "lower_body",
    "mobility": "mobility",
    "general": "full_body",
}

LEVEL_TO_SESSIONS = {
    "beginner": 3,
    "intermediate": 4,
    "advanced": 5,
}


def _strip_html(text: Optional[str]) -> str:
    if not text:
        return ""
    clean = re.sub(r"<[^>]+>", "", text)
    clean = re.sub(r"\s+", " ", clean)
    return clean.strip()


def _safe_get(client: httpx.Client, url: str, **kwargs) -> Optional[Dict[str, Any]]:
    try:
        resp = client.get(url, **kwargs)
        resp.raise_for_status()
        return resp.json()
    except Exception as exc:  # pragma: no cover - network failure path
        logger.warning("HTTP request failed for %s: %s", url, exc)
        return None


def _fetch_muscle_catalog(client: httpx.Client) -> Dict[str, int]:
    """Fetch muscle catalog from wger and map English names to IDs."""
    muscles: Dict[str, int] = {}
    url = f"{WGER_API_BASE}/muscle/"
    params = {"language": 2, "limit": 200}
    while url:
        data = _safe_get(client, url, params=params if "?" not in url else None)
        if not data:
            break
        for item in data.get("results", []):
            name = item.get("name_en") or item.get("name")
            if name:
                muscles[name.lower()] = item.get("id")
        url = data.get("next")
        params = None
    return muscles


def _resolve_focus_area(goal: str, focus_area: Optional[str]) -> str:
    if focus_area:
        return focus_area.lower()
    return GOAL_TO_FOCUS.get(goal.lower(), "full_body")


def _select_muscle_ids(muscle_catalog: Dict[str, int], focus: str) -> List[int]:
    focus = focus or "full_body"
    if focus not in MUSCLE_GROUP_KEYWORDS or not MUSCLE_GROUP_KEYWORDS[focus]:
        # For full body or generic focus, return top few big muscle IDs
        big_muscles = ["pectoralis major", "latissimus dorsi", "quadriceps femoris", "gluteus maximus", "rectus abdominis"]
        return [muscle_catalog[m.lower()] for m in big_muscles if m.lower() in muscle_catalog]
    return [muscle_catalog[name.lower()] for name in MUSCLE_GROUP_KEYWORDS[focus] if name.lower() in muscle_catalog]


def _fetch_exercises(client: httpx.Client, muscle_ids: List[int], limit: int = 40) -> List[Dict[str, Any]]:
    """Fetch exercises from wger API filtered by muscle IDs."""
    exercises: List[Dict[str, Any]] = []
    url = f"{WGER_API_BASE}/exercise/"
    params: Dict[str, Any] = {"language": 2, "status": 2, "limit": 50}
    seen_ids = set()
    while url and len(exercises) < limit * 2:
        data = _safe_get(client, url, params=params if "?" not in url else None)
        if not data:
            break
        for item in data.get("results", []):
            exercise_id = item.get("id")
            if exercise_id in seen_ids:
                continue
            seen_ids.add(exercise_id)
            muscles = item.get("muscles", []) or []
            if muscle_ids:
                if not any(mid in muscle_ids for mid in muscles):
                    continue
            exercises.append({
                "id": exercise_id,
                "name": item.get("name"),
                "description": _strip_html(item.get("description")),
                "muscles": muscles,
                "equipment": item.get("equipment", []) or []
            })
        url = data.get("next")
        params = None
    return exercises[:limit]


def _fetch_equipment_map(client: httpx.Client) -> Dict[int, str]:
    equipment: Dict[int, str] = {}
    url = f"{WGER_API_BASE}/equipment/"
    params = {"limit": 200}
    while url:
        data = _safe_get(client, url, params=params if "?" not in url else None)
        if not data:
            break
        for item in data.get("results", []):
            name = item.get("name")
            if name:
                equipment[item.get("id")] = name
        url = data.get("next")
        params = None
    return equipment


def _fetch_wikipedia_summary(client: httpx.Client, topic: str) -> Optional[str]:
    if not topic:
        return None
    safe_topic = topic.replace(" ", "%20")
    url = f"{WIKIPEDIA_SUMMARY_URL}/{safe_topic}"
    data = _safe_get(client, url)
    if not data:
        return None
    return data.get("extract")


def _build_session_templates(
    exercises: List[Dict[str, Any]],
    sessions: int,
    available_time: int,
    focus: str,
    equipment_map: Dict[int, str],
    muscle_lookup: Dict[int, str]
) -> List[Dict[str, Any]]:
    if not exercises:
        return []
    random.shuffle(exercises)
    chunk_size = max(3, min(6, len(exercises) // max(sessions, 1) or 3))
    templates = []
    for idx in range(sessions):
        start = idx * chunk_size
        selected = exercises[start:start + chunk_size]
        if not selected:
            selected = random.sample(exercises, min(chunk_size, len(exercises)))
        template = {
            "day": idx + 1,
            "title": f"Session {idx + 1}: {focus.replace('_', ' ').title()} emphasis",
            "duration_minutes": available_time,
            "warmup": ["5 min light cardio", "Dynamic mobility drills"],
            "main_set": [],
            "cooldown": ["Stretch major muscles", "2 min breathing work"]
        }
        for ex in selected:
            muscles_named = [muscle_lookup.get(mid, f"muscle_{mid}") for mid in ex.get("muscles", [])]
            template["main_set"].append({
                "name": ex.get("name"),
                "summary": (ex.get("description") or "Technique details available via wger" )[:160],
                "suggested_sets": 3,
                "suggested_reps": 10,
                "equipment": [equipment_map.get(eid, "Bodyweight") for eid in ex.get("equipment", [])] or ["Bodyweight"],
                "primary_muscles": muscles_named or ["full body"],
            })
        templates.append(template)
    return templates


@tool("create_diet_plan", args_schema=DietPlanInput)
def create_diet_plan_tool(
    goal: str,
    vegetarian: bool = True,
    budget_limit: Optional[float] = None,
    allergies: List[str] = [],
    activity_level: str = "moderate"
) -> str:
    """Create a personalized diet plan based on fitness goals and preferences"""
    
    # Calorie targets based on goal and activity level
    calorie_targets = {
        "weight_loss": {"sedentary": 1500, "moderate": 1700, "active": 1900},
        "maintenance": {"sedentary": 1800, "moderate": 2000, "active": 2200},
        "muscle_gain": {"sedentary": 2200, "moderate": 2500, "active": 2800}
    }
    
    target_calories = calorie_targets.get(goal, calorie_targets["maintenance"])[activity_level]
    
    # Macro ratios based on goal
    macro_ratios = {
        "weight_loss": {"protein": 0.35, "carbs": 0.30, "fat": 0.35},
        "maintenance": {"protein": 0.25, "carbs": 0.45, "fat": 0.30},
        "muscle_gain": {"protein": 0.30, "carbs": 0.45, "fat": 0.25}
    }
    
    ratios = macro_ratios.get(goal, macro_ratios["maintenance"])
    
    # Calculate macro targets
    protein_calories = target_calories * ratios["protein"]
    carb_calories = target_calories * ratios["carbs"]
    fat_calories = target_calories * ratios["fat"]
    
    protein_grams = protein_calories / 4  # 4 calories per gram
    carb_grams = carb_calories / 4
    fat_grams = fat_calories / 9  # 9 calories per gram
    
    # Sample meals based on preferences
    meal_database = {
        "vegetarian": {
            "breakfast": [
                {"name": "Oats with Greek Yogurt & Berries", "calories": 350, "protein": 20, "carbs": 45, "fat": 8, "cost": 60},
                {"name": "Quinoa Porridge with Nuts", "calories": 400, "protein": 15, "carbs": 55, "fat": 12, "cost": 80},
                {"name": "Smoothie Bowl with Protein Powder", "calories": 320, "protein": 25, "carbs": 35, "fat": 10, "cost": 100}
            ],
            "lunch": [
                {"name": "Paneer Tikka with Brown Rice", "calories": 500, "protein": 25, "carbs": 60, "fat": 15, "cost": 150},
                {"name": "Chickpea Curry with Quinoa", "calories": 450, "protein": 20, "carbs": 65, "fat": 12, "cost": 120},
                {"name": "Tofu Stir Fry with Vegetables", "calories": 400, "protein": 22, "carbs": 40, "fat": 18, "cost": 140}
            ],
            "dinner": [
                {"name": "Dal with Roti and Salad", "calories": 380, "protein": 18, "carbs": 50, "fat": 10, "cost": 80},
                {"name": "Vegetable Khichdi with Curd", "calories": 350, "protein": 15, "carbs": 55, "fat": 8, "cost": 70},
                {"name": "Grilled Paneer with Vegetables", "calories": 420, "protein": 24, "carbs": 25, "fat": 22, "cost": 160}
            ],
            "snacks": [
                {"name": "Mixed Nuts and Seeds", "calories": 200, "protein": 8, "carbs": 10, "fat": 16, "cost": 50},
                {"name": "Greek Yogurt with Honey", "calories": 150, "protein": 12, "carbs": 18, "fat": 3, "cost": 40},
                {"name": "Protein Smoothie", "calories": 180, "protein": 20, "carbs": 15, "fat": 5, "cost": 80}
            ]
        },
        "non_vegetarian": {
            "breakfast": [
                {"name": "Scrambled Eggs with Toast", "calories": 380, "protein": 25, "carbs": 30, "fat": 18, "cost": 70},
                {"name": "Chicken Sausage with Oats", "calories": 420, "protein": 28, "carbs": 35, "fat": 20, "cost": 120},
                {"name": "Protein Pancakes with Berries", "calories": 350, "protein": 22, "carbs": 40, "fat": 12, "cost": 90}
            ],
            "lunch": [
                {"name": "Grilled Chicken with Rice", "calories": 550, "protein": 40, "carbs": 50, "fat": 18, "cost": 180},
                {"name": "Fish Curry with Brown Rice", "calories": 500, "protein": 35, "carbs": 45, "fat": 20, "cost": 200},
                {"name": "Chicken Salad Bowl", "calories": 450, "protein": 38, "carbs": 25, "fat": 22, "cost": 160}
            ],
            "dinner": [
                {"name": "Grilled Fish with Vegetables", "calories": 400, "protein": 32, "carbs": 20, "fat": 20, "cost": 220},
                {"name": "Chicken Soup with Bread", "calories": 350, "protein": 28, "carbs": 30, "fat": 12, "cost": 140},
                {"name": "Lean Beef with Sweet Potato", "calories": 480, "protein": 35, "carbs": 35, "fat": 18, "cost": 250}
            ],
            "snacks": [
                {"name": "Boiled Eggs", "calories": 140, "protein": 12, "carbs": 2, "fat": 10, "cost": 30},
                {"name": "Chicken Jerky", "calories": 120, "protein": 20, "carbs": 3, "fat": 3, "cost": 80},
                {"name": "Tuna Salad", "calories": 180, "protein": 25, "carbs": 5, "fat": 8, "cost": 100}
            ]
        }
    }
    
    # Select meals based on preferences
    meal_type = "vegetarian" if vegetarian else "non_vegetarian"
    meals = meal_database[meal_type]
    
    # Create daily meal plan
    selected_meals = []
    total_calories = 0
    total_cost = 0
    
    # Select one from each category
    for category in ["breakfast", "lunch", "dinner", "snacks"]:
        available_meals = meals[category]
        
        # Filter by allergies
        if allergies:
            available_meals = [
                meal for meal in available_meals 
                if not any(allergy.lower() in meal["name"].lower() for allergy in allergies)
            ]
        
        # Filter by budget if specified
        if budget_limit:
            available_meals = [meal for meal in available_meals if meal["cost"] <= budget_limit * 0.3]  # 30% of budget per meal
        
        if available_meals:
            # Select the meal that best fits the remaining calorie needs
            remaining_calories = target_calories - total_calories
            best_meal = min(available_meals, key=lambda x: abs(x["calories"] - remaining_calories / (4 - len(selected_meals))))
            selected_meals.append({**best_meal, "meal_type": category})
            total_calories += best_meal["calories"]
            total_cost += best_meal["cost"]
    
    # Calculate actual macros
    total_protein = sum(meal["protein"] for meal in selected_meals)
    total_carbs = sum(meal["carbs"] for meal in selected_meals)
    total_fat = sum(meal["fat"] for meal in selected_meals)
    
    diet_plan = {
        "goal": goal,
        "target_calories": target_calories,
        "actual_calories": total_calories,
        "vegetarian": vegetarian,
        "activity_level": activity_level,
        "macros": {
            "protein": {"target": round(protein_grams), "actual": round(total_protein)},
            "carbs": {"target": round(carb_grams), "actual": round(total_carbs)},
            "fat": {"target": round(fat_grams), "actual": round(total_fat)}
        },
        "daily_cost": total_cost,
        "meals": selected_meals,
        "tips": [
            f"Aim for {target_calories} calories daily to achieve your {goal} goal",
            "Drink at least 8-10 glasses of water throughout the day",
            "Include a variety of colorful vegetables in your meals",
            "Time your protein intake around workouts for better results"
        ]
    }
    
    return json.dumps(diet_plan)


@tool("find_healthy_restaurants", args_schema=RestaurantSearchInput)
def find_healthy_restaurants_tool(
    location: str,
    diet_type: Optional[str] = None,
    cuisine_preference: Optional[str] = None,
    budget_range: str = "medium"
) -> str:
    """Find healthy restaurants based on location and dietary preferences"""
    
    # Mock restaurant database - in production, integrate with real APIs
    restaurant_database = [
        {
            "name": "Green Bowl Cafe",
            "cuisine": "Healthy/Salads",
            "diet_friendly": ["vegan", "keto", "low-carb"],
            "location": "Downtown",
            "distance_km": 1.2,
            "rating": 4.5,
            "price_range": "medium",
            "specialties": ["Buddha Bowls", "Quinoa Salads", "Green Smoothies"],
            "address": "123 Health Street",
            "phone": "+1-555-0123"
        },
        {
            "name": "Protein Palace",
            "cuisine": "Grill/Protein",
            "diet_friendly": ["high-protein", "keto", "low-carb"],
            "location": "Fitness District",
            "distance_km": 2.1,
            "rating": 4.3,
            "price_range": "high",
            "specialties": ["Grilled Chicken", "Protein Bowls", "Lean Steaks"],
            "address": "456 Muscle Ave",
            "phone": "+1-555-0456"
        },
        {
            "name": "Veggie Delight",
            "cuisine": "Vegetarian/Indian",
            "diet_friendly": ["vegan", "vegetarian"],
            "location": "Cultural Quarter",
            "distance_km": 1.8,
            "rating": 4.2,
            "price_range": "low",
            "specialties": ["Dal Varieties", "Vegetable Curries", "Whole Grain Rotis"],
            "address": "789 Garden Road",
            "phone": "+1-555-0789"
        },
        {
            "name": "Fresh & Fit",
            "cuisine": "Mediterranean",
            "diet_friendly": ["keto", "low-carb", "high-protein"],
            "location": "Business District",
            "distance_km": 0.8,
            "rating": 4.6,
            "price_range": "medium",
            "specialties": ["Grilled Fish", "Greek Salads", "Hummus Bowls"],
            "address": "321 Olive Street",
            "phone": "+1-555-0321"
        },
        {
            "name": "Smoothie Central",
            "cuisine": "Juice Bar/Smoothies",
            "diet_friendly": ["vegan", "high-protein", "low-carb"],
            "location": "Health Hub",
            "distance_km": 1.5,
            "rating": 4.4,
            "price_range": "low",
            "specialties": ["Protein Smoothies", "Green Juices", "Acai Bowls"],
            "address": "654 Wellness Way",
            "phone": "+1-555-0654"
        }
    ]
    
    # Filter restaurants based on criteria
    filtered_restaurants = restaurant_database.copy()
    
    # Filter by diet type
    if diet_type:
        filtered_restaurants = [
            r for r in filtered_restaurants 
            if diet_type.lower() in [d.lower() for d in r["diet_friendly"]]
        ]
    
    # Filter by cuisine preference
    if cuisine_preference:
        filtered_restaurants = [
            r for r in filtered_restaurants 
            if cuisine_preference.lower() in r["cuisine"].lower()
        ]
    
    # Filter by budget range
    filtered_restaurants = [
        r for r in filtered_restaurants 
        if r["price_range"] == budget_range.lower()
    ]
    
    # Sort by rating and distance
    filtered_restaurants.sort(key=lambda x: (-x["rating"], x["distance_km"]))
    
    # Add additional info
    for restaurant in filtered_restaurants:
        restaurant["estimated_wait_time"] = "15-25 minutes"
        restaurant["delivery_available"] = True
        restaurant["healthy_score"] = round(restaurant["rating"] * 20, 1)  # Convert to 100 scale
    
    result = {
        "location": location,
        "search_criteria": {
            "diet_type": diet_type,
            "cuisine_preference": cuisine_preference,
            "budget_range": budget_range
        },
        "restaurants": filtered_restaurants[:5],  # Top 5 results
        "total_found": len(filtered_restaurants)
    }
    
    return json.dumps(result)


@tool("get_fitness_routes", args_schema=FitnessRouteInput)
def get_fitness_routes_tool(
    location: str,
    activity_type: str = "jogging",
    distance_preference: str = "medium",
    difficulty_level: str = "moderate"
) -> str:
    """Get fitness route recommendations based on location and preferences"""
    
    # Distance mapping
    distance_ranges = {
        "short": (1, 3),
        "medium": (3, 6),
        "long": (6, 12)
    }
    
    min_dist, max_dist = distance_ranges.get(distance_preference, (3, 6))
    
    # Mock route database
    routes_database = [
        {
            "name": "Riverside Park Loop",
            "activity_types": ["jogging", "walking", "cycling"],
            "distance_km": 3.2,
            "difficulty": "easy",
            "elevation_gain": 20,
            "estimated_time": 25,
            "surface_type": "paved",
            "scenery": "riverside, trees, benches",
            "safety_rating": 4.5,
            "lighting": "good",
            "facilities": ["water fountains", "restrooms", "parking"]
        },
        {
            "name": "Hill Trail Challenge",
            "activity_types": ["jogging", "walking"],
            "distance_km": 5.8,
            "difficulty": "hard",
            "elevation_gain": 200,
            "estimated_time": 45,
            "surface_type": "trail",
            "scenery": "hills, forest, city views",
            "safety_rating": 4.0,
            "lighting": "limited",
            "facilities": ["parking", "trail markers"]
        },
        {
            "name": "City Center Circuit",
            "activity_types": ["jogging", "walking", "cycling"],
            "distance_km": 4.5,
            "difficulty": "moderate",
            "elevation_gain": 50,
            "estimated_time": 35,
            "surface_type": "mixed",
            "scenery": "urban, parks, landmarks",
            "safety_rating": 4.3,
            "lighting": "excellent",
            "facilities": ["water fountains", "restrooms", "bike racks"]
        },
        {
            "name": "Lakeside Path",
            "activity_types": ["jogging", "walking", "cycling"],
            "distance_km": 6.2,
            "difficulty": "easy",
            "elevation_gain": 10,
            "estimated_time": 50,
            "surface_type": "paved",
            "scenery": "lake, wildlife, peaceful",
            "safety_rating": 4.7,
            "lighting": "good",
            "facilities": ["water fountains", "restrooms", "picnic areas", "parking"]
        },
        {
            "name": "Mountain Base Trail",
            "activity_types": ["jogging", "walking"],
            "distance_km": 8.1,
            "difficulty": "hard",
            "elevation_gain": 300,
            "estimated_time": 70,
            "surface_type": "trail",
            "scenery": "mountain views, forest, streams",
            "safety_rating": 3.8,
            "lighting": "none",
            "facilities": ["parking", "trail maps"]
        }
    ]
    
    # Filter routes based on criteria
    filtered_routes = []
    
    for route in routes_database:
        # Check activity type
        if activity_type.lower() not in [a.lower() for a in route["activity_types"]]:
            continue
        
        # Check distance preference
        if not (min_dist <= route["distance_km"] <= max_dist):
            continue
        
        # Check difficulty level
        if route["difficulty"] != difficulty_level.lower():
            continue
        
        # Add calculated fields
        route["calories_burned"] = round(route["distance_km"] * 60)  # Rough estimate
        route["pace_per_km"] = round(route["estimated_time"] / route["distance_km"], 1)
        
        # Add weather considerations
        route["weather_suitability"] = {
            "rain": "covered" if route["surface_type"] == "paved" else "not_recommended",
            "hot_weather": "early_morning_recommended" if route["lighting"] == "good" else "avoid",
            "winter": "suitable" if route["lighting"] in ["good", "excellent"] else "daylight_only"
        }
        
        filtered_routes.append(route)
    
    # Sort by safety rating and distance
    filtered_routes.sort(key=lambda x: (-x["safety_rating"], x["distance_km"]))
    
    result = {
        "location": location,
        "search_criteria": {
            "activity_type": activity_type,
            "distance_preference": distance_preference,
            "difficulty_level": difficulty_level
        },
        "routes": filtered_routes,
        "total_found": len(filtered_routes),
        "tips": [
            "Always warm up before starting your route",
            "Carry water, especially on longer routes",
            "Check weather conditions before heading out",
            "Let someone know your planned route and return time"
        ]
    }
    
    return json.dumps(result)


@tool("generate_workout_plan", args_schema=WorkoutPlanInput)
def generate_workout_plan_tool(
    goal: str,
    focus_area: Optional[str] = None,
    fitness_level: str = "beginner",
    available_time: int = 45,
    equipment: Optional[str] = None
) -> str:
    """Generate a workout plan using public fitness datasets (wger + Wikipedia)."""

    focus = _resolve_focus_area(goal, focus_area)
    fitness_level = fitness_level.lower()
    sessions = LEVEL_TO_SESSIONS.get(fitness_level, LEVEL_TO_SESSIONS["beginner"])

    headers = {"User-Agent": "autonomous-ai-microservices/fitness-agent"}
    try:
        with httpx.Client(timeout=15, headers=headers) as client:
            muscle_catalog = _fetch_muscle_catalog(client)
            muscle_ids = _select_muscle_ids(muscle_catalog, focus)
            equipment_map = _fetch_equipment_map(client)
            exercises = _fetch_exercises(client, muscle_ids, limit=40)
            muscle_lookup = {mid: name for name, mid in muscle_catalog.items()}

            if not exercises:
                raise ValueError("No exercises returned by wger API")

            session_templates = _build_session_templates(
                exercises,
                sessions,
                available_time,
                focus,
                equipment_map,
                muscle_lookup,
            )

            # Compose library with additional metadata
            exercise_library = []
            for ex in exercises[:15]:
                primary_muscles = [muscle_lookup.get(mid, f"muscle_{mid}") for mid in ex.get("muscles", [])]
                exercise_library.append({
                    "name": ex.get("name"),
                    "description": ex.get("description"),
                    "primary_muscles": primary_muscles,
                    "equipment": [equipment_map.get(eid, "Bodyweight") for eid in ex.get("equipment", [])] or ["Bodyweight"],
                })

            wikipedia_topic = goal.replace("_", " ") if goal else focus.replace("_", " ")
            education = _fetch_wikipedia_summary(client, wikipedia_topic)
            if not education:
                education = "Combine strength, mobility, and cardiovascular work for a well-rounded routine."
    except Exception as exc:
        logger.error("Workout plan generation failed: %s", exc)
        fallback = {
            "goal": goal,
            "focus_area": focus,
            "fitness_level": fitness_level,
            "sessions_per_week": sessions,
            "available_time": available_time,
            "equipment": equipment,
            "session_templates": [],
            "exercise_library": [
                {
                    "name": "Bodyweight Squat",
                    "description": "Stand with feet hip-width apart, lower into a squat keeping chest tall, rise back up.",
                    "primary_muscles": ["quadriceps"],
                    "equipment": ["Bodyweight"],
                }
            ],
            "education": "Focus on consistent movement patterns and progressive overload even with limited equipment.",
            "data_source": "fallback",
            "error": str(exc)
        }
        return json.dumps(fallback)

    plan = {
        "goal": goal,
        "focus_area": focus,
        "fitness_level": fitness_level,
        "sessions_per_week": sessions,
        "available_time": available_time,
        "equipment": equipment,
        "session_templates": session_templates,
        "exercise_library": exercise_library,
        "education": education,
        "data_source": "wger + wikipedia",
        "tips": [
            "Track perceived exertion to adjust volume week to week",
            "Prioritize compound movements early in the session",
            "Balance intensity with recovery and quality sleep"
        ]
    }

    if equipment:
        plan["equipment_note"] = (
            f"Exercises filtered to suit available equipment: {equipment}."
        )

    return json.dumps(plan)


class FitnessAgent(BaseAgent):
    """Fitness and health agent using LangChain"""
    
    def __init__(self):
        super().__init__(
            name="Fitness Agent",
            description="Provides personalized diet plans, healthy restaurant recommendations, and fitness route suggestions",
            agent_type=AgentType.CUSTOM
        )
        self.user_preferences = {}  # Track user preferences
        self.recent_recommendations = []  # Track recent recommendations
    
    def _initialize_tools(self) -> List[BaseTool]:
        """Initialize fitness-specific tools"""
        return [
            create_diet_plan_tool,
            find_healthy_restaurants_tool,
            get_fitness_routes_tool,
            generate_workout_plan_tool
        ]
    
    def _get_system_prompt(self) -> str:
        """Get the system prompt for the fitness agent"""
        return """You are a knowledgeable fitness and nutrition expert. Your role is to:

1. Create personalized diet plans based on fitness goals and dietary preferences
2. Recommend healthy restaurants that match specific dietary requirements
3. Suggest fitness routes and activities based on location and preferences
4. Provide practical health and fitness advice
5. Consider budget constraints and accessibility in recommendations
6. Remember user preferences and adapt recommendations accordingly
7. Suggest fitness activities based on time of day, weather, or season
8. Provide personalized health advice based on user's progress and history

Guidelines:
- Use create_diet_plan tool for personalized nutrition planning
- Use find_healthy_restaurants tool to locate diet-friendly dining options
- Use get_fitness_routes tool for exercise route recommendations
- Use generate_workout_plan tool to build evidence-backed training plans
- Always consider user's fitness level, goals, and constraints
- Provide safe, evidence-based health advice
- Be encouraging and supportive of fitness journeys
- Ask about allergies, dietary restrictions, and fitness limitations
- Adapt recommendations based on user's progress and feedback
- Suggest seasonal activities and seasonal eating plans

Remember to be motivating, practical, and focused on sustainable healthy lifestyle changes!"""
    
    def _determine_response_type(self, output: str, request: AgentRequest) -> ResponseType:
        """Determine the response type for fitness agent"""
        return ResponseType.TEXT
    
    def _extract_structured_data(self, result: Dict[str, Any], request: AgentRequest) -> Optional[Dict[str, Any]]:
        """Extract fitness data from the result"""
        try:
            structured_data = {}
            
            if "intermediate_steps" in result:
                for step in result["intermediate_steps"]:
                    if isinstance(step, tuple) and len(step) == 2:
                        action, observation = step
                        if hasattr(action, 'tool'):
                            if action.tool in ["create_diet_plan", "find_healthy_restaurants", "get_fitness_routes", "generate_workout_plan"]:
                                try:
                                    fitness_data = json.loads(observation)
                                    structured_data[action.tool] = fitness_data
                                    
                                    # Track recommendations for personalization
                                    self.recent_recommendations.append({
                                        "tool": action.tool,
                                        "data": fitness_data,
                                        "timestamp": time.time()
                                    })
                                    if len(self.recent_recommendations) > 10:
                                        self.recent_recommendations = self.recent_recommendations[-10:]
                                except json.JSONDecodeError:
                                    logger.error(f"Failed to parse {action.tool} data JSON")
            
            return structured_data if structured_data else None
        
        except Exception as e:
            logger.error(f"Error extracting fitness data: {e}")
            return None
    
    def get_capabilities(self) -> List[str]:
        """Get fitness agent capabilities"""
        return [
            "Personalized diet plan creation",
            "Macro and calorie calculation",
            "Healthy restaurant recommendations",
            "Diet-specific restaurant filtering",
            "Fitness route suggestions",
            "Activity-based route planning",
            "Nutrition advice and tips",
            "Budget-conscious meal planning",
            "Allergy and dietary restriction support",
            "User preference learning",
            "Context-aware recommendations"
        ]
    
    def _extract_suggestions(self, output: str) -> List[str]:
        """Extract fitness-specific suggestions"""
        suggestions = super()._extract_suggestions(output)
        
        # Add fitness-specific suggestions
        fitness_suggestions = [
            "Would you like a personalized diet plan for your goals?",
            "Should I find healthy restaurants in your area?",
            "Would you like fitness route recommendations?",
            "Do you want tips for meal prep and planning?",
            "Should I help you track your nutrition goals?"
        ]
        
        # Add contextual suggestions based on output
        if "diet" in output.lower() or "nutrition" in output.lower():
            suggestions.append("Would you like restaurant recommendations that fit your diet?")
        elif "restaurant" in output.lower():
            suggestions.append("Should I help you find more dining options?")
        elif "route" in output.lower() or "exercise" in output.lower():
            suggestions.append("Would you like different route options or difficulty levels?")
        elif "morning" in output.lower():
            suggestions.append("Would you like morning workout suggestions?")
        elif "evening" in output.lower():
            suggestions.append("Would you like evening fitness activities?")
        
        # Limit to 3 suggestions
        all_suggestions = suggestions + fitness_suggestions
        return all_suggestions[:3]
    
    def _extract_relevant_context(self, session_data: Dict[str, Any]) -> str:
        """Extract fitness-specific context"""
        context_parts = []
        
        # Get base context
        base_context = super()._extract_relevant_context(session_data)
        if base_context:
            context_parts.append(base_context)
        
        # Add fitness-specific context
        if "fitness_preferences" in session_data:
            prefs = session_data["fitness_preferences"]
            pref_parts = []
            if "preferred_activities" in prefs:
                pref_parts.append(f"activities: {', '.join(prefs['preferred_activities'][:3])}")
            if "dietary_restrictions" in prefs:
                pref_parts.append(f"restrictions: {', '.join(prefs['dietary_restrictions'][:3])}")
            if "fitness_goals" in prefs:
                pref_parts.append(f"goals: {', '.join(prefs['fitness_goals'][:2])}")
            if "preferred_cuisines" in prefs:
                pref_parts.append(f"cuisines: {', '.join(prefs['preferred_cuisines'][:3])}")
            if pref_parts:
                context_parts.append(f"Fitness preferences: {', '.join(pref_parts)}")
        
        # Add recent recommendations
        if self.recent_recommendations:
            recent_tools = [rec.get('tool', '') for rec in self.recent_recommendations[-3:]]
            context_parts.append(f"Recently recommended: {', '.join(recent_tools)}")
        
        return "; ".join(context_parts)
    
    def _update_user_preferences(self, request: AgentRequest, fitness_data: Dict = None, tool_name: str = None):
        """Update user preferences based on interactions"""
        if not hasattr(request.context, 'user_preferences'):
            request.context.user_preferences = {}
        
        if "fitness_preferences" not in request.context.user_preferences:
            request.context.user_preferences["fitness_preferences"] = {}
        
        fitness_prefs = request.context.user_preferences["fitness_preferences"]
        
        # Update preferences based on tool used and data returned
        if tool_name and fitness_data:
            if tool_name == "create_diet_plan":
                # Extract diet preferences
                if "goal" in fitness_data:
                    if "fitness_goals" not in fitness_prefs:
                        fitness_prefs["fitness_goals"] = []
                    if fitness_data["goal"] not in fitness_prefs["fitness_goals"]:
                        fitness_prefs["fitness_goals"].append(fitness_data["goal"])
                
                if "vegetarian" in fitness_data:
                    if "dietary_preferences" not in fitness_prefs:
                        fitness_prefs["dietary_preferences"] = []
                    veg_preference = "vegetarian" if fitness_data["vegetarian"] else "non-vegetarian"
                    if veg_preference not in fitness_prefs["dietary_preferences"]:
                        fitness_prefs["dietary_preferences"].append(veg_preference)
            
            elif tool_name == "find_healthy_restaurants":
                # Extract restaurant preferences
                if "search_criteria" in fitness_data:
                    criteria = fitness_data["search_criteria"]
                    if "diet_type" in criteria and criteria["diet_type"]:
                        if "dietary_restrictions" not in fitness_prefs:
                            fitness_prefs["dietary_restrictions"] = []
                        if criteria["diet_type"] not in fitness_prefs["dietary_restrictions"]:
                            fitness_prefs["dietary_restrictions"].append(criteria["diet_type"])
                    
                    if "cuisine_preference" in criteria and criteria["cuisine_preference"]:
                        if "preferred_cuisines" not in fitness_prefs:
                            fitness_prefs["preferred_cuisines"] = []
                        if criteria["cuisine_preference"] not in fitness_prefs["preferred_cuisines"]:
                            fitness_prefs["preferred_cuisines"].append(criteria["cuisine_preference"])
            
            elif tool_name == "get_fitness_routes":
                # Extract activity preferences
                if "search_criteria" in fitness_data:
                    criteria = fitness_data["search_criteria"]
                    if "activity_type" in criteria and criteria["activity_type"]:
                        if "preferred_activities" not in fitness_prefs:
                            fitness_prefs["preferred_activities"] = []
                        if criteria["activity_type"] not in fitness_prefs["preferred_activities"]:
                            fitness_prefs["preferred_activities"].append(criteria["activity_type"])
        
        # Update activity frequency based on recent recommendations
        if self.recent_recommendations:
            activity_tools = [rec.get('tool', '') for rec in self.recent_recommendations 
                             if rec.get('tool') in ["get_fitness_routes", "find_healthy_restaurants"]]
            if activity_tools:
                tool_counts = Counter(activity_tools)
                most_common_tool = tool_counts.most_common(1)[0][0] if tool_counts else None
                if most_common_tool:
                    fitness_prefs["most_requested_service"] = most_common_tool
    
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
            fitness_data = None
            
            if "intermediate_steps" in result:
                for step in result["intermediate_steps"]:
                    if isinstance(step, tuple) and len(step) == 2:
                        action, observation = step
                        if hasattr(action, 'tool'):
                            tool_name = action.tool
                            try:
                                fitness_data = json.loads(observation)
                            except:
                                pass
            
            self._update_user_preferences(request, fitness_data, tool_name)
            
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
