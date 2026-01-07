from fastapi import APIRouter, HTTPException
from fastapi.responses import JSONResponse
from typing import Any, Dict, List
import json
from app.agents.weather_agent import get_current_weather_tool
from app.enhanced_ai_manager import enhanced_ai_manager

router = APIRouter()


@router.get("/current")
def current_weather(location: str):
	"""Enhanced weather endpoint using Nominatim + Open-Meteo via agent tool.

	Vector DB (FAISS) usage removed; advisory generated via lightweight LLM heuristic.
	"""
	try:
		data = json.loads(get_current_weather_tool(location=location, date=None, forecast_days=5))
		curr: Dict[str, Any] = data.get("current_weather", {})
		advisory = None
		try:
			llm = enhanced_ai_manager.get_llm()
			if hasattr(llm, "invoke"):
				prompt = (
					f"Provide a concise (<=20 words) clothing or activity tip for today's weather in {location}. "
					f"Temp: {curr.get('temp')}C, Condition: {curr.get('condition')}"
				)
				resp = llm.invoke(prompt)
				if isinstance(resp, str) and resp.strip():
					advisory = resp.strip()[:160]
		except Exception:
			advisory = None
		alerts: List[str] = data.get("alerts", []) or []
		if advisory:
			alerts.insert(0, advisory)
		data["alerts"] = alerts
		current_temp = curr.get("temp") or curr.get("temperature")
		data["temp_c"] = float(current_temp) if current_temp is not None else None
		data["condition"] = str(curr.get("condition") or curr.get("description") or "")
		return JSONResponse(content=data)
	except Exception as e:
		raise HTTPException(status_code=500, detail=f"Weather lookup failed: {e}")


