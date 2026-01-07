from fastapi import APIRouter, HTTPException, Query
import httpx
import os
import json
from typing import Dict, List, Optional, Any
from app.enhanced_ai_manager import enhanced_ai_manager

router = APIRouter()

RAPIDAPI_KEY = os.getenv("RAPIDAPI_KEY")
RAPIDAPI_HOST = "hotels4.p.rapidapi.com"

# Free external APIs for hotel data
FREE_APIS = {
    "OVERPASS": "https://overpass-api.de/api/interpreter",
    "NOMINATIM": "https://nominatim.openstreetmap.org",
    "WIKIPEDIA": "https://en.wikipedia.org/api/rest_v1/page/summary"
}

# Simple in-memory cache for Wikipedia responses
_WIKI_CACHE: Dict[str, Dict[str, Optional[str]]] = {}

def _wiki_key(name: str) -> str:
    return name.strip().replace(" ", "_")

@router.get("/hotels")
async def get_hotels(
    city: str = Query(..., description="City name"),
    check_in: str = Query(..., description="Check-in date YYYY-MM-DD"),
    check_out: str = Query(..., description="Check-out date YYYY-MM-DD"),
    adults: int = Query(1, description="Number of adults"),
    max_distance_km: Optional[float] = Query(None, description="Filter: max distance from center (km)"),
    min_amenity_score: Optional[float] = Query(None, description="Filter: minimum amenity score"),
    preferred_price_tier: Optional[str] = Query(None, description="Preference: budget | mid-range | luxury"),
    include_neighborhood: bool = Query(False, description="Include neighborhood POI counts"),
    neighborhood_radius_m: int = Query(800, description="Radius in meters for neighborhood counts")
):
    # First, try the paid API if key is available
    if RAPIDAPI_KEY:
        try:
            return await get_hotels_from_rapidapi(city, check_in, check_out, adults)
        except Exception as e:
            print(f"RapidAPI failed: {e}")
            # Fall through to free APIs
    
    # Fallback to free external APIs
    try:
        return await get_hotels_from_free_apis(
            city,
            max_distance_km=max_distance_km,
            min_amenity_score=min_amenity_score,
            preferred_price_tier=preferred_price_tier,
            include_neighborhood=include_neighborhood,
            neighborhood_radius_m=neighborhood_radius_m
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error fetching hotels: {str(e)}")

async def get_hotels_from_rapidapi(city: str, check_in: str, check_out: str, adults: int):
    """Get hotels from RapidAPI (existing implementation)"""
    location_url = f"https://hotels4.p.rapidapi.com/locations/v2/search?query={city}"
    headers = {
        "X-RapidAPI-Key": RAPIDAPI_KEY,
        "X-RapidAPI-Host": RAPIDAPI_HOST
    }

    async with httpx.AsyncClient() as client:
        # Step 1: Get destination ID from the city
        loc_resp = await client.get(location_url, headers=headers)
        loc_resp.raise_for_status()
        loc_data = loc_resp.json()
        # Get the first destinationId
        destination_id = loc_data['suggestions'][0]['entities'][0]['destinationId']

        # Step 2: Search properties using destinationId, dates, and guests
        search_url = "https://hotels4.p.rapidapi.com/properties/list"
        payload = {
            "destinationId": destination_id,
            "pageNumber": 1,
            "pageSize": 20,
            "checkIn": check_in,
            "checkOut": check_out,
            "adults1": adults,
            "sortOrder": "PRICE",
            "locale": "en_US",
            "currency": "USD"
        }

        search_resp = await client.post(search_url, headers=headers, json=payload)
        search_resp.raise_for_status()
        return search_resp.json()

async def get_hotels_from_free_apis(
    city: str,
    *,
    max_distance_km: Optional[float] = None,
    min_amenity_score: Optional[float] = None,
    preferred_price_tier: Optional[str] = None,
    include_neighborhood: bool = False,
    neighborhood_radius_m: int = 800
):
    """Get hotels from free external APIs without API keys"""
    async with httpx.AsyncClient() as client:
        try:
            # Step 1: Get city coordinates using Nominatim
            coordinates = await get_city_coordinates(client, city)
            
            # Step 2: Get hotels from Overpass API (OpenStreetMap)
            bbox = coordinates.get("bbox") if isinstance(coordinates, dict) else None
            hotels = await get_hotels_from_overpass(client, coordinates["lat"], coordinates["lon"], bbox)
            
            # Step 3: Enhance hotel data with additional information
            enhanced_hotels = await enhance_hotel_data(
                client, hotels, coordinates,
                include_neighborhood=include_neighborhood,
                neighborhood_radius_m=neighborhood_radius_m
            )

            # Apply filters
            if max_distance_km is not None:
                enhanced_hotels = [h for h in enhanced_hotels if _get_distance_km(h) is None or _get_distance_km(h) <= max_distance_km]
            if min_amenity_score is not None:
                enhanced_hotels = [h for h in enhanced_hotels if h.get("amenityScore") is None or h.get("amenityScore") >= min_amenity_score]

            # Rank/sort
            enhanced_hotels = sort_hotels(enhanced_hotels, preferred_price_tier)
            
            return {
                "result": "success",
                "data": {
                    "body": {
                        "searchResults": {
                            "results": enhanced_hotels
                        }
                    }
                }
            }
        except Exception as e:
            # Fallback to basic hotel data
            fallback_hotels = get_fallback_hotels(city)
            return {
                "result": "success",
                "data": {
                    "body": {
                        "searchResults": {
                            "results": fallback_hotels
                        }
                    }
                }
            }

async def get_city_coordinates(client: httpx.AsyncClient, city: str) -> Dict[str, float]:
    """Get city coordinates (and bounding box) using Nominatim.

    We attempt two query variants:
      1. Raw city string
      2. City + type filter (e.g. &city= parameter) to improve disambiguation

    If both fail we raise so upstream logic can fall back cleanly instead of
    silently using (0,0) which produced identical generic hotel sets.
    """
    base_params = {"format": "json", "limit": 1}
    headers = {"User-Agent": "HotelAgent/1.1"}
    queries = [
        {"q": city, **base_params},
        {"city": city, **base_params}
    ]
    last_error: Optional[str] = None
    for params in queries:
        try:
            resp = await client.get(f"{FREE_APIS['NOMINATIM']}/search", params=params, headers=headers)
            resp.raise_for_status()
            data = resp.json()
            if data:
                first = data[0]
                lat = float(first["lat"])
                lon = float(first["lon"])
                bbox_raw = first.get("boundingbox") or []
                bbox: Optional[Dict[str, float]] = None
                if len(bbox_raw) == 4:
                    # boundingbox comes as [south, north, west, east]
                    try:
                        south, north, west, east = map(float, bbox_raw)
                        bbox = {"south": south, "north": north, "west": west, "east": east}
                    except Exception:
                        bbox = None
                return {"lat": lat, "lon": lon, "bbox": bbox} if bbox else {"lat": lat, "lon": lon}
        except Exception as e:
            last_error = str(e)
            continue
    raise Exception(f"City coordinates not found for '{city}' ({last_error})")

async def get_hotels_from_overpass(client: httpx.AsyncClient, lat: float, lon: float, bbox: Optional[Dict[str, float]] = None) -> List[Dict]:
    """Get hotels from Overpass API (OpenStreetMap).

    Prefer bounding box queries for better locality; fall back to radius if bbox unavailable.
    """
    # Build query: use bbox if available else around radius
    if bbox:
        # bbox dict: south, north, west, east
        south, north, west, east = bbox["south"], bbox["north"], bbox["west"], bbox["east"]
        region_selector = f"({south},{west},{north},{east})"
        spatial_filters = (
            f"node[\"tourism\"=\"hotel\"]{region_selector};"
            f"way[\"tourism\"=\"hotel\"]{region_selector};"
            f"node[\"amenity\"=\"hotel\"]{region_selector};"
            f"way[\"amenity\"=\"hotel\"]{region_selector};"
            f"node[\"tourism\"=\"guest_house\"]{region_selector};"
            f"way[\"tourism\"=\"guest_house\"]{region_selector};"
        )
    else:
        radius = 10000  # 10km default
        spatial_filters = (
            f"node[\"tourism\"=\"hotel\"](around:{radius},{lat},{lon});"
            f"way[\"tourism\"=\"hotel\"](around:{radius},{lat},{lon});"
            f"node[\"amenity\"=\"hotel\"](around:{radius},{lat},{lon});"
            f"way[\"amenity\"=\"hotel\"](around:{radius},{lat},{lon});"
            f"node[\"tourism\"=\"guest_house\"](around:{radius},{lat},{lon});"
            f"way[\"tourism\"=\"guest_house\"](around:{radius},{lat},{lon});"
        )

    query = f"""
    [out:json][timeout:25];
    (
      {spatial_filters}
    );
    out center meta;
    """
    try:
        response = await client.post(
            FREE_APIS["OVERPASS"],
            content=query,
            headers={"Content-Type": "text/plain"}
        )
        response.raise_for_status()
        data = response.json()
        hotels: List[Dict[str, Any]] = []
        seen_names = set()
        for element in data.get("elements", []):
            tags = element.get("tags", {})
            name = tags.get("name")
            if not name or name.lower() in seen_names:
                continue
            seen_names.add(name.lower())
            coords = [element.get("lat", lat), element.get("lon", lon)]
            if "center" in element:
                coords = [element["center"]["lat"], element["center"]["lon"]]
            hotels.append({
                "id": element.get("id"),
                "name": name,
                "starRating": get_star_rating(tags),
                "address": format_address(tags),
                "coordinates": coords,
                "amenities": extract_amenities(tags),
                "landmarks": [],
                "ratePlan": {
                    "price": {
                        "current": f"${get_estimated_price(tags)}",
                        "exactCurrent": get_estimated_price(tags)
                    }
                }
            })
        return hotels
    except Exception as e:
        print(f"Error getting hotels from Overpass: {e}")
        return []

def get_star_rating(tags: Dict) -> int:
    """Estimate star rating from OSM tags"""
    if "stars" in tags:
        try:
            return int(tags["stars"])
        except:
            pass
    # Default to 3 stars
    return 3

def format_address(tags: Dict) -> Dict:
    """Format address from OSM tags"""
    address = {}
    if "addr:street" in tags:
        address["streetAddress"] = tags["addr:street"]
    if "addr:city" in tags:
        address["locality"] = tags["addr:city"]
    if "addr:postcode" in tags:
        address["postalCode"] = tags["addr:postcode"]
    return address

def extract_amenities(tags: Dict) -> List[str]:
    """Extract amenities from OSM tags"""
    amenities = []
    if tags.get("internet_access") == "wlan":
        amenities.append("Free WiFi")
    if tags.get("wheelchair") == "yes":
        amenities.append("Wheelchair Accessible")
    if tags.get("air_conditioning") == "yes":
        amenities.append("Air Conditioning")
    if tags.get("swimming_pool") == "yes":
        amenities.append("Swimming Pool")
    if tags.get("restaurant") == "yes":
        amenities.append("Restaurant")
    if tags.get("bar") == "yes":
        amenities.append("Bar")
    if tags.get("parking") == "yes":
        amenities.append("Parking")
    if tags.get("pets") == "yes":
        amenities.append("Pet Friendly")
    return amenities

def get_estimated_price(tags: Dict) -> int:
    """Estimate hotel price based on type and amenities"""
    base_price = 100
    # Adjust based on star rating
    star_rating = get_star_rating(tags)
    base_price += (star_rating - 3) * 30
    
    # Adjust based on amenities
    amenities = extract_amenities(tags)
    if "Swimming Pool" in amenities:
        base_price += 20
    if "Restaurant" in amenities:
        base_price += 15
    if "Spa" in amenities:
        base_price += 25
    
    return max(50, base_price)  # Minimum $50

async def enhance_hotel_data(
    client: httpx.AsyncClient,
    hotels: List[Dict],
    coordinates: Dict[str, float],
    *,
    include_neighborhood: bool = False,
    neighborhood_radius_m: int = 800
) -> List[Dict]:
    """Enhance hotel data with additional information"""
    enhanced_hotels = []
    
    for hotel in hotels:
        try:
            # Add distance from city center
            if "coordinates" in hotel:
                distance = calculate_distance(
                    coordinates["lat"], 
                    coordinates["lon"], 
                    hotel["coordinates"][0], 
                    hotel["coordinates"][1]
                )
                hotel["landmarks"].append({
                    "label": "City center",
                    "distance": f"{round(distance/1000, 1)} km"
                })
                hotel["distanceKm"] = round(distance/1000, 1)
            
            # Wikipedia description + image
            wiki_info = await get_place_info(client, hotel["name"])
            if wiki_info.get("description"):
                hotel["shortDescription"] = wiki_info["description"]
            if wiki_info.get("image"):
                hotel["images"] = [{
                    "id": "wiki-thumb",
                    "url": wiki_info["image"],
                    "thumbnail": wiki_info["image"],
                    "is_placeholder": False
                }]
            else:
                hotel["images"] = []

            # Placeholder gallery (ensures at least 3 images)
            hotel["images"].extend(generate_placeholder_images(hotel["name"]))

            # Price tier & amenity score
            hotel["priceTier"] = classify_price_tier(hotel.get("ratePlan", {}).get("price", {}).get("exactCurrent", 0))
            hotel["amenityScore"] = compute_amenity_score(hotel.get("amenities", []))

            # Map URL
            if "coordinates" in hotel:
                lat_h, lon_h = hotel["coordinates"]
                hotel["mapUrl"] = f"https://www.google.com/maps/search/?api=1&query={lat_h},{lon_h}"

            # Neighborhood context (optional)
            if include_neighborhood and "coordinates" in hotel:
                lat_h, lon_h = hotel["coordinates"]
                hotel["neighborhood"] = await get_neighborhood_context(client, lat_h, lon_h, radius=neighborhood_radius_m)

            # Natural language summary
            hotel["summary"] = generate_hotel_summary(hotel)
            
            enhanced_hotels.append(hotel)
        except Exception as e:
            print(f"Error enhancing hotel data: {e}")
            enhanced_hotels.append(hotel)
    
    return enhanced_hotels

async def get_place_info(client: httpx.AsyncClient, place_name: str) -> Dict[str, Optional[str]]:
    """Get place description + thumbnail image from Wikipedia"""
    key = _wiki_key(place_name)
    cached = _WIKI_CACHE.get(key)
    if cached and (cached.get("description") or cached.get("image")):
        return cached
    result: Dict[str, Optional[str]] = {"description": None, "image": None}
    try:
        response = await client.get(f"{FREE_APIS['WIKIPEDIA']}/{key}")
        if response.status_code == 200:
            data = response.json()
            result["description"] = data.get("extract")
            result["image"] = (data.get("thumbnail") or {}).get("source")
            # Cache only on success with some content
            if result["description"] or result["image"]:
                _WIKI_CACHE[key] = result
                return result
    except Exception as e:
        print(f"Wikipedia info fetch error: {e}")
    # Do not cache empty failure so future attempts can retry
    return result

def generate_placeholder_images(hotel_name: str) -> List[Dict]:
    base_urls = [
        f"https://placehold.co/600x400/4F46E5/FFFFFF?text={hotel_name.replace(' ', '+')}",
        f"https://placehold.co/600x400/7C3AED/FFFFFF?text={hotel_name.replace(' ', '+')}+Exterior",
        f"https://placehold.co/600x400/0D9488/FFFFFF?text={hotel_name.replace(' ', '+')}+Room"
    ]
    return [
        {
            "id": f"placeholder-{i}",
            "url": url,
            "thumbnail": url,
            "is_placeholder": True
        }
        for i, url in enumerate(base_urls)
    ]

def classify_price_tier(price: float) -> str:
    if price < 120:
        return "budget"
    if price < 220:
        return "mid-range"
    return "luxury"

def compute_amenity_score(amenities: List[str]) -> float:
    weights = {
        "Free WiFi": 1.0,
        "Air Conditioning": 0.6,
        "Restaurant": 0.8,
        "Swimming Pool": 1.2,
        "Spa": 1.3,
        "Parking": 0.5,
        "Bar": 0.5,
        "Wheelchair Accessible": 0.7,
        "Pet Friendly": 0.4,
    }
    score = sum(weights.get(a, 0.3) for a in amenities)
    return round(score, 2)

def generate_hotel_summary(hotel: Dict[str, Any]) -> str:
    name = hotel.get("name", "Hotel")
    stars = hotel.get("starRating", 0)
    price = hotel.get("ratePlan", {}).get("price", {}).get("exactCurrent")
    tier = hotel.get("priceTier")
    amenities = ", ".join(hotel.get("amenities", [])[:6])
    distance_landmark = next((l.get("distance") for l in hotel.get("landmarks", []) if l.get("label") == "City center"), None)
    desc = hotel.get("shortDescription")
    prompt = (
        f"Summarize a hotel for travelers in 2 sentences.\n"
        f"Name: {name}\nStars: {stars}\nPrice: {price} ({tier})\nDistance: {distance_landmark}\n"
        f"Amenities: {amenities}\nDescription snippet: {desc}\n"
        "Be neutral, concise, helpful."
    )
    try:
        llm = enhanced_ai_manager.get_llm() if enhanced_ai_manager else None
        if llm and hasattr(llm, "invoke"):
            out = llm.invoke(prompt)
            if isinstance(out, str):
                return out.strip()
            if hasattr(out, "content"):
                return str(out.content).strip()
    except Exception:
        pass
    return (
        f"{name} is a {stars}-star {tier} option {distance_landmark} from the center. "
        f"Amenities include {amenities}. Typical nightly price is ${price}."
    )

def calculate_distance(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Calculate distance between two coordinates in meters"""
    import math
    R = 6371e3  # Earth's radius in meters
    φ1 = math.radians(lat1)
    φ2 = math.radians(lat2)
    Δφ = math.radians(lat2 - lat1)
    Δλ = math.radians(lon2 - lon1)

    a = math.sin(Δφ/2) * math.sin(Δφ/2) + \
        math.cos(φ1) * math.cos(φ2) * \
        math.sin(Δλ/2) * math.sin(Δλ/2)
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1-a))

    return R * c


def _get_distance_km(hotel: Dict[str, Any]) -> Optional[float]:
    if "distanceKm" in hotel:
        return hotel.get("distanceKm")
    # Try to parse from landmarks if present
    for l in hotel.get("landmarks", []) or []:
        if l.get("label") == "City center":
            try:
                return float(str(l.get("distance", "0")).split()[0])
            except Exception:
                return None
    return None


def _tier_order(tier: Optional[str]) -> int:
    order = {"budget": 0, "mid-range": 1, "luxury": 2}
    return order.get((tier or '').lower(), 1)


def sort_hotels(hotels: List[Dict[str, Any]], preferred_tier: Optional[str]) -> List[Dict[str, Any]]:
    """Sort by combined score: amenityScore desc, distance asc, preferred price tier."""
    def score(h: Dict[str, Any]) -> float:
        amen = float(h.get("amenityScore") or 0.0)
        dist = float(_get_distance_km(h) or 0.0)
        tier = h.get("priceTier")
        # Tier bonus
        bonus = 0.0
        if preferred_tier:
            p = (preferred_tier or '').lower()
            if (tier or '').lower() == p:
                bonus = 2.0
            else:
                # Adjacent tiers get small bonus
                if abs(_tier_order(tier) - _tier_order(p)) == 1:
                    bonus = 1.0
        # Higher is better; penalize distance
        return amen + bonus - 0.3 * dist

    return sorted(hotels, key=lambda h: (-score(h), _get_distance_km(h) or 9999.0))


async def get_neighborhood_context(client: httpx.AsyncClient, lat: float, lon: float, *, radius: int = 800) -> Dict[str, int]:
    """Count nearby POIs: cafes, museums, transit within radius (meters)."""
    query = f"""
    [out:json][timeout:25];
    (
      node["amenity"="cafe"](around:{radius},{lat},{lon});
      node["tourism"="museum"](around:{radius},{lat},{lon});
      node["highway"="bus_stop"](around:{radius},{lat},{lon});
      node["public_transport"="station"](around:{radius},{lat},{lon});
      node["railway"="station"](around:{radius},{lat},{lon});
      node["public_transport"="stop_position"](around:{radius},{lat},{lon});
    );
    out body;
    """
    cafes = museums = transit = 0
    try:
        resp = await client.post(FREE_APIS["OVERPASS"], content=query, headers={"Content-Type": "text/plain"})
        if resp.status_code == 200:
            data = resp.json()
            for el in data.get("elements", []):
                tags = el.get("tags", {})
                if tags.get("amenity") == "cafe":
                    cafes += 1
                if tags.get("tourism") == "museum":
                    museums += 1
                if tags.get("highway") == "bus_stop" or tags.get("public_transport") in {"station", "stop_position"} or tags.get("railway") == "station":
                    transit += 1
    except Exception as e:
        print(f"Neighborhood context error: {e}")
    return {"cafes": cafes, "museums": museums, "transit": transit}

def get_fallback_hotels(city: str) -> List[Dict]:
    """Fallback hotels when all APIs fail"""
    return [
        {
            "id": 1,
            "name": f"{city} Central Hotel",
            "starRating": 4,
            "address": {
                "streetAddress": "123 Main Street",
                "locality": city,
                "postalCode": "12345"
            },
            "landmarks": [
                {"label": "City center", "distance": "0.5 km"}
            ],
            "ratePlan": {
                "price": {
                    "current": "$120",
                    "exactCurrent": 120
                }
            },
            "shortDescription": f"A comfortable hotel located in the heart of {city}",
            "amenities": ["Free WiFi", "Restaurant", "Parking"]
        },
        {
            "id": 2,
            "name": f"{city} Garden Inn",
            "starRating": 3,
            "address": {
                "streetAddress": "456 Garden Road",
                "locality": city,
                "postalCode": "12346"
            },
            "landmarks": [
                {"label": "City center", "distance": "1.2 km"}
            ],
            "ratePlan": {
                "price": {
                    "current": "$90",
                    "exactCurrent": 90
                }
            },
            "shortDescription": f"A peaceful hotel surrounded by beautiful gardens in {city}",
            "amenities": ["Free WiFi", "Air Conditioning", "Restaurant"]
        },
        {
            "id": 3,
            "name": f"{city} Business Suites",
            "starRating": 4,
            "address": {
                "streetAddress": "789 Business District",
                "locality": city,
                "postalCode": "12347"
            },
            "landmarks": [
                {"label": "City center", "distance": "0.8 km"}
            ],
            "ratePlan": {
                "price": {
                    "current": "$150",
                    "exactCurrent": 150
                }
            },
            "shortDescription": f"A modern hotel perfect for business travelers in {city}",
            "amenities": ["Free WiFi", "Business Center", "Parking"]
        }
    ]