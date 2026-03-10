"""
Google Calendar MCP Client integration.
Connects to the Google Calendar MCP server for real calendar operations.
"""

import asyncio
import json
from typing import Optional, List, Dict, Any
from datetime import datetime, timedelta
from dataclasses import dataclass
import logging

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

logger = logging.getLogger(__name__)


@dataclass
class CalendarEvent:
    """Represents a calendar event."""
    id: str
    title: str
    start_time: datetime
    end_time: datetime
    location: Optional[str] = None
    description: Optional[str] = None
    is_all_day: bool = False
    is_flexible: bool = False
    priority: int = 5

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "title": self.title,
            "start_time": self.start_time.isoformat(),
            "end_time": self.end_time.isoformat(),
            "location": self.location,
            "description": self.description,
            "is_all_day": self.is_all_day,
            "is_flexible": self.is_flexible,
            "priority": self.priority,
        }

    @classmethod
    def from_google_event(cls, event: dict) -> "CalendarEvent":
        """Create CalendarEvent from Google Calendar API response."""
        start = event.get("start", {})
        end = event.get("end", {})

        # Handle all-day events vs timed events
        if "dateTime" in start:
            start_time = datetime.fromisoformat(start["dateTime"].replace("Z", "+00:00"))
            end_time = datetime.fromisoformat(end["dateTime"].replace("Z", "+00:00"))
            is_all_day = False
        else:
            start_time = datetime.fromisoformat(start.get("date", ""))
            end_time = datetime.fromisoformat(end.get("date", ""))
            is_all_day = True

        return cls(
            id=event.get("id", ""),
            title=event.get("summary", "Untitled Event"),
            start_time=start_time,
            end_time=end_time,
            location=event.get("location"),
            description=event.get("description"),
            is_all_day=is_all_day,
        )


class GoogleCalendarMCPClient:
    """
    Client for interacting with Google Calendar via MCP server.

    This client connects to the @anthropic/mcp-server-google-calendar
    and provides methods for common calendar operations.
    """

    def __init__(
        self,
        credentials_path: Optional[str] = None,
        calendar_id: str = "primary"
    ):
        """
        Initialize the Google Calendar MCP client.

        Args:
            credentials_path: Path to Google OAuth credentials file
            calendar_id: Calendar ID to use (default: "primary")
        """
        self.credentials_path = credentials_path
        self.calendar_id = calendar_id
        self._session: Optional[ClientSession] = None
        self._connected = False

    async def connect(self) -> bool:
        """
        Connect to the Google Calendar MCP server.

        Returns:
            True if connection successful, False otherwise
        """
        try:
            # Configure the MCP server parameters
            server_params = StdioServerParameters(
                command="npx",
                args=[
                    "-y",
                    "@anthropic/mcp-server-google-calendar"
                ],
                env={
                    "GOOGLE_CALENDAR_CREDENTIALS": self.credentials_path or "",
                }
            )

            # Create the client connection
            async with stdio_client(server_params) as (read, write):
                async with ClientSession(read, write) as session:
                    self._session = session
                    await session.initialize()
                    self._connected = True
                    logger.info("Connected to Google Calendar MCP server")
                    return True

        except Exception as e:
            logger.error(f"Failed to connect to Google Calendar MCP: {e}")
            self._connected = False
            return False

    async def disconnect(self):
        """Disconnect from the MCP server."""
        self._session = None
        self._connected = False

    @property
    def is_connected(self) -> bool:
        """Check if client is connected."""
        return self._connected and self._session is not None

    async def list_events(
        self,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
        max_results: int = 50
    ) -> List[CalendarEvent]:
        """
        List calendar events within a date range.

        Args:
            start_date: Start of date range (default: now)
            end_date: End of date range (default: 7 days from now)
            max_results: Maximum number of events to return

        Returns:
            List of CalendarEvent objects
        """
        if not self.is_connected:
            raise RuntimeError("Not connected to MCP server")

        start = start_date or datetime.now()
        end = end_date or (start + timedelta(days=7))

        try:
            result = await self._session.call_tool(
                "calendar_list_events",
                arguments={
                    "calendarId": self.calendar_id,
                    "timeMin": start.isoformat() + "Z",
                    "timeMax": end.isoformat() + "Z",
                    "maxResults": max_results,
                    "singleEvents": True,
                    "orderBy": "startTime",
                }
            )

            events = []
            if result and result.content:
                for item in result.content:
                    if hasattr(item, 'text'):
                        data = json.loads(item.text)
                        for event_data in data.get("items", []):
                            events.append(CalendarEvent.from_google_event(event_data))

            return events

        except Exception as e:
            logger.error(f"Error listing events: {e}")
            return []

    async def check_availability(
        self,
        start_time: datetime,
        end_time: datetime
    ) -> Dict[str, Any]:
        """
        Check if a time slot is available.

        Args:
            start_time: Start of time slot to check
            end_time: End of time slot to check

        Returns:
            Dict with availability info
        """
        events = await self.list_events(
            start_date=start_time - timedelta(hours=1),
            end_date=end_time + timedelta(hours=1)
        )

        conflicts = []
        for event in events:
            # Check for overlap
            if event.start_time < end_time and event.end_time > start_time:
                conflicts.append(event.to_dict())

        return {
            "is_available": len(conflicts) == 0,
            "conflicts": conflicts,
            "checked_range": {
                "start": start_time.isoformat(),
                "end": end_time.isoformat(),
            }
        }

    async def create_event(
        self,
        title: str,
        start_time: datetime,
        end_time: datetime,
        location: Optional[str] = None,
        description: Optional[str] = None
    ) -> Optional[CalendarEvent]:
        """
        Create a new calendar event.

        Args:
            title: Event title
            start_time: Event start time
            end_time: Event end time
            location: Event location (optional)
            description: Event description (optional)

        Returns:
            Created CalendarEvent or None if failed
        """
        if not self.is_connected:
            raise RuntimeError("Not connected to MCP server")

        try:
            event_data = {
                "calendarId": self.calendar_id,
                "summary": title,
                "start": {
                    "dateTime": start_time.isoformat(),
                    "timeZone": "UTC",
                },
                "end": {
                    "dateTime": end_time.isoformat(),
                    "timeZone": "UTC",
                },
            }

            if location:
                event_data["location"] = location
            if description:
                event_data["description"] = description

            result = await self._session.call_tool(
                "calendar_create_event",
                arguments=event_data
            )

            if result and result.content:
                for item in result.content:
                    if hasattr(item, 'text'):
                        data = json.loads(item.text)
                        return CalendarEvent.from_google_event(data)

            return None

        except Exception as e:
            logger.error(f"Error creating event: {e}")
            return None

    async def find_free_slots(
        self,
        date: datetime,
        duration_minutes: int = 60,
        start_hour: int = 9,
        end_hour: int = 17
    ) -> List[Dict[str, datetime]]:
        """
        Find available time slots on a given date.

        Args:
            date: Date to search
            duration_minutes: Required slot duration
            start_hour: Start of business hours
            end_hour: End of business hours

        Returns:
            List of available time slots
        """
        day_start = date.replace(hour=start_hour, minute=0, second=0, microsecond=0)
        day_end = date.replace(hour=end_hour, minute=0, second=0, microsecond=0)

        events = await self.list_events(start_date=day_start, end_date=day_end)

        # Sort events by start time
        events.sort(key=lambda e: e.start_time)

        free_slots = []
        current_time = day_start

        for event in events:
            if current_time + timedelta(minutes=duration_minutes) <= event.start_time:
                free_slots.append({
                    "start": current_time,
                    "end": event.start_time,
                })
            if event.end_time > current_time:
                current_time = event.end_time

        # Check remaining time after last event
        if current_time + timedelta(minutes=duration_minutes) <= day_end:
            free_slots.append({
                "start": current_time,
                "end": day_end,
            })

        return free_slots


