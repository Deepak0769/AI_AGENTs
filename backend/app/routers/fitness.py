from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import List, Optional, Dict, Any
import httpx
from app.enhanced_ai_manager import enhanced_ai_manager
import logging

logger = logging.getLogger(__name__)

router = APIRouter()

class Restaurant(BaseModel):
	name: str
	cuisine: str
	is_diet_friendly: bool
	distance_km: float
	address: str

class RestaurantQuery(BaseModel):
	city: Optional[str] = None
	hotel_area: Optional[str] = None
	diet: Optional[str] = None  # keto|vegan|low-carb|high-protein

@router.post('/restaurants', response_model=List[Restaurant])
def diet_friendly_restaurants(q: RestaurantQuery):
	"""Find diet-friendly restaurants using OpenStreetMap (no API key required)."""
	try:
		city = q.city or q.hotel_area or "Bengaluru"
		# Geocode city via Nominatim
		with httpx.Client(timeout=15) as client:
			g = client.get("https://nominatim.openstreetmap.org/search", params={"q": city, "format": "json", "limit": 1}, headers={"User-Agent": "autonomous-ai-microservices/1.0"})
			g.raise_for_status()
			gdata = g.json()
		if not gdata:
			raise ValueError("City not found")
		lat = float(gdata[0]["lat"])
		lon = float(gdata[0]["lon"])
		# Query nearby restaurants via Overpass API
		# Filter tags commonly used for healthy options via name/cuisine heuristics
		query = f"""
		[out:json][timeout:25];
		(
		  node["amenity"="restaurant"](around:2000,{lat},{lon});
		  node["amenity"="cafe"](around:2000,{lat},{lon});
		);
		out body;
		"""
		with httpx.Client(timeout=25) as client:
			r = client.post("https://overpass-api.de/api/interpreter", data=query)
			r.raise_for_status()
			odata = r.json()
		results: List[Restaurant] = []
		for el in odata.get("elements", [])[:20]:
			tags = el.get("tags", {})
			name = tags.get("name") or "Unknown"
			cuisine = tags.get("cuisine", "")
			addr = ", ".join(filter(None, [tags.get("addr:street"), tags.get("addr:city") or city]))
			is_healthy = any(k in (name + " " + cuisine).lower() for k in ["salad", "healthy", "grill", "protein", "vegan", "keto"])
			dist_km = 1.5  # Overpass doesn't return distance; front-end treats as hint
			if q.diet:
				is_healthy = is_healthy or (q.diet.lower() in (name + " " + cuisine).lower())
			results.append(Restaurant(name=name, cuisine=cuisine or "mixed", is_diet_friendly=is_healthy, distance_km=dist_km, address=addr or city))
		# Return diet-friendly first
		results.sort(key=lambda r: (not r.is_diet_friendly, r.distance_km))
		return results[:10]
	except Exception as e:
		raise HTTPException(status_code=500, detail=f"Restaurant search failed: {e}")

class Route(BaseModel):
	title: str
	distance_km: float
	time_min: int
	path_points: List[List[float]]  # [[lat,lng],...]
	description: str

class RoutesQuery(BaseModel):
	city: Optional[str] = None
	hotel_area: Optional[str] = None
	start_lat: Optional[float] = None
	start_lng: Optional[float] = None

@router.post('/routes', response_model=List[Route])
def jogging_routes(q: RoutesQuery):
	"""Suggest simple fitness-friendly paths using OSM parks/tracks via Overpass; no key required."""
	try:
		# If lat/lng missing, geocode city
		start_lat = q.start_lat
		start_lng = q.start_lng
		city = q.city or q.hotel_area
		if (start_lat is None or start_lng is None) and city:
			with httpx.Client(timeout=15) as client:
				g = client.get("https://nominatim.openstreetmap.org/search", params={"q": city, "format": "json", "limit": 1}, headers={"User-Agent": "autonomous-ai-microservices/1.0"})
				g.raise_for_status()
				gdata = g.json()
			if not gdata:
				raise ValueError("City not found")
			start_lat = float(gdata[0]["lat"]) 
			start_lng = float(gdata[0]["lon"])
		if start_lat is None or start_lng is None:
			start_lat, start_lng = 12.9716, 77.5946
		# Query parks/footways nearby
		query = f"""
		[out:json][timeout:25];
		(
		  way["highway"="footway"](around:2000,{start_lat},{start_lng});
		  way["leisure"="park"](around:2000,{start_lat},{start_lng});
		);
		out geom 20;
		"""
		with httpx.Client(timeout=25) as client:
			r = client.post("https://overpass-api.de/api/interpreter", data=query)
			r.raise_for_status()
			odata = r.json()
		routes: List[Route] = []
		base = [start_lat, start_lng]
		for i, way in enumerate(odata.get("elements", [])[:3]):
			geom = way.get("geometry", [])
			if len(geom) >= 2:
				path = [[base[0], base[1]]] + [[pt["lat"], pt["lon"]] for pt in geom[:10]] + [[base[0], base[1]]]
				distance_km = round(min(8.0, 0.15 * len(path)), 1)
				time_min = int(distance_km * 7.5)
				desc = "Scenic path via local footways and parks"
				routes.append(Route(title=f"Route {i+1}", distance_km=distance_km, time_min=time_min, path_points=path, description=desc))
		if not routes:
			routes = [Route(title='City Loop', distance_km=4.0, time_min=30, path_points=[base, [base[0]+0.01, base[1]+0.01], base], description='Urban loop based on OSM centroid')]
		return routes
	except Exception as e:
		raise HTTPException(status_code=500, detail=f"Route search failed: {e}")

