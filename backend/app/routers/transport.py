"""Transport recommendation endpoints."""
from __future__ import annotations

from typing import Any, Dict, List, Tuple
import logging
from dataclasses import asdict

from fastapi import APIRouter, Body, HTTPException, Query
from pydantic import BaseModel

from app.transport.service import transport_service
from app.services.transport_nlp import transport_nlp_processor
from app.enhanced_ai_manager import enhanced_ai_manager

logger = logging.getLogger(__name__)

router = APIRouter(tags=["transport"])


class TransportQueryRequest(BaseModel):
    query: str


@router.get("/geocode", response_model=Dict[str, Any])
async def geocode(query: str = Query(..., min_length=3)) -> Dict[str, Any]:
    result = await transport_service.geocode(query)
    if not result:
        raise HTTPException(status_code=404, detail="No results")
    # Convert GeocodeResult dataclass to dict
    return {
        "result": {
            "lat": result.lat,
            "lng": result.lng,
            "display_name": result.display_name
        }
    }


@router.get("/routes", response_model=Dict[str, List[Dict[str, Any]]])
async def routes(
    origin_lat: float,
    origin_lng: float,
    dest_lat: float,
    dest_lng: float,
    depart_at: str | None = Query(None, description="ISO timestamp"),
    preference: str = Query("fastest", regex="^(fastest|cheapest|comfortable)$"),
) -> Dict[str, List[Dict[str, Any]]]:
    origin: Tuple[float, float] = (origin_lat, origin_lng)
    destination: Tuple[float, float] = (dest_lat, dest_lng)
    candidates = await transport_service.routes(origin, destination, depart_at, preference)
    if not candidates:
        raise HTTPException(status_code=404, detail="No routes found")
    return {"routes": candidates}


@router.post("/feedback", status_code=200)
async def feedback(data: Dict[str, Any] = Body(...)) -> Dict[str, str]:
    required = {"route_id", "rating"}
    if missing := required - set(data):
        raise HTTPException(status_code=400, detail=f"Missing fields: {', '.join(sorted(missing))}")
    transport_service.record_feedback(data)
    return {"status": "success", "message": "Feedback recorded"}


@router.post("/query", response_model=Dict[str, Any])
async def query_transport(request: TransportQueryRequest) -> Dict[str, Any]:
    """
    Process natural language transport query
    Example: "recommend transport from Bangalore to Mysore with minimal cost"
    """
    try:
        logger.info(f"Received transport query: {request.query}")
        
        # Initialize NLP processor with LLM if not already done
        if not transport_nlp_processor.llm:
            llm = enhanced_ai_manager.get_llm()
            if not llm:
                raise HTTPException(
                    status_code=503,
                    detail="LLM service unavailable. Please ensure Gemini API is configured (GOOGLE_API_KEY)."
                )
            transport_nlp_processor.llm = llm
            logger.info("Transport NLP processor initialized with LLM")
        
        # Process the natural language query
        logger.info("Processing query with NLP...")
        query_params = transport_nlp_processor.process_query(request.query)
        logger.info(f"Extracted parameters: {query_params}")
        
        # Validate we have origin and destination
        if not query_params.get("origin") or not query_params.get("destination"):
            raise HTTPException(
                status_code=400,
                detail="Could not extract origin and destination from query. Please specify 'from [origin] to [destination]'"
            )
        
        # Geocode origin
        logger.info(f"Geocoding origin: {query_params['origin']}")
        origin_result = await transport_service.geocode(query_params["origin"])
        if not origin_result:
            raise HTTPException(
                status_code=404,
                detail=f"Could not find location: {query_params['origin']}"
            )
        logger.info(f"Origin geocoded: {origin_result.display_name} at ({origin_result.lat}, {origin_result.lng})")
        
        # Geocode destination
        logger.info(f"Geocoding destination: {query_params['destination']}")
        dest_result = await transport_service.geocode(query_params["destination"])
        if not dest_result:
            raise HTTPException(
                status_code=404,
                detail=f"Could not find location: {query_params['destination']}"
            )
        logger.info(f"Destination geocoded: {dest_result.display_name} at ({dest_result.lat}, {dest_result.lng})")
        
        # Get routes (GeocodeResult is a dataclass, use dot notation)
        origin_coords: Tuple[float, float] = (origin_result.lat, origin_result.lng)
        dest_coords: Tuple[float, float] = (dest_result.lat, dest_result.lng)
        
        logger.info(f"Fetching routes from {origin_coords} to {dest_coords} with preference: {query_params.get('preference', 'fastest')}")
        routes = await transport_service.routes(
            origin_coords,
            dest_coords,
            query_params.get("depart_at"),
            query_params.get("preference", "fastest")
        )
        logger.info(f"Found {len(routes) if routes else 0} routes")
        
        if not routes:
            # If no routes found, provide a helpful message using LLM
            logger.warning(f"No routes found from {query_params['origin']} to {query_params['destination']}")
            
            # Generate a helpful response even without routes
            no_routes_summary = (
                f"I couldn't find available public transport routes from {query_params['origin']} to {query_params['destination']}. "
                f"This could be because:\n"
                f"1. The locations are in different regions without direct connections\n"
                f"2. Public transport data is not available for this route\n"
                f"3. The route might require private transport (taxi/car)\n\n"
                f"Suggestion: Try searching for routes between major cities or check alternative transport options."
            )
            
            return {
                "query": request.query,
                "origin": {
                    "name": query_params["origin"],
                    "coordinates": {"lat": origin_result.lat, "lng": origin_result.lng}
                },
                "destination": {
                    "name": query_params["destination"],
                    "coordinates": {"lat": dest_result.lat, "lng": dest_result.lng}
                },
                "preference": query_params.get("preference", "fastest"),
                "routes": [],
                "summary": no_routes_summary
            }
        
        # Generate natural language summary using LLM
        logger.info("Generating AI summary...")
        summary = transport_nlp_processor.generate_route_summary(routes, query_params)
        logger.info("AI summary generated successfully")
        
        # Convert dataclass routes to dictionaries for JSON serialization
        routes_dict = [asdict(route) for route in routes]
        
        return {
            "query": request.query,
            "origin": {
                "name": query_params["origin"],
                "coordinates": {"lat": origin_result.lat, "lng": origin_result.lng}
            },
            "destination": {
                "name": query_params["destination"],
                "coordinates": {"lat": dest_result.lat, "lng": dest_result.lng}
            },
            "preference": query_params.get("preference", "fastest"),
            "routes": routes_dict,
            "summary": summary
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error processing transport query: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Error processing query: {str(e)}")

