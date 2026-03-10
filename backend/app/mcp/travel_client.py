"""
Mock Travel/Maps Client for calculating travel times between locations.
Uses predefined distance matrix for deterministic, reproducible research results.
"""

import json
import logging
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Any

logger = logging.getLogger(__name__)


@dataclass
class TravelResult:
    """Result of a travel time calculation."""
    origin: str
    destination: str
    duration_mins: int
    distance_km: float
    is_feasible: bool = True

    def to_dict(self) -> dict:
        return {
            "origin": self.origin,
            "destination": self.destination,
            "duration_minutes": self.duration_mins,
            "distance_km": self.distance_km,
            "is_feasible": self.is_feasible,
        }


@dataclass
class FeasibilityResult:
    """Result of a time feasibility check."""
    is_feasible: bool
    travel_time_mins: int
    available_time_mins: float
    buffer_mins: float
    message: str = ""

    def to_dict(self) -> dict:
        return {
            "is_feasible": self.is_feasible,
            "travel_time_minutes": self.travel_time_mins,
            "available_time_minutes": self.available_time_mins,
            "buffer_minutes": self.buffer_mins,
            "message": self.message,
        }


@dataclass
class Location:
    """Represents a location in the system."""
    id: str
    name: str
    location_type: str  # residence, school, activity, medical, family, work

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "type": self.location_type,
        }


