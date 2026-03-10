"""
LangChain tool definitions for calendar operations.
These tools are used by the parent agents to interact with calendars.
"""

from datetime import datetime, timedelta
from typing import Optional, List, Type, Any
import json
import logging

from langchain_core.tools import BaseTool
from pydantic import BaseModel, Field

from app.mcp.calendar_client import GoogleCalendarMCPClient, MockCalendarClient, CalendarEvent
from app.mcp.travel_client import MockTravelClient, TravelResult, FeasibilityResult

logger = logging.getLogger(__name__)


# Tool input schemas
class ListEventsInput(BaseModel):
    """Input schema for listing calendar events."""
    start_date: str = Field(
        description="Start date in ISO format (YYYY-MM-DDTHH:MM:SS). Defaults to now if not specified."
    )
    end_date: str = Field(
        description="End date in ISO format (YYYY-MM-DDTHH:MM:SS). Defaults to 7 days from start if not specified."
    )
    max_results: int = Field(
        default=20,
        description="Maximum number of events to return (default: 20)"
    )


class CheckAvailabilityInput(BaseModel):
    """Input schema for checking time slot availability."""
    start_time: str = Field(
        description="Start time of the slot to check in ISO format (YYYY-MM-DDTHH:MM:SS)"
    )
    end_time: str = Field(
        description="End time of the slot to check in ISO format (YYYY-MM-DDTHH:MM:SS)"
    )


class CreateEventInput(BaseModel):
    """Input schema for creating a calendar event."""
    title: str = Field(description="Title of the event")
    start_time: str = Field(
        description="Event start time in ISO format (YYYY-MM-DDTHH:MM:SS)"
    )
    end_time: str = Field(
        description="Event end time in ISO format (YYYY-MM-DDTHH:MM:SS)"
    )
    location: Optional[str] = Field(
        default=None,
        description="Location of the event (optional)"
    )
    description: Optional[str] = Field(
        default=None,
        description="Description of the event (optional)"
    )


class FindFreeSlotsInput(BaseModel):
    """Input schema for finding free time slots."""
    date: str = Field(
        description="Date to search for free slots in ISO format (YYYY-MM-DD)"
    )
    duration_minutes: int = Field(
        default=60,
        description="Required duration in minutes (default: 60)"
    )
    start_hour: int = Field(
        default=9,
        description="Start of available hours (default: 9 AM)"
    )
    end_hour: int = Field(
        default=17,
        description="End of available hours (default: 5 PM)"
    )


class ProposeScheduleChangeInput(BaseModel):
    """Input schema for proposing a schedule change to the other parent."""
    proposal_type: str = Field(
        description="Type of proposal: 'swap', 'delegate', 'reschedule', or 'share'"
    )
    event_description: str = Field(
        description="Description of the child-related event being discussed"
    )
    proposed_time: Optional[str] = Field(
        default=None,
        description="Proposed new time in ISO format if rescheduling"
    )
    proposed_responsible_parent: Optional[str] = Field(
        default=None,
        description="Which parent should handle the event: 'parent_a' or 'parent_b'"
    )
    reason: str = Field(
        description="Reason for the proposal"
    )
    flexibility: str = Field(
        default="moderate",
        description="How flexible this proposal is: 'firm', 'moderate', or 'flexible'"
    )


class AcceptProposalInput(BaseModel):
    """Input schema for accepting a proposal."""
    accepted: bool = Field(description="Whether the proposal is accepted")
    counter_proposal: Optional[str] = Field(
        default=None,
        description="Counter-proposal if not accepting (optional)"
    )
    confirmation_details: Optional[str] = Field(
        default=None,
        description="Additional details or confirmation notes"
    )


# Tool implementations
class ListEventsTool(BaseTool):
    """Tool for listing calendar events."""
    name: str = "list_calendar_events"
    description: str = """List events from your calendar within a date range.
    Use this to see what events are scheduled and identify conflicts.
    Returns events with times, titles, locations, flexibility (is_flexible: true means
    the event can be rescheduled), and priority (1-10, where 10 is highest importance).
    Prefer rescheduling flexible, lower-priority events over fixed, high-priority ones."""
    args_schema: Type[BaseModel] = ListEventsInput

    calendar_client: Any = None

    def __init__(self, calendar_client, **kwargs):
        super().__init__(**kwargs)
        self.calendar_client = calendar_client

    async def _arun(
        self,
        start_date: str,
        end_date: str,
        max_results: int = 20
    ) -> str:
        try:
            start = datetime.fromisoformat(start_date.replace("Z", "+00:00"))
            end = datetime.fromisoformat(end_date.replace("Z", "+00:00"))

            events = await self.calendar_client.list_events(
                start_date=start,
                end_date=end,
                max_results=max_results
            )

            if not events:
                return json.dumps({
                    "status": "success",
                    "message": "No events found in the specified range",
                    "events": []
                })

            return json.dumps({
                "status": "success",
                "events": [e.to_dict() for e in events]
            })

        except Exception as e:
            return json.dumps({
                "status": "error",
                "message": str(e)
            })

    def _run(self, *args, **kwargs) -> str:
        import asyncio
        return asyncio.run(self._arun(*args, **kwargs))


