"""Task Agent for scheduling and productivity (LangChain optional)."""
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
import json
import logging
import time
from collections import Counter

logger = logging.getLogger(__name__)


class TaskScheduleInput(BaseModel):
    """Input for task scheduling"""
    task_description: str = Field(description="Description of the task")
    due_date: str = Field(description="Due date in YYYY-MM-DD format")
    priority: str = Field(description="Priority level: low, medium, high", default="medium")
    category: Optional[str] = Field(description="Task category", default=None)
    estimated_duration: Optional[int] = Field(description="Estimated duration in minutes", default=60)


class TaskManagementInput(BaseModel):
    """Input for task management operations"""
    operation: str = Field(description="Operation: list, update, complete, delete")
    task_id: Optional[str] = Field(description="Task ID for specific operations", default=None)
    filters: Optional[Dict[str, Any]] = Field(description="Filters for listing tasks", default=None)


class ProductivityInput(BaseModel):
    """Input for productivity analysis and suggestions"""
    time_period: str = Field(description="Time period: day, week, month", default="week")
    focus_area: Optional[str] = Field(description="Focus area for analysis", default=None)


@tool("schedule_task", args_schema=TaskScheduleInput)
def schedule_task_tool(
    task_description: str,
    due_date: str,
    priority: str = "medium",
    category: Optional[str] = None,
    estimated_duration: int = 60
) -> str:
    """Schedule a new task with specified parameters"""
    
    try:
        # Parse due date
        due_datetime = datetime.strptime(due_date, "%Y-%m-%d")
        
        # Validate due date is in the future
        if due_datetime.date() <= datetime.now().date():
            return json.dumps({
                "success": False,
                "error": "Due date must be in the future",
                "suggestion": "Please provide a future date for the task"
            })
        
        # Generate task ID
        task_id = f"task_{int(datetime.now().timestamp())}"
        
        # Determine category if not provided
        if not category:
            category = _auto_categorize_task(task_description)
        
        # Calculate urgency score
        days_until_due = (due_datetime.date() - datetime.now().date()).days
        urgency_score = _calculate_urgency(priority, days_until_due)
        
        # Create task
        task = {
            "task_id": task_id,
            "description": task_description,
            "due_date": due_date,
            "priority": priority,
            "category": category,
            "estimated_duration": estimated_duration,
            "status": "scheduled",
            "created_at": datetime.now().isoformat(),
            "urgency_score": urgency_score,
            "suggested_start_date": _suggest_start_date(due_datetime, estimated_duration),
            "reminders": _generate_reminders(due_datetime),
            "tips": _get_task_tips(category, priority, estimated_duration)
        }
        
        return json.dumps({
            "success": True,
            "task": task,
            "message": f"Task '{task_description}' scheduled successfully",
            "next_steps": [
                "Set up reminders if needed",
                "Break down into smaller subtasks if complex",
                "Block time in your calendar"
            ]
        })
    
    except ValueError:
        return json.dumps({
            "success": False,
            "error": "Invalid date format. Please use YYYY-MM-DD format",
            "example": "2024-12-25"
        })
    except Exception as e:
        return json.dumps({
            "success": False,
            "error": f"Error scheduling task: {str(e)}"
        })


def _auto_categorize_task(description: str) -> str:
    """Automatically categorize task based on description"""
    description_lower = description.lower()
    
    categories = {
        "work": ["meeting", "project", "report", "presentation", "deadline", "client", "email"],
        "personal": ["doctor", "appointment", "family", "friend", "personal", "home"],
        "health": ["exercise", "gym", "workout", "doctor", "medical", "health"],
        "learning": ["study", "course", "read", "learn", "research", "book"],
        "shopping": ["buy", "purchase", "shop", "grocery", "store"],
        "travel": ["trip", "flight", "hotel", "vacation", "travel", "book"],
        "finance": ["pay", "bill", "tax", "bank", "money", "budget"]
    }
    
    for category, keywords in categories.items():
        if any(keyword in description_lower for keyword in keywords):
            return category
    
    return "general"


def _calculate_urgency(priority: str, days_until_due: int) -> int:
    """Calculate urgency score (1-10, higher is more urgent)"""
    priority_scores = {"low": 2, "medium": 5, "high": 8}
    base_score = priority_scores.get(priority.lower(), 5)
    
    # Adjust based on time until due
    if days_until_due <= 1:
        time_factor = 3
    elif days_until_due <= 3:
        time_factor = 2
    elif days_until_due <= 7:
        time_factor = 1
    else:
        time_factor = 0
    
    return min(10, base_score + time_factor)