class MockTravelClient:
    """
    Mock travel/maps client using predefined distance matrix.
    Provides deterministic results for reproducible research.

    This client simulates travel time calculations without requiring
    actual Google Maps API calls, ensuring:
    - Reproducibility across experiment runs
    - No API costs or rate limits
    - Consistent results for ablation studies
    """

    # Default location matrix for common co-parenting scenarios
    DEFAULT_LOCATION_MATRIX: Dict[Tuple[str, str], Dict[str, Any]] = {
        # Between homes
        ("home_a", "home_b"): {"distance_km": 15.0, "duration_mins": 25},

        # Parent A home to locations
        ("home_a", "school"): {"distance_km": 5.0, "duration_mins": 12},
        ("home_a", "soccer_field"): {"distance_km": 8.0, "duration_mins": 15},
        ("home_a", "hospital"): {"distance_km": 20.0, "duration_mins": 30},
        ("home_a", "therapist"): {"distance_km": 10.0, "duration_mins": 18},
        ("home_a", "grandparents"): {"distance_km": 25.0, "duration_mins": 35},
        ("home_a", "dance_studio"): {"distance_km": 6.0, "duration_mins": 14},
        ("home_a", "swimming_pool"): {"distance_km": 7.0, "duration_mins": 15},
        ("home_a", "work_a"): {"distance_km": 12.0, "duration_mins": 22},
        ("home_a", "pediatrician"): {"distance_km": 8.0, "duration_mins": 16},
        ("home_a", "dentist"): {"distance_km": 9.0, "duration_mins": 17},

        # Parent B home to locations
        ("home_b", "school"): {"distance_km": 12.0, "duration_mins": 20},
        ("home_b", "soccer_field"): {"distance_km": 10.0, "duration_mins": 18},
        ("home_b", "hospital"): {"distance_km": 18.0, "duration_mins": 28},
        ("home_b", "therapist"): {"distance_km": 15.0, "duration_mins": 25},
        ("home_b", "grandparents"): {"distance_km": 30.0, "duration_mins": 40},
        ("home_b", "dance_studio"): {"distance_km": 11.0, "duration_mins": 19},
        ("home_b", "swimming_pool"): {"distance_km": 9.0, "duration_mins": 17},
        ("home_b", "work_b"): {"distance_km": 10.0, "duration_mins": 20},
        ("home_b", "pediatrician"): {"distance_km": 12.0, "duration_mins": 22},
        ("home_b", "dentist"): {"distance_km": 14.0, "duration_mins": 24},

        # Between activity locations
        ("school", "soccer_field"): {"distance_km": 3.0, "duration_mins": 8},
        ("school", "dance_studio"): {"distance_km": 4.0, "duration_mins": 10},
        ("school", "swimming_pool"): {"distance_km": 5.0, "duration_mins": 12},
        ("school", "therapist"): {"distance_km": 8.0, "duration_mins": 15},
        ("school", "pediatrician"): {"distance_km": 6.0, "duration_mins": 13},

        # Activity to activity
        ("soccer_field", "dance_studio"): {"distance_km": 5.0, "duration_mins": 12},
        ("soccer_field", "swimming_pool"): {"distance_km": 4.0, "duration_mins": 10},
        ("dance_studio", "swimming_pool"): {"distance_km": 3.0, "duration_mins": 8},

        # Medical locations
        ("hospital", "therapist"): {"distance_km": 5.0, "duration_mins": 12},
        ("hospital", "pediatrician"): {"distance_km": 3.0, "duration_mins": 8},
        ("therapist", "pediatrician"): {"distance_km": 4.0, "duration_mins": 10},
    }

    # Default locations
    DEFAULT_LOCATIONS: List[Dict[str, str]] = [
        {"id": "home_a", "name": "Parent A's Home", "type": "residence"},
        {"id": "home_b", "name": "Parent B's Home", "type": "residence"},
        {"id": "school", "name": "Lincoln Elementary School", "type": "school"},
        {"id": "soccer_field", "name": "City Soccer Complex", "type": "activity"},
        {"id": "dance_studio", "name": "Creative Dance Academy", "type": "activity"},
        {"id": "swimming_pool", "name": "Community Aquatic Center", "type": "activity"},
        {"id": "hospital", "name": "General Hospital", "type": "medical"},
        {"id": "therapist", "name": "Child Therapy Center", "type": "medical"},
        {"id": "pediatrician", "name": "Pediatric Care Clinic", "type": "medical"},
        {"id": "dentist", "name": "Family Dental Office", "type": "medical"},
        {"id": "grandparents", "name": "Grandparents' House", "type": "family"},
        {"id": "work_a", "name": "Parent A's Workplace", "type": "work"},
        {"id": "work_b", "name": "Parent B's Workplace", "type": "work"},
    ]

    def __init__(
        self,
        location_matrix: Optional[Dict[Tuple[str, str], Dict[str, Any]]] = None,
        locations: Optional[List[Dict[str, str]]] = None,
        matrix_file: Optional[str] = None
    ):
        """
        Initialize the mock travel client.

        Args:
            location_matrix: Custom distance matrix (origin, dest) -> {distance_km, duration_mins}
            locations: List of location definitions
            matrix_file: Path to JSON file with matrix data
        """
        self._connected = True

        # Load from file if provided
        if matrix_file:
            self._load_from_file(matrix_file)
        else:
            self._location_matrix = location_matrix or self.DEFAULT_LOCATION_MATRIX.copy()
            self._locations = {
                loc["id"]: Location(
                    id=loc["id"],
                    name=loc["name"],
                    location_type=loc["type"]
                )
                for loc in (locations or self.DEFAULT_LOCATIONS)
            }

    def _load_from_file(self, filepath: str) -> None:
        """Load location matrix from JSON file."""
        try:
            with open(filepath, 'r') as f:
                data = json.load(f)

            # Parse locations
            self._locations = {
                loc["id"]: Location(
                    id=loc["id"],
                    name=loc["name"],
                    location_type=loc["type"]
                )
                for loc in data.get("locations", [])
            }

            # Parse travel times
            self._location_matrix = {}
            for entry in data.get("travel_times", []):
                key = (entry["from"], entry["to"])
                self._location_matrix[key] = {
                    "distance_km": entry["distance_km"],
                    "duration_mins": entry["duration_mins"]
                }

            logger.info(f"Loaded {len(self._locations)} locations and {len(self._location_matrix)} routes from {filepath}")

        except Exception as e:
            logger.error(f"Failed to load matrix file: {e}")
            # Fall back to defaults
            self._location_matrix = self.DEFAULT_LOCATION_MATRIX.copy()
            self._locations = {
                loc["id"]: Location(id=loc["id"], name=loc["name"], location_type=loc["type"])
                for loc in self.DEFAULT_LOCATIONS
            }

    async def connect(self) -> bool:
        """Mock connection (always succeeds)."""
        self._connected = True
        return True

    async def disconnect(self) -> None:
        """Mock disconnection."""
        self._connected = False

    @property
    def is_connected(self) -> bool:
        """Check if client is connected."""
        return self._connected

    def get_locations(self) -> List[Location]:
        """Get all known locations."""
        return list(self._locations.values())

    def get_location(self, location_id: str) -> Optional[Location]:
        """Get a specific location by ID."""
        return self._locations.get(location_id.lower())

    async def calculate_travel_time(
        self,
        origin: str,
        destination: str
    ) -> TravelResult:
        """
        Calculate travel time between two locations.

        Args:
            origin: Origin location ID (e.g., 'home_a', 'school')
            destination: Destination location ID

        Returns:
            TravelResult with duration and distance
        """
        origin_lower = origin.lower().replace(" ", "_").replace("'", "")
        dest_lower = destination.lower().replace(" ", "_").replace("'", "")

        # Try direct lookup
        key = (origin_lower, dest_lower)
        reverse_key = (dest_lower, origin_lower)

        if key in self._location_matrix:
            data = self._location_matrix[key]
        elif reverse_key in self._location_matrix:
            data = self._location_matrix[reverse_key]
        else:
            # Default for unknown location pairs
            # Estimate based on typical suburban distances
            logger.warning(f"Unknown route: {origin} -> {destination}, using default")
            data = {"distance_km": 10.0, "duration_mins": 20}

        return TravelResult(
            origin=origin,
            destination=destination,
            duration_mins=data["duration_mins"],
            distance_km=data["distance_km"],
            is_feasible=True
        )

    async def check_time_feasibility(
        self,
        origin: str,
        destination: str,
        departure_time: datetime,
        arrival_deadline: datetime
    ) -> FeasibilityResult:
        """
        Check if travel between locations is feasible within a time window.

        Args:
            origin: Starting location
            destination: Target location
            departure_time: When leaving origin
            arrival_deadline: When must arrive at destination

        Returns:
            FeasibilityResult with feasibility assessment
        """
        travel = await self.calculate_travel_time(origin, destination)
        available_mins = (arrival_deadline - departure_time).total_seconds() / 60
        buffer_mins = available_mins - travel.duration_mins

        is_feasible = buffer_mins >= 0

        if is_feasible:
            if buffer_mins >= 15:
                message = f"Plenty of time. {buffer_mins:.0f} minutes buffer."
            elif buffer_mins >= 5:
                message = f"Feasible with {buffer_mins:.0f} minutes buffer."
            else:
                message = f"Tight schedule. Only {buffer_mins:.0f} minutes buffer."
        else:
            message = f"Not feasible. Would arrive {abs(buffer_mins):.0f} minutes late."

        return FeasibilityResult(
            is_feasible=is_feasible,
            travel_time_mins=travel.duration_mins,
            available_time_mins=available_mins,
            buffer_mins=buffer_mins,
            message=message
        )

    async def find_midpoint_meeting_location(
        self,
        location_a: str,
        location_b: str
    ) -> Optional[str]:
        """
        Find a location roughly equidistant from both parents.
        Useful for handoff/exchange points.

        Args:
            location_a: First parent's location
            location_b: Second parent's location

        Returns:
            Location ID of suggested meeting point, or None
        """
        # Calculate travel times from both locations to all other locations
        best_location = None
        best_difference = float('inf')

        for loc_id in self._locations:
            if loc_id in [location_a.lower(), location_b.lower()]:
                continue

            travel_a = await self.calculate_travel_time(location_a, loc_id)
            travel_b = await self.calculate_travel_time(location_b, loc_id)

            # Find location with most similar travel times
            difference = abs(travel_a.duration_mins - travel_b.duration_mins)
            total_time = travel_a.duration_mins + travel_b.duration_mins

            # Prefer locations with small difference and reasonable total time
            if difference < best_difference and total_time < 60:
                best_difference = difference
                best_location = loc_id

        return best_location

    def add_location(
        self,
        location_id: str,
        name: str,
        location_type: str,
        travel_times: Optional[Dict[str, Dict[str, Any]]] = None
    ) -> None:
        """
        Add a new location to the matrix.

        Args:
            location_id: Unique identifier for the location
            name: Display name
            location_type: Type (residence, school, activity, medical, family, work)
            travel_times: Dict of other_location_id -> {distance_km, duration_mins}
        """
        self._locations[location_id.lower()] = Location(
            id=location_id.lower(),
            name=name,
            location_type=location_type
        )

        if travel_times:
            for other_loc, data in travel_times.items():
                key = (location_id.lower(), other_loc.lower())
                self._location_matrix[key] = data

    def export_to_json(self, filepath: str) -> None:
        """Export the current matrix to a JSON file."""
        data = {
            "locations": [loc.to_dict() for loc in self._locations.values()],
            "travel_times": [
                {
                    "from": key[0],
                    "to": key[1],
                    "duration_mins": val["duration_mins"],
                    "distance_km": val["distance_km"]
                }
                for key, val in self._location_matrix.items()
            ]
        }

        with open(filepath, 'w') as f:
            json.dump(data, f, indent=2)

        logger.info(f"Exported matrix to {filepath}")