class MockCalendarClient:
    """
    Mock calendar client for testing without real Google Calendar.
    Uses in-memory storage for events.
    """

    def __init__(self, initial_events: Optional[List[dict]] = None):
        """Initialize with optional seed events."""
        self._events: List[CalendarEvent] = []
        self._connected = True
        self._event_counter = 0

        if initial_events:
            for event_data in initial_events:
                self._add_event_from_dict(event_data)

    def _add_event_from_dict(self, data: dict) -> CalendarEvent:
        """Add an event from dictionary data."""
        self._event_counter += 1
        event = CalendarEvent(
            id=f"mock_{self._event_counter}",
            title=data.get("title", "Untitled"),
            start_time=datetime.fromisoformat(data["start_time"]) if isinstance(data["start_time"], str) else data["start_time"],
            end_time=datetime.fromisoformat(data["end_time"]) if isinstance(data["end_time"], str) else data["end_time"],
            location=data.get("location"),
            description=data.get("description"),
            is_all_day=data.get("is_all_day", False),
            is_flexible=data.get("is_flexible", False),
            priority=data.get("priority", 5),
        )
        self._events.append(event)
        return event

    async def connect(self) -> bool:
        self._connected = True
        return True

    async def disconnect(self):
        self._connected = False

    @property
    def is_connected(self) -> bool:
        return self._connected

    async def list_events(
        self,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
        max_results: int = 50
    ) -> List[CalendarEvent]:
        start = start_date or datetime.now()
        end = end_date or (start + timedelta(days=7))

        filtered = [
            e for e in self._events
            if e.start_time < end and e.end_time > start
        ]
        return sorted(filtered, key=lambda e: e.start_time)[:max_results]

    async def check_availability(
        self,
        start_time: datetime,
        end_time: datetime
    ) -> Dict[str, Any]:
        events = await self.list_events(
            start_date=start_time - timedelta(hours=1),
            end_date=end_time + timedelta(hours=1)
        )

        conflicts = []
        for event in events:
            if event.start_time < end_time and event.end_time > start_time:
                conflicts.append(event.to_dict())

        return {
            "is_available": len(conflicts) == 0,
            "conflicts": conflicts,
            "checked_range": {
                "start": start_time.isoformat(),
                "end": end_time.isoformat(),
            }
        }

    async def create_event(
        self,
        title: str,
        start_time: datetime,
        end_time: datetime,
        location: Optional[str] = None,
        description: Optional[str] = None
    ) -> Optional[CalendarEvent]:
        return self._add_event_from_dict({
            "title": title,
            "start_time": start_time,
            "end_time": end_time,
            "location": location,
            "description": description,
        })

    async def find_free_slots(
        self,
        date: datetime,
        duration_minutes: int = 60,
        start_hour: int = 9,
        end_hour: int = 17
    ) -> List[Dict[str, datetime]]:
        day_start = date.replace(hour=start_hour, minute=0, second=0, microsecond=0)
        day_end = date.replace(hour=end_hour, minute=0, second=0, microsecond=0)

        events = await self.list_events(start_date=day_start, end_date=day_end)
        events.sort(key=lambda e: e.start_time)

        free_slots = []
        current_time = day_start

        for event in events:
            if current_time + timedelta(minutes=duration_minutes) <= event.start_time:
                free_slots.append({
                    "start": current_time,
                    "end": event.start_time,
                })
            if event.end_time > current_time:
                current_time = event.end_time

        if current_time + timedelta(minutes=duration_minutes) <= day_end:
            free_slots.append({
                "start": current_time,
                "end": day_end,
            })

        return free_slots