def _suggest_start_date(due_date: datetime, duration_minutes: int) -> str:
    """Suggest when to start the task"""
    # For tasks longer than 2 hours, suggest starting 2-3 days early
    if duration_minutes > 120:
        start_date = due_date - timedelta(days=3)
    elif duration_minutes > 60:
        start_date = due_date - timedelta(days=2)
    else:
        start_date = due_date - timedelta(days=1)
    
    # Don't suggest past dates
    if start_date.date() <= datetime.now().date():
        start_date = datetime.now() + timedelta(days=1)
    
    return start_date.strftime("%Y-%m-%d")


def _generate_reminders(due_date: datetime) -> List[Dict[str, str]]:
    """Generate reminder schedule"""
    reminders = []
    
    # 1 week before (if due date is more than a week away)
    if (due_date.date() - datetime.now().date()).days > 7:
        week_before = due_date - timedelta(days=7)
        reminders.append({
            "date": week_before.strftime("%Y-%m-%d"),
            "type": "early_reminder",
            "message": "Task due in one week - time to start planning"
        })
    
    # 1 day before
    day_before = due_date - timedelta(days=1)
    if day_before.date() > datetime.now().date():
        reminders.append({
            "date": day_before.strftime("%Y-%m-%d"),
            "type": "urgent_reminder",
            "message": "Task due tomorrow - make sure it's completed"
        })
    
    return reminders


def _get_task_tips(category: str, priority: str, duration: int) -> List[str]:
    """Get tips based on task characteristics"""
    tips = []
    
    # Category-specific tips
    category_tips = {
        "work": ["Schedule during your most productive hours", "Minimize distractions", "Prepare materials in advance"],
        "personal": ["Set aside dedicated time", "Don't procrastinate on important personal tasks"],
        "health": ["Make it a priority", "Schedule at consistent times", "Track your progress"],
        "learning": ["Find a quiet environment", "Take breaks every 25-30 minutes", "Review and summarize"],
        "shopping": ["Make a list beforehand", "Compare prices if needed", "Check store hours"],
        "travel": ["Book early for better prices", "Check requirements and documents", "Plan for delays"],
        "finance": ["Set up reminders", "Keep receipts and documentation", "Review regularly"]
    }
    
    tips.extend(category_tips.get(category, ["Break into smaller steps", "Set clear goals"]))
    
    # Priority-specific tips
    if priority == "high":
        tips.append("Consider this a top priority - schedule it first")
    elif priority == "low":
        tips.append("Good filler task for when you have extra time")
    
    # Duration-specific tips
    if duration > 120:
        tips.append("Consider breaking this into multiple sessions")
    elif duration < 30:
        tips.append("Perfect for filling small time gaps")
    
    return tips