class CheckAvailabilityTool(BaseTool):
    """Tool for checking time slot availability."""
    name: str = "check_availability"
    description: str = """Check if a specific time slot is available in your calendar.
    Use this before proposing times for child-related activities.
    Returns whether the slot is free and any conflicting events."""
    args_schema: Type[BaseModel] = CheckAvailabilityInput

    calendar_client: Any = None

    def __init__(self, calendar_client, **kwargs):
        super().__init__(**kwargs)
        self.calendar_client = calendar_client

    async def _arun(self, start_time: str, end_time: str) -> str:
        try:
            start = datetime.fromisoformat(start_time.replace("Z", "+00:00"))
            end = datetime.fromisoformat(end_time.replace("Z", "+00:00"))

            result = await self.calendar_client.check_availability(start, end)
            return json.dumps({
                "status": "success",
                **result
            })

        except Exception as e:
            return json.dumps({
                "status": "error",
                "message": str(e)
            })

    def _run(self, *args, **kwargs) -> str:
        import asyncio
        return asyncio.run(self._arun(*args, **kwargs))


class CreateEventTool(BaseTool):
    """Tool for creating calendar events."""
    name: str = "create_calendar_event"
    description: str = """Create a new event in your calendar.
    Use this to schedule agreed-upon child activities after negotiation.
    Only create events after both parents have agreed on the arrangement."""
    args_schema: Type[BaseModel] = CreateEventInput

    calendar_client: Any = None

    def __init__(self, calendar_client, **kwargs):
        super().__init__(**kwargs)
        self.calendar_client = calendar_client

    async def _arun(
        self,
        title: str,
        start_time: str,
        end_time: str,
        location: Optional[str] = None,
        description: Optional[str] = None
    ) -> str:
        try:
            start = datetime.fromisoformat(start_time.replace("Z", "+00:00"))
            end = datetime.fromisoformat(end_time.replace("Z", "+00:00"))

            event = await self.calendar_client.create_event(
                title=title,
                start_time=start,
                end_time=end,
                location=location,
                description=description
            )

            if event:
                return json.dumps({
                    "status": "success",
                    "message": "Event created successfully",
                    "event": event.to_dict()
                })
            else:
                return json.dumps({
                    "status": "error",
                    "message": "Failed to create event"
                })

        except Exception as e:
            return json.dumps({
                "status": "error",
                "message": str(e)
            })

    def _run(self, *args, **kwargs) -> str:
        import asyncio
        return asyncio.run(self._arun(*args, **kwargs))


class FindFreeSlotsTool(BaseTool):
    """Tool for finding available time slots."""
    name: str = "find_free_slots"
    description: str = """Find available time slots in your calendar for a specific date.
    Use this to identify when you could potentially handle child activities.
    Returns a list of free time periods."""
    args_schema: Type[BaseModel] = FindFreeSlotsInput

    calendar_client: Any = None

    def __init__(self, calendar_client, **kwargs):
        super().__init__(**kwargs)
        self.calendar_client = calendar_client

    async def _arun(
        self,
        date: str,
        duration_minutes: int = 60,
        start_hour: int = 9,
        end_hour: int = 17
    ) -> str:
        try:
            target_date = datetime.fromisoformat(date)

            slots = await self.calendar_client.find_free_slots(
                date=target_date,
                duration_minutes=duration_minutes,
                start_hour=start_hour,
                end_hour=end_hour
            )

            return json.dumps({
                "status": "success",
                "date": date,
                "free_slots": [
                    {
                        "start": s["start"].isoformat(),
                        "end": s["end"].isoformat()
                    }
                    for s in slots
                ]
            })

        except Exception as e:
            return json.dumps({
                "status": "error",
                "message": str(e)
            })

    def _run(self, *args, **kwargs) -> str:
        import asyncio
        return asyncio.run(self._arun(*args, **kwargs))