# ---- Diet Plan Recommendation ----
class Meal(BaseModel):
	name: str
	kcal: int
	protein_g: int
	carbs_g: int
	fat_g: int
	estimated_cost_inr: int
	vegetarian: bool
	description: Optional[str] = None

class DietPlan(BaseModel):
	goal: str  # muscle_gain|maintenance|weight_loss
	vegetarian: bool
	total_kcal: int
	total_protein_g: int
	total_carbs_g: int
	total_fat_g: int
	total_estimated_cost_inr: int
	meals: List[Meal]

class DietQuery(BaseModel):
	goal: str
	vegetarian: bool = True
	budget_inr: Optional[int] = None

@router.post('/diet-plan', response_model=DietPlan)
def diet_plan(q: DietQuery):
	# Simple macro templates per goal
	if q.goal == 'muscle_gain':
		meals = [
			Meal(name='Oats + Greek Yogurt', kcal=400, protein_g=30, carbs_g=55, fat_g=8, estimated_cost_inr=80, vegetarian=True),
			Meal(name='Grilled Chicken + Rice' if not q.vegetarian else 'Paneer Bhurji + Rice', kcal=650, protein_g=45 if not q.vegetarian else 32, carbs_g=70, fat_g=15, estimated_cost_inr=160, vegetarian=q.vegetarian),
			Meal(name='Protein Shake + Banana', kcal=300, protein_g=25, carbs_g=40, fat_g=3, estimated_cost_inr=120, vegetarian=True),
		]
	elif q.goal == 'weight_loss':
		meals = [
			Meal(name='Sprouts Salad', kcal=250, protein_g=15, carbs_g=30, fat_g=6, estimated_cost_inr=60, vegetarian=True),
			Meal(name='Grilled Fish + Veggies' if not q.vegetarian else 'Tofu Stir Fry', kcal=450, protein_g=35 if not q.vegetarian else 28, carbs_g=25, fat_g=18, estimated_cost_inr=180, vegetarian=q.vegetarian),
			Meal(name='Dal + Quinoa (small)', kcal=300, protein_g=18, carbs_g=45, fat_g=5, estimated_cost_inr=70, vegetarian=True),
		]
	else:
		# maintenance
		meals = [
			Meal(name='Poha + Peanuts', kcal=350, protein_g=10, carbs_g=55, fat_g=10, estimated_cost_inr=40, vegetarian=True),
			Meal(name='Egg Curry + Roti' if not q.vegetarian else 'Chole + Roti', kcal=550, protein_g=30 if not q.vegetarian else 18, carbs_g=60, fat_g=18, estimated_cost_inr=120, vegetarian=q.vegetarian),
			Meal(name='Curd Rice (small)', kcal=280, protein_g=9, carbs_g=45, fat_g=6, estimated_cost_inr=50, vegetarian=True),
		]

	# Totals
	total_kcal = sum(m.kcal for m in meals)
	total_protein = sum(m.protein_g for m in meals)
	total_carbs = sum(m.carbs_g for m in meals)
	total_fat = sum(m.fat_g for m in meals)
	total_cost = sum(m.estimated_cost_inr for m in meals)

	# Budget trim (simple heuristic)
	if q.budget_inr and total_cost > q.budget_inr:
		# remove most expensive meal if over budget
		meals = sorted(meals, key=lambda x: x.estimated_cost_inr)
		while sum(m.estimated_cost_inr for m in meals) > q.budget_inr and len(meals) > 1:
			meals.pop()
		total_kcal = sum(m.kcal for m in meals)
		total_protein = sum(m.protein_g for m in meals)
		total_carbs = sum(m.carbs_g for m in meals)
		total_fat = sum(m.fat_g for m in meals)
		total_cost = sum(m.estimated_cost_inr for m in meals)

	return DietPlan(
		goal=q.goal,
		vegetarian=q.vegetarian,
		total_kcal=total_kcal,
		total_protein_g=total_protein,
		total_carbs_g=total_carbs,
		total_fat_g=total_fat,
		total_estimated_cost_inr=total_cost,
		meals=meals
	)