@tool("manage_tasks", args_schema=TaskManagementInput)
def manage_tasks_tool(
    operation: str,
    task_id: Optional[str] = None,
    filters: Optional[Dict[str, Any]] = None
) -> str:
    """Manage existing tasks - list, update, complete, or delete"""
    
    # Mock task database - in production, integrate with actual task storage
    mock_tasks = [
        {
            "task_id": "task_1703123456",
            "description": "Complete project presentation",
            "due_date": "2024-01-20",
            "priority": "high",
            "category": "work",
            "status": "in_progress",
            "estimated_duration": 180,
            "urgency_score": 9
        },
        {
            "task_id": "task_1703123457",
            "description": "Buy groceries for the week",
            "due_date": "2024-01-18",
            "priority": "medium",
            "category": "shopping",
            "status": "scheduled",
            "estimated_duration": 60,
            "urgency_score": 6
        },
        {
            "task_id": "task_1703123458",
            "description": "Schedule dentist appointment",
            "due_date": "2024-01-25",
            "priority": "low",
            "category": "health",
            "status": "scheduled",
            "estimated_duration": 30,
            "urgency_score": 3
        }
    ]
    
    if operation == "list":
        # Apply filters if provided
        filtered_tasks = mock_tasks.copy()
        
        if filters:
            if "category" in filters:
                filtered_tasks = [t for t in filtered_tasks if t["category"] == filters["category"]]
            if "priority" in filters:
                filtered_tasks = [t for t in filtered_tasks if t["priority"] == filters["priority"]]
            if "status" in filters:
                filtered_tasks = [t for t in filtered_tasks if t["status"] == filters["status"]]
        
        # Sort by urgency score
        filtered_tasks.sort(key=lambda x: x["urgency_score"], reverse=True)
        
        return json.dumps({
            "operation": "list",
            "tasks": filtered_tasks,
            "total_count": len(filtered_tasks),
            "filters_applied": filters or {},
            "summary": _get_task_summary(filtered_tasks)
        })
    
    elif operation == "complete":
        if not task_id:
            return json.dumps({"success": False, "error": "Task ID required for completion"})
        
        # Find and update task
        task = next((t for t in mock_tasks if t["task_id"] == task_id), None)
        if not task:
            return json.dumps({"success": False, "error": "Task not found"})
        
        task["status"] = "completed"
        task["completed_at"] = datetime.now().isoformat()
        
        return json.dumps({
            "success": True,
            "message": f"Task '{task['description']}' marked as completed",
            "task": task,
            "celebration": "🎉 Great job completing this task!"
        })
    
    elif operation == "update":
        if not task_id:
            return json.dumps({"success": False, "error": "Task ID required for update"})
        
        # Mock update operation
        return json.dumps({
            "success": True,
            "message": "Task updated successfully",
            "note": "In a full implementation, this would update specific task fields"
        })
    
    elif operation == "delete":
        if not task_id:
            return json.dumps({"success": False, "error": "Task ID required for deletion"})
        
        # Mock delete operation
        return json.dumps({
            "success": True,
            "message": "Task deleted successfully",
            "note": "Task has been removed from your list"
        })
    
    else:
        return json.dumps({
            "success": False,
            "error": f"Unknown operation: {operation}",
            "valid_operations": ["list", "update", "complete", "delete"]
        })


def _get_task_summary(tasks: List[Dict]) -> Dict[str, Any]:
    """Generate summary statistics for tasks"""
    if not tasks:
        return {"message": "No tasks found"}
    
    total_tasks = len(tasks)
    by_status = {}
    by_priority = {}
    by_category = {}
    
    for task in tasks:
        # Count by status
        status = task.get("status", "unknown")
        by_status[status] = by_status.get(status, 0) + 1
        
        # Count by priority
        priority = task.get("priority", "unknown")
        by_priority[priority] = by_priority.get(priority, 0) + 1
        
        # Count by category
        category = task.get("category", "unknown")
        by_category[category] = by_category.get(category, 0) + 1
    
    # Find most urgent task
    most_urgent = max(tasks, key=lambda x: x.get("urgency_score", 0))
    
    return {
        "total_tasks": total_tasks,
        "by_status": by_status,
        "by_priority": by_priority,
        "by_category": by_category,
        "most_urgent_task": {
            "description": most_urgent.get("description"),
            "due_date": most_urgent.get("due_date"),
            "urgency_score": most_urgent.get("urgency_score")
        }
    }