class ProposeScheduleChangeTool(BaseTool):
    """Tool for proposing schedule changes during negotiation."""
    name: str = "propose_schedule_change"
    description: str = """Propose a schedule change to the other parent's agent.
    Use this to formally suggest who should handle a child activity and when.
    The other parent will respond to your proposal."""
    args_schema: Type[BaseModel] = ProposeScheduleChangeInput

    def _run(
        self,
        proposal_type: str,
        event_description: str,
        reason: str,
        proposed_time: Optional[str] = None,
        proposed_responsible_parent: Optional[str] = None,
        flexibility: str = "moderate"
    ) -> str:
        # This tool is primarily for structuring proposals in the conversation
        # The actual negotiation happens through the message exchange
        proposal = {
            "type": proposal_type,
            "event": event_description,
            "proposed_time": proposed_time,
            "proposed_responsible": proposed_responsible_parent,
            "reason": reason,
            "flexibility": flexibility
        }
        return json.dumps({
            "status": "proposal_made",
            "proposal": proposal,
            "message": f"Proposed {proposal_type} for {event_description}. Awaiting response."
        })

    async def _arun(self, *args, **kwargs) -> str:
        return self._run(*args, **kwargs)


class AcceptProposalTool(BaseTool):
    """Tool for accepting or responding to proposals."""
    name: str = "respond_to_proposal"
    description: str = """Respond to a schedule proposal from the other parent.
    Use this to accept, reject, or counter-propose an arrangement.
    Always provide clear confirmation or alternative suggestions."""
    args_schema: Type[BaseModel] = AcceptProposalInput

    def _run(
        self,
        accepted: bool,
        counter_proposal: Optional[str] = None,
        confirmation_details: Optional[str] = None
    ) -> str:
        if accepted:
            return json.dumps({
                "status": "accepted",
                "message": "Proposal accepted",
                "confirmation": confirmation_details or "Arrangement confirmed"
            })
        else:
            return json.dumps({
                "status": "counter_proposed" if counter_proposal else "rejected",
                "counter_proposal": counter_proposal,
                "message": counter_proposal or "Proposal not accepted"
            })

    async def _arun(self, *args, **kwargs) -> str:
        return self._run(*args, **kwargs)


class CalendarTools:
    """Container for calendar-related tools."""

    def __init__(self, calendar_client):
        """
        Initialize tools with a calendar client.

        Args:
            calendar_client: Either GoogleCalendarMCPClient or MockCalendarClient
        """
        self.calendar_client = calendar_client
        self._tools = None

    def get_tools(self) -> List[BaseTool]:
        """Get all calendar tools."""
        if self._tools is None:
            self._tools = [
                ListEventsTool(calendar_client=self.calendar_client),
                CheckAvailabilityTool(calendar_client=self.calendar_client),
                CreateEventTool(calendar_client=self.calendar_client),
                FindFreeSlotsTool(calendar_client=self.calendar_client),
                ProposeScheduleChangeTool(),
                AcceptProposalTool(),
            ]
        return self._tools


def get_calendar_tools(
    calendar_client=None,
    use_mock: bool = False,
    mock_events: Optional[List[dict]] = None
) -> List[BaseTool]:
    """
    Factory function to get calendar tools.

    Args:
        calendar_client: Existing calendar client to use
        use_mock: If True, use mock client instead of real Google Calendar
        mock_events: Initial events for mock client

    Returns:
        List of calendar tools
    """
    if calendar_client is None:
        if use_mock:
            calendar_client = MockCalendarClient(initial_events=mock_events)
        else:
            calendar_client = GoogleCalendarMCPClient()

    return CalendarTools(calendar_client).get_tools()


# Travel Tool Input Schemas
class CalculateTravelTimeInput(BaseModel):
    """Input schema for travel time calculation."""
    origin: str = Field(
        description="Starting location ID (e.g., 'home_a', 'school', 'hospital')"
    )
    destination: str = Field(
        description="Destination location ID"
    )


class CheckTravelFeasibilityInput(BaseModel):
    """Input schema for checking travel feasibility within a time window."""
    origin: str = Field(
        description="Starting location ID"
    )
    destination: str = Field(
        description="Destination location ID"
    )
    departure_time: str = Field(
        description="When leaving origin in ISO format (YYYY-MM-DDTHH:MM:SS)"
    )
    arrival_deadline: str = Field(
        description="When must arrive at destination in ISO format (YYYY-MM-DDTHH:MM:SS)"
    )


