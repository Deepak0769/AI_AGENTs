from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from datetime import datetime, timedelta, timezone
from typing import Optional
import re
from app.enhanced_ai_manager import EnhancedAIManager

router = APIRouter()
ai_manager = EnhancedAIManager()

class ScheduleTaskRequest(BaseModel):
	task: str
	date: datetime

class ScheduleTaskResponse(BaseModel):
	task_id: str
	status: str = "scheduled"

class NLPTaskRequest(BaseModel):
	input: str
	user_id: Optional[str] = "user_001"

class ParsedTaskResponse(BaseModel):
	task: str
	date: Optional[str] = None
	time: Optional[str] = None
	priority: str = "medium"
	category: Optional[str] = None
	duration: Optional[int] = 60
	notes: Optional[str] = None
	raw_input: str

@router.post("/schedule-task", response_model=ScheduleTaskResponse)
def schedule_task(req: ScheduleTaskRequest):
	from datetime import timezone
	now = datetime.now(timezone.utc)
	# Make req.date timezone-aware if it isn't
	req_date = req.date if req.date.tzinfo else req.date.replace(tzinfo=timezone.utc)
	if req_date <= now:
		raise HTTPException(status_code=400, detail="Date must be in the future")
	return {"task_id": "tsk_" + str(int(req.date.timestamp())), "status": "scheduled"}

@router.post("/parse-nlp", response_model=ParsedTaskResponse)
async def parse_natural_language_task(req: NLPTaskRequest):
	"""
	Parse natural language task input using AI to extract task details.
	Example inputs:
	- "Schedule a team meeting tomorrow at 3 PM for 2 hours with high priority"
	- "Remind me to call John next Monday at 10 AM"
	- "Book dentist appointment next Friday afternoon"
	"""
	try:
		# Create a prompt for the AI to extract task information
		prompt = f"""Extract task scheduling information from this natural language input: "{req.input}"

Please extract and return ONLY a valid JSON object with these fields (no markdown, no extra text):
- task: brief description of the task
- date: ISO date format (YYYY-MM-DD) or null if not specified
- time: 24-hour format (HH:MM) or null if not specified
- priority: "low", "medium", or "high"
- category: "work", "personal", "health", "learning", "shopping", "travel", "entertainment", or "other"
- duration: estimated duration in minutes (default 60)
- notes: any additional context or null

Current date/time reference: {datetime.now(timezone.utc).isoformat()}

Examples:
Input: "Schedule team meeting tomorrow at 3 PM for 2 hours high priority"
Output: {{"task": "Team meeting", "date": "2025-11-22", "time": "15:00", "priority": "high", "category": "work", "duration": 120, "notes": null}}

Input: "Call John next Monday morning"
Output: {{"task": "Call John", "date": "2025-11-25", "time": "09:00", "priority": "medium", "category": "personal", "duration": 30, "notes": null}}

Now extract from: "{req.input}"
Return ONLY the JSON object:"""

		# Use AI manager to generate response
		response = await ai_manager.generate_response(
			prompt=prompt,
			context="",
			agent_type="task",
			user_id=req.user_id
		)
		
		# Extract JSON from response
		import json
		
		# Try to find JSON in the response
		text = response.get("response", "{}")
		
		# Remove markdown code blocks if present
		text = re.sub(r'```json\s*', '', text)
		text = re.sub(r'```\s*$', '', text)
		text = text.strip()
		
		try:
			parsed_data = json.loads(text)
		except json.JSONDecodeError:
			# Fallback: try to extract JSON from text
			json_match = re.search(r'\{[^{}]*\}', text, re.DOTALL)
			if json_match:
				parsed_data = json.loads(json_match.group())
			else:
				# Fallback to basic parsing
				parsed_data = {
					"task": req.input[:100],
					"date": None,
					"time": None,
					"priority": "medium",
					"category": "other",
					"duration": 60,
					"notes": None
				}
		
		# Ensure all required fields exist
		result = {
			"task": parsed_data.get("task", req.input[:100]),
			"date": parsed_data.get("date"),
			"time": parsed_data.get("time"),
			"priority": parsed_data.get("priority", "medium"),
			"category": parsed_data.get("category", "other"),
			"duration": parsed_data.get("duration", 60),
			"notes": parsed_data.get("notes"),
			"raw_input": req.input
		}
		
		return ParsedTaskResponse(**result)
		
	except Exception as e:
		import logging
		logging.error(f"NLP parsing error: {e}")
		# Return a basic fallback response
		return ParsedTaskResponse(
			task=req.input[:100],
			date=None,
			time=None,
			priority="medium",
			category="other",
			duration=60,
			notes=None,
			raw_input=req.input
		)