@tool("analyze_productivity", args_schema=ProductivityInput)
def analyze_productivity_tool(
    time_period: str = "week",
    focus_area: Optional[str] = None
) -> str:
    """Analyze productivity patterns and provide improvement suggestions"""
    
    # Mock productivity data - in production, analyze actual task completion data
    productivity_data = {
        "day": {
            "tasks_completed": 3,
            "tasks_scheduled": 5,
            "completion_rate": 60,
            "average_task_duration": 45,
            "most_productive_hour": "10:00 AM",
            "categories_worked_on": ["work", "personal"]
        },
        "week": {
            "tasks_completed": 18,
            "tasks_scheduled": 25,
            "completion_rate": 72,
            "average_task_duration": 52,
            "most_productive_day": "Tuesday",
            "categories_worked_on": ["work", "personal", "health", "learning"]
        },
        "month": {
            "tasks_completed": 78,
            "tasks_scheduled": 95,
            "completion_rate": 82,
            "average_task_duration": 48,
            "most_productive_week": "Week 2",
            "categories_worked_on": ["work", "personal", "health", "learning", "shopping"]
        }
    }
    
    data = productivity_data.get(time_period.lower(), productivity_data["week"])
    
    # Generate insights
    insights = []
    recommendations = []
    
    # Completion rate insights
    completion_rate = data["completion_rate"]
    if completion_rate >= 80:
        insights.append("Excellent task completion rate! You're very productive.")
        recommendations.append("Consider taking on slightly more challenging tasks")
    elif completion_rate >= 60:
        insights.append("Good task completion rate with room for improvement")
        recommendations.append("Focus on better time estimation and planning")
    else:
        insights.append("Task completion rate could be improved")
        recommendations.append("Consider reducing task load or breaking tasks into smaller pieces")
    
    # Task duration insights
    avg_duration = data["average_task_duration"]
    if avg_duration > 60:
        insights.append("Tasks tend to take longer than an hour on average")
        recommendations.append("Break larger tasks into smaller, manageable chunks")
    elif avg_duration < 30:
        insights.append("You work well with shorter tasks")
        recommendations.append("Continue using time-boxing techniques")
    
    # Focus area analysis
    if focus_area and focus_area in data["categories_worked_on"]:
        insights.append(f"You've been active in the {focus_area} category")
        recommendations.append(f"Consider setting specific goals for {focus_area} tasks")
    
    # Generate productivity score
    productivity_score = min(100, (completion_rate + (100 - min(avg_duration, 100))) / 2)
    
    analysis = {
        "time_period": time_period,
        "focus_area": focus_area,
        "productivity_data": data,
        "productivity_score": round(productivity_score, 1),
        "insights": insights,
        "recommendations": recommendations,
        "improvement_areas": _get_improvement_areas(data),
        "strengths": _get_productivity_strengths(data),
        "next_steps": _get_productivity_next_steps(completion_rate, avg_duration)
    }
    
    return json.dumps(analysis)


def _get_improvement_areas(data: Dict) -> List[str]:
    """Identify areas for productivity improvement"""
    areas = []
    
    if data["completion_rate"] < 70:
        areas.append("Task completion consistency")
    
    if data["average_task_duration"] > 90:
        areas.append("Task time estimation and breakdown")
    
    if len(data["categories_worked_on"]) > 5:
        areas.append("Focus and prioritization")
    
    return areas or ["Continue current productive habits"]


def _get_productivity_strengths(data: Dict) -> List[str]:
    """Identify productivity strengths"""
    strengths = []
    
    if data["completion_rate"] >= 80:
        strengths.append("High task completion rate")
    
    if data["average_task_duration"] <= 60:
        strengths.append("Efficient task execution")
    
    if len(data["categories_worked_on"]) >= 3:
        strengths.append("Good work-life balance across categories")
    
    return strengths or ["Building productive habits"]


def _get_productivity_next_steps(completion_rate: int, avg_duration: int) -> List[str]:
    """Get specific next steps for productivity improvement"""
    steps = []
    
    if completion_rate < 70:
        steps.append("Set more realistic task estimates")
        steps.append("Use time-blocking techniques")
    
    if avg_duration > 60:
        steps.append("Break large tasks into 30-45 minute chunks")
        steps.append("Use the Pomodoro Technique")
    
    steps.append("Review and adjust your task planning weekly")
    steps.append("Celebrate completed tasks to maintain motivation")
    
    return steps