# Travel Tool Implementations
class CalculateTravelTimeTool(BaseTool):
    """Tool for calculating travel time between locations."""
    name: str = "calculate_travel_time"
    description: str = """Calculate travel time between two locations.
    Use this to verify if proposed schedules are logistically feasible.
    Common locations: home_a, home_b, school, soccer_field, hospital, therapist, grandparents.
    Returns travel duration in minutes and distance in kilometers."""
    args_schema: Type[BaseModel] = CalculateTravelTimeInput

    travel_client: Any = None

    def __init__(self, travel_client, **kwargs):
        super().__init__(**kwargs)
        self.travel_client = travel_client

    async def _arun(self, origin: str, destination: str) -> str:
        try:
            result = await self.travel_client.calculate_travel_time(origin, destination)
            return json.dumps({
                "status": "success",
                "origin": origin,
                "destination": destination,
                "duration_minutes": result.duration_mins,
                "distance_km": result.distance_km,
                "is_feasible": result.is_feasible
            })
        except Exception as e:
            return json.dumps({
                "status": "error",
                "message": str(e)
            })

    def _run(self, *args, **kwargs) -> str:
        import asyncio
        return asyncio.run(self._arun(*args, **kwargs))


class CheckTravelFeasibilityTool(BaseTool):
    """Tool for checking if travel is feasible within a time window."""
    name: str = "check_travel_feasibility"
    description: str = """Check if travel between two locations is feasible within a specific time window.
    Use this to verify if a proposed schedule allows enough time for travel.
    Returns whether the travel is feasible and how much buffer time exists."""
    args_schema: Type[BaseModel] = CheckTravelFeasibilityInput

    travel_client: Any = None

    def __init__(self, travel_client, **kwargs):
        super().__init__(**kwargs)
        self.travel_client = travel_client

    async def _arun(
        self,
        origin: str,
        destination: str,
        departure_time: str,
        arrival_deadline: str
    ) -> str:
        try:
            departure = datetime.fromisoformat(departure_time.replace("Z", "+00:00"))
            arrival = datetime.fromisoformat(arrival_deadline.replace("Z", "+00:00"))

            result = await self.travel_client.check_time_feasibility(
                origin=origin,
                destination=destination,
                departure_time=departure,
                arrival_deadline=arrival
            )

            return json.dumps({
                "status": "success",
                "is_feasible": result.is_feasible,
                "travel_time_minutes": result.travel_time_mins,
                "available_time_minutes": result.available_time_mins,
                "buffer_minutes": result.buffer_mins,
                "message": result.message
            })
        except Exception as e:
            return json.dumps({
                "status": "error",
                "message": str(e)
            })

    def _run(self, *args, **kwargs) -> str:
        import asyncio
        return asyncio.run(self._arun(*args, **kwargs))


class TravelTools:
    """Container for travel-related tools."""

    def __init__(self, travel_client: MockTravelClient):
        """
        Initialize tools with a travel client.

        Args:
            travel_client: MockTravelClient instance
        """
        self.travel_client = travel_client
        self._tools = None

    def get_tools(self) -> List[BaseTool]:
        """Get all travel tools."""
        if self._tools is None:
            self._tools = [
                CalculateTravelTimeTool(travel_client=self.travel_client),
                CheckTravelFeasibilityTool(travel_client=self.travel_client),
            ]
        return self._tools


def get_travel_tools(
    travel_client: Optional[MockTravelClient] = None,
    matrix_file: Optional[str] = None
) -> List[BaseTool]:
    """
    Factory function to get travel tools.

    Args:
        travel_client: Existing travel client to use
        matrix_file: Path to JSON file with location matrix

    Returns:
        List of travel tools
    """
    if travel_client is None:
        travel_client = MockTravelClient(matrix_file=matrix_file)

    return TravelTools(travel_client).get_tools()


def get_all_tools(
    calendar_client=None,
    travel_client=None,
    use_mock: bool = True,
    mock_events: Optional[List[dict]] = None,
    matrix_file: Optional[str] = None
) -> List[BaseTool]:
    """
    Factory function to get all tools (calendar + travel).

    Args:
        calendar_client: Existing calendar client to use
        travel_client: Existing travel client to use
        use_mock: If True, use mock clients
        mock_events: Initial events for mock calendar client
        matrix_file: Path to JSON file with location matrix

    Returns:
        List of all tools
    """
    calendar_tools = get_calendar_tools(
        calendar_client=calendar_client,
        use_mock=use_mock,
        mock_events=mock_events
    )

    travel_tools = get_travel_tools(
        travel_client=travel_client,
        matrix_file=matrix_file
    )

    return calendar_tools + travel_tools