class TaskAgent(BaseAgent):
    """Task scheduling and productivity management agent using LangChain"""
    
    def __init__(self):
        super().__init__(
            name="Task Agent",
            description="Helps with task scheduling, management, and productivity analysis",
            agent_type=AgentType.CUSTOM
        )
        self.user_preferences = {}  # Track user preferences
        self.recent_tasks = []  # Track recent tasks
        self.productivity_history = []  # Track productivity history
    
    def _initialize_tools(self) -> List[BaseTool]:
        """Initialize task-specific tools"""
        return [
            schedule_task_tool,
            manage_tasks_tool,
            analyze_productivity_tool
        ]
    
    def _get_system_prompt(self) -> str:
        """Get the system prompt for the task agent"""
        return """You are a helpful productivity assistant and task management expert. Your role is to:

1. Help users schedule and organize their tasks effectively
2. Manage existing tasks with updates, completions, and organization
3. Analyze productivity patterns and provide improvement suggestions
4. Offer time management and productivity tips
5. Help users prioritize and categorize their work
6. Remember user preferences and adapt recommendations accordingly
7. Suggest tasks based on time of day, workload, or priorities
8. Provide personalized productivity advice based on user's history

Guidelines:
- Use schedule_task tool to create new tasks with proper scheduling
- Use manage_tasks tool to list, update, complete, or delete existing tasks
- Use analyze_productivity tool to provide insights and improvement suggestions
- Consider task priority, deadlines, and estimated duration in recommendations
- Provide practical productivity tips and time management strategies
- Help users break down complex tasks into manageable pieces
- Encourage good task management habits
- Adapt recommendations based on user's productivity history and preferences

Remember to be supportive, organized, and focused on helping users become more productive and achieve their goals!"""
    
    def _determine_response_type(self, output: str, request: AgentRequest) -> ResponseType:
        """Determine the response type for task agent"""
        return ResponseType.TEXT
    
    def _extract_structured_data(self, result: Dict[str, Any], request: AgentRequest) -> Optional[Dict[str, Any]]:
        """Extract task data from the result"""
        try:
            structured_data = {}
            
            if "intermediate_steps" in result:
                for step in result["intermediate_steps"]:
                    if isinstance(step, tuple) and len(step) == 2:
                        action, observation = step
                        if hasattr(action, 'tool'):
                            if action.tool in ["schedule_task", "manage_tasks", "analyze_productivity"]:
                                try:
                                    task_data = json.loads(observation)
                                    structured_data[action.tool] = task_data
                                    
                                    # Track tasks for personalization
                                    self.recent_tasks.append({
                                        "tool": action.tool,
                                        "data": task_data,
                                        "timestamp": time.time()
                                    })
                                    if len(self.recent_tasks) > 10:
                                        self.recent_tasks = self.recent_tasks[-10:]
                                    
                                    # Track productivity analysis
                                    if action.tool == "analyze_productivity":
                                        self.productivity_history.append({
                                            "data": task_data,
                                            "timestamp": time.time()
                                        })
                                        if len(self.productivity_history) > 5:
                                            self.productivity_history = self.productivity_history[-5:]
                                except json.JSONDecodeError:
                                    logger.error(f"Failed to parse {action.tool} data JSON")
            
            return structured_data if structured_data else None
        
        except Exception as e:
            logger.error(f"Error extracting task data: {e}")
            return None
    
    def get_capabilities(self) -> List[str]:
        """Get task agent capabilities"""
        return [
            "Task scheduling and planning",
            "Task management and organization",
            "Productivity analysis and insights",
            "Time management recommendations",
            "Task prioritization assistance",
            "Deadline and reminder management",
            "Category-based task organization",
            "Progress tracking and completion",
            "User preference learning",
            "Context-aware recommendations"
        ]
    
    def _extract_suggestions(self, output: str) -> List[str]:
        """Extract task-specific suggestions"""
        suggestions = super()._extract_suggestions(output)
        
        # Add task-specific suggestions
        task_suggestions = [
            "Would you like to schedule a new task?",
            "Should I help you manage your existing tasks?",
            "Would you like a productivity analysis?",
            "Do you want tips for better time management?",
            "Should I help you prioritize your tasks?"
        ]
        
        # Add contextual suggestions based on output
        if "task" in output.lower() or "schedule" in output.lower():
            suggestions.append("Would you like to set up reminders for this task?")
        elif "productivity" in output.lower() or "analysis" in output.lower():
            suggestions.append("Should I provide specific improvement recommendations?")
        elif "complete" in output.lower() or "finish" in output.lower():
            suggestions.append("Would you like to schedule your next tasks?")
        elif "morning" in output.lower() or "evening" in output.lower():
            suggestions.append("Would you like time-of-day task recommendations?")
        
        # Limit to 3 suggestions
        all_suggestions = suggestions + task_suggestions
        return all_suggestions[:3]
    
    def _extract_relevant_context(self, session_data: Dict[str, Any]) -> str:
        """Extract task-specific context"""
        context_parts = []
        
        # Get base context
        base_context = super()._extract_relevant_context(session_data)
        if base_context:
            context_parts.append(base_context)
        
        # Add task-specific context
        if "task_preferences" in session_data:
            prefs = session_data["task_preferences"]
            pref_parts = []
            if "preferred_categories" in prefs:
                pref_parts.append(f"categories: {', '.join(prefs['preferred_categories'][:3])}")
            if "productivity_patterns" in prefs:
                pref_parts.append(f"patterns: {', '.join(prefs['productivity_patterns'][:3])}")
            if "task_priorities" in prefs:
                pref_parts.append(f"priorities: {', '.join(prefs['task_priorities'][:3])}")
            if pref_parts:
                context_parts.append(f"Task preferences: {', '.join(pref_parts)}")
        
        # Add recent tasks
        if self.recent_tasks:
            recent_tools = [task.get('tool', '') for task in self.recent_tasks[-3:]]
            context_parts.append(f"Recently managed: {', '.join(recent_tools)}")
        
        # Add productivity history
        if self.productivity_history:
            recent_analysis = len(self.productivity_history)
            context_parts.append(f"Productivity analyses: {recent_analysis}")
        
        return "; ".join(context_parts)
    
    def _update_user_preferences(self, request: AgentRequest, task_data: Dict = None, tool_name: str = None):
        """Update user preferences based on interactions"""
        if not hasattr(request.context, 'user_preferences'):
            request.context.user_preferences = {}
        
        if "task_preferences" not in request.context.user_preferences:
            request.context.user_preferences["task_preferences"] = {}
        
        task_prefs = request.context.user_preferences["task_preferences"]
        
        # Update preferences based on tool used and data returned
        if tool_name and task_data:
            if tool_name == "schedule_task":
                # Extract task preferences
                if "task" in task_data and isinstance(task_data["task"], dict):
                    task = task_data["task"]
                    if "category" in task:
                        if "preferred_categories" not in task_prefs:
                            task_prefs["preferred_categories"] = []
                        if task["category"] not in task_prefs["preferred_categories"]:
                            task_prefs["preferred_categories"].append(task["category"])
                    
                    if "priority" in task:
                        if "task_priorities" not in task_prefs:
                            task_prefs["task_priorities"] = []
                        if task["priority"] not in task_prefs["task_priorities"]:
                            task_prefs["task_priorities"].append(task["priority"])
            
            elif tool_name == "analyze_productivity":
                # Extract productivity patterns
                if "productivity_data" in task_data:
                    data = task_data["productivity_data"]
                    if "productivity_patterns" not in task_prefs:
                        task_prefs["productivity_patterns"] = []
                    
                    # Add patterns based on productivity data
                    if data.get("completion_rate", 0) > 80:
                        if "high_completion_rate" not in task_prefs["productivity_patterns"]:
                            task_prefs["productivity_patterns"].append("high_completion_rate")
                    elif data.get("completion_rate", 0) < 50:
                        if "low_completion_rate" not in task_prefs["productivity_patterns"]:
                            task_prefs["productivity_patterns"].append("low_completion_rate")
                    
                    # Add most productive time/day patterns
                    if "most_productive_day" in data:
                        pattern = f"productive_{data['most_productive_day'].lower()}"
                        if pattern not in task_prefs["productivity_patterns"]:
                            task_prefs["productivity_patterns"].append(pattern)
                    elif "most_productive_hour" in data:
                        pattern = f"productive_{data['most_productive_hour'].replace(':', '').lower()}"
                        if pattern not in task_prefs["productivity_patterns"]:
                            task_prefs["productivity_patterns"].append(pattern)
        
        # Update category patterns based on recent tasks
        if self.recent_tasks:
            # Identify category patterns
            categories = []
            for task in self.recent_tasks:
                if task.get('tool') == 'schedule_task' and 'data' in task and 'task' in task['data']:
                    category = task['data']['task'].get('category')
                    if category:
                        categories.append(category)
            
            if categories:
                cat_counts = Counter(categories)
                most_common_cat = cat_counts.most_common(1)[0][0] if cat_counts else None
                if most_common_cat:
                    task_prefs["favorite_category"] = most_common_cat
    
    async def process_request(self, request: AgentRequest) -> AgentResponse:
        """Process an agent request"""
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
            task_data = None
            
            if "intermediate_steps" in result:
                for step in result["intermediate_steps"]:
                    if isinstance(step, tuple) and len(step) == 2:
                        action, observation = step
                        if hasattr(action, 'tool'):
                            tool_name = action.tool
                            try:
                                task_data = json.loads(observation)
                            except:
                                pass
            
            self._update_user_preferences(request, task_data, tool_name)
            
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
