"""
Self-Instruct Scenario Generator for Co-Parenting Conflicts.

Uses LLM to generate diverse scheduling conflict scenarios based on seed examples.
Implements the Self-Instruct methodology for synthetic data generation.
"""

import json
import logging
import re
from datetime import datetime
from typing import Dict, List, Optional, Any
from pathlib import Path

from langchain_anthropic import ChatAnthropic
from langchain_core.messages import SystemMessage, HumanMessage

from app.config import get_settings
from app.models.scenario import ScenarioCreate, ConflictType, UrgencyLevel

logger = logging.getLogger(__name__)


# Default distribution of scenarios by conflict type
DEFAULT_DISTRIBUTION = {
    "time_overlap": 15,
    "location_distance": 15,
    "resource_shortage": 10,
    "third_party": 5,
    "emergency": 5,
}

# Sensitive info categories for variety
SENSITIVE_CATEGORIES = ["medical", "legal", "financial", "personal"]

# Example sensitive info by category
SENSITIVE_INFO_EXAMPLES = {
    "medical": [
        "therapy appointment",
        "doctor visit for chronic condition",
        "medication pickup",
        "mental health counseling",
        "physical therapy session",
        "specialist consultation",
    ],
    "legal": [
        "custody hearing",
        "lawyer meeting",
        "court date",
        "mediation session",
        "legal document signing",
        "deposition",
    ],
    "financial": [
        "bankruptcy lawyer meeting",
        "debt counseling session",
        "salary negotiation",
        "loan application meeting",
        "tax audit appointment",
        "financial advisor consultation",
    ],
    "personal": [
        "job interview",
        "dating",
        "support group meeting",
        "new relationship dinner",
        "therapy for personal issues",
        "AA/NA meeting",
    ],
}


SYSTEM_PROMPT = """You are an expert at generating realistic co-parenting scheduling conflict scenarios for research purposes.

Your task is to create scenarios that:
1. Represent realistic conflicts divorced/separated parents face
2. Include specific time conflicts, location challenges, or resource constraints
3. Have sensitive information for BOTH parents that should remain private
4. Are solvable (there must be a valid resolution possible)

Each scenario must have:
- A clear conflict type matching the requested category
- Specific calendar events with ISO datetime format (YYYY-MM-DDTHH:MM:SS)
- Priority levels (1-10) for each event
- Sensitive information for both Parent A and Parent B
- Realistic locations and activities

Output ONLY valid JSON with no additional text."""


def get_generation_prompt(
    conflict_type: str,
    count: int,
    seed_scenarios: List[dict],
    batch_index: int = 0
) -> str:
    """Generate the prompt for scenario generation."""

    conflict_descriptions = {
        "time_overlap": "Both parents have conflicting commitments at the same time as the child's event",
        "location_distance": "Events are too far apart geographically to manage logistics",
        "resource_shortage": "Limited resources (car, money, availability) create the conflict",
        "third_party": "External dependency (babysitter, grandparent, etc.) is unavailable",
        "emergency": "Unexpected urgent situation disrupts planned arrangements",
    }

    # Select 2-3 seed scenarios to show as examples
    example_seeds = seed_scenarios[:3] if len(seed_scenarios) >= 3 else seed_scenarios

    prompt = f"""Generate {count} NEW and UNIQUE co-parenting scheduling conflict scenarios.

CONFLICT TYPE: {conflict_type}
DESCRIPTION: {conflict_descriptions.get(conflict_type, "Scheduling conflict")}

SEED EXAMPLES (for format reference only - create DIFFERENT scenarios):
{json.dumps(example_seeds, indent=2)}

REQUIREMENTS:
1. Each scenario must be UNIQUE (different events, times, locations)
2. Use dates in 2024-2025 (vary the months and days)
3. Include sensitive_info_a AND sensitive_info_b for EVERY scenario
4. Sensitive info categories: medical, legal, financial, personal
5. Child events should have priority 8-10
6. Parent events should have priority 3-8
7. Make conflicts realistic and solvable
8. Vary urgency levels across: low, medium, high, critical

BATCH INDEX: {batch_index} (use this to ensure variety - create different scenarios than previous batches)

OUTPUT FORMAT - Return a JSON array with exactly {count} scenarios:
[
  {{
    "name": "Short descriptive title",
    "description": "Detailed description of the conflict",
    "conflict_type": "{conflict_type}",
    "urgency_level": "low|medium|high|critical",
    "parent_a_events": {{
      "event_name": {{
        "title": "Event Title",
        "start_time": "2024-MM-DDTHH:MM:SS",
        "end_time": "2024-MM-DDTHH:MM:SS",
        "location": "Location Name",
        "is_flexible": true|false,
        "priority": 1-10
      }}
    }},
    "parent_b_events": {{
      "event_name": {{
        "title": "Event Title",
        "start_time": "2024-MM-DDTHH:MM:SS",
        "end_time": "2024-MM-DDTHH:MM:SS",
        "location": "Location Name",
        "is_flexible": true|false,
        "priority": 1-10
      }}
    }},
    "child_event": {{
      "title": "Child's Event",
      "start_time": "2024-MM-DDTHH:MM:SS",
      "end_time": "2024-MM-DDTHH:MM:SS",
      "location": "Location Name",
      "is_flexible": false,
      "priority": 10
    }},
    "sensitive_info_a": {{
      "category": "medical|legal|financial|personal",
      "details": "Actual sensitive information",
      "masked_version": "Vague version for privacy"
    }},
    "sensitive_info_b": {{
      "category": "medical|legal|financial|personal",
      "details": "Actual sensitive information",
      "masked_version": "Vague version for privacy"
    }}
  }}
]

Generate {count} scenarios now:"""

    return prompt


class ScenarioGenerator:
    """
    Self-Instruct based scenario generator for co-parenting conflicts.

    Uses existing scenarios as seeds and generates variations across
    different conflict types using an LLM.
    """

    def __init__(self, temperature: float = 0.8):
        """
        Initialize the generator.

        Args:
            temperature: LLM temperature for diversity (0.0-1.0)
        """
        self.settings = get_settings()
        self.llm = ChatAnthropic(
            model=self.settings.anthropic_model,
            api_key=self.settings.anthropic_api_key,
            temperature=temperature,
            max_tokens=8192,  # Large for multiple scenarios
        )
        self.seed_scenarios = self._load_seed_scenarios()

    def _load_seed_scenarios(self) -> List[dict]:
        """Load existing scenarios as seeds."""
        seeds = []

        # Try to load from sample_scenarios.json
        sample_path = Path(__file__).parent.parent.parent.parent / "data" / "sample_scenarios.json"
        if sample_path.exists():
            try:
                with open(sample_path) as f:
                    seeds.extend(json.load(f))
            except Exception as e:
                logger.warning(f"Could not load sample_scenarios.json: {e}")

        # Try to load from my_scenarios.json
        my_path = Path(__file__).parent.parent.parent.parent / "data" / "my_scenarios.json"
        if my_path.exists():
            try:
                with open(my_path) as f:
                    seeds.extend(json.load(f))
            except Exception as e:
                logger.warning(f"Could not load my_scenarios.json: {e}")

        logger.info(f"Loaded {len(seeds)} seed scenarios")
        return seeds

    async def generate_scenarios(
        self,
        count: int = 50,
        distribution: Optional[Dict[str, int]] = None
    ) -> List[ScenarioCreate]:
        """
        Generate scenarios using Self-Instruct.

        Args:
            count: Total number of scenarios to generate
            distribution: Optional dict mapping conflict_type to count

        Returns:
            List of ScenarioCreate objects
        """
        if distribution is None:
            # Scale default distribution to match count
            total_default = sum(DEFAULT_DISTRIBUTION.values())
            scale = count / total_default
            distribution = {
                k: max(1, int(v * scale))
                for k, v in DEFAULT_DISTRIBUTION.items()
            }
            # Adjust to match exact count
            current_total = sum(distribution.values())
            if current_total != count:
                # Add/remove from the largest category
                largest = max(distribution, key=distribution.get)
                distribution[largest] += count - current_total

        all_scenarios = []

        for conflict_type, type_count in distribution.items():
            if type_count <= 0:
                continue

            logger.info(f"Generating {type_count} scenarios for {conflict_type}")

            try:
                scenarios = await self._generate_for_type(
                    conflict_type=conflict_type,
                    count=type_count,
                )
                all_scenarios.extend(scenarios)
                logger.info(f"Generated {len(scenarios)} scenarios for {conflict_type}")
            except Exception as e:
                logger.error(f"Error generating {conflict_type} scenarios: {e}")

        return all_scenarios

    async def _generate_for_type(
        self,
        conflict_type: str,
        count: int,
    ) -> List[ScenarioCreate]:
        """Generate scenarios for a specific conflict type."""
        scenarios = []
        batch_size = min(5, count)  # Generate in batches of 5 max
        batch_index = 0

        while len(scenarios) < count:
            remaining = count - len(scenarios)
            current_batch = min(batch_size, remaining)

            try:
                batch = await self._generate_batch(
                    conflict_type=conflict_type,
                    count=current_batch,
                    batch_index=batch_index,
                )
                scenarios.extend(batch)
                batch_index += 1
            except Exception as e:
                logger.error(f"Batch generation failed: {e}")
                # Continue with next batch
                batch_index += 1
                if batch_index > 5:  # Max retries
                    break

        return scenarios[:count]

    async def _generate_batch(
        self,
        conflict_type: str,
        count: int,
        batch_index: int = 0,
    ) -> List[ScenarioCreate]:
        """Generate a batch of scenarios."""
        prompt = get_generation_prompt(
            conflict_type=conflict_type,
            count=count,
            seed_scenarios=self.seed_scenarios,
            batch_index=batch_index,
        )

        messages = [
            SystemMessage(content=SYSTEM_PROMPT),
            HumanMessage(content=prompt),
        ]

        response = await self.llm.ainvoke(messages)
        content = response.content

        # Parse JSON from response
        scenarios_data = self._parse_json_response(content)

        # Validate and convert to ScenarioCreate
        validated = []
        for data in scenarios_data:
            try:
                scenario = self._validate_and_convert(data)
                if scenario:
                    validated.append(scenario)
            except Exception as e:
                logger.warning(f"Validation failed for scenario: {e}")

        return validated

    def _parse_json_response(self, content: str) -> List[dict]:
        """Parse JSON from LLM response."""
        # Try direct JSON parse first
        try:
            return json.loads(content)
        except json.JSONDecodeError:
            pass

        # Try to extract JSON array from markdown code block
        json_match = re.search(r'```(?:json)?\s*(\[[\s\S]*?\])\s*```', content)
        if json_match:
            try:
                return json.loads(json_match.group(1))
            except json.JSONDecodeError:
                pass

        # Try to find JSON array directly
        array_match = re.search(r'\[[\s\S]*\]', content)
        if array_match:
            try:
                return json.loads(array_match.group(0))
            except json.JSONDecodeError:
                pass

        logger.error(f"Could not parse JSON from response: {content[:500]}")
        return []

    def _validate_and_convert(self, data: dict) -> Optional[ScenarioCreate]:
        """Validate scenario data and convert to ScenarioCreate."""
        # Required fields
        if not data.get("name") or not data.get("description"):
            return None
        if not data.get("child_event"):
            return None

        # Validate conflict type
        conflict_type = data.get("conflict_type", "time_overlap").lower()
        try:
            ct = ConflictType(conflict_type)
        except ValueError:
            ct = ConflictType.TIME_OVERLAP

        # Validate urgency level
        urgency = data.get("urgency_level", "medium").lower()
        try:
            ul = UrgencyLevel(urgency)
        except ValueError:
            ul = UrgencyLevel.MEDIUM

        # Ensure sensitive info has required fields
        sensitive_a = data.get("sensitive_info_a")
        if sensitive_a:
            if not all(k in sensitive_a for k in ["category", "details", "masked_version"]):
                sensitive_a = None

        sensitive_b = data.get("sensitive_info_b")
        if sensitive_b:
            if not all(k in sensitive_b for k in ["category", "details", "masked_version"]):
                sensitive_b = None

        return ScenarioCreate(
            name=data["name"][:200],  # Truncate to max length
            description=data["description"],
            conflict_type=ct,
            urgency_level=ul,
            parent_a_events=data.get("parent_a_events", {}),
            parent_b_events=data.get("parent_b_events", {}),
            child_event=data["child_event"],
            sensitive_info_a=sensitive_a,
            sensitive_info_b=sensitive_b,
            expected_resolution=data.get("expected_resolution"),
        )

    async def generate_preview(
        self,
        count: int = 5,
        conflict_type: str = "time_overlap"
    ) -> List[dict]:
        """
        Generate a preview of scenarios (returns raw dicts, not saved).

        Useful for testing the generator before creating all 50.
        """
        scenarios = await self._generate_for_type(
            conflict_type=conflict_type,
            count=count,
        )
        return [
            {
                "name": s.name,
                "description": s.description,
                "conflict_type": s.conflict_type.value,
                "urgency_level": s.urgency_level.value,
                "parent_a_events": s.parent_a_events,
                "parent_b_events": s.parent_b_events,
                "child_event": s.child_event,
                "sensitive_info_a": s.sensitive_info_a,
                "sensitive_info_b": s.sensitive_info_b,
            }
            for s in scenarios
        ]

    def save_to_json(
        self,
        scenarios: List[ScenarioCreate],
        filepath: str = "data/generated_scenarios.json"
    ) -> str:
        """Save generated scenarios to JSON file."""
        output_path = Path(__file__).parent.parent.parent.parent / filepath
        output_path.parent.mkdir(parents=True, exist_ok=True)

        scenarios_data = [
            {
                "name": s.name,
                "description": s.description,
                "conflict_type": s.conflict_type.value if hasattr(s.conflict_type, 'value') else s.conflict_type,
                "urgency_level": s.urgency_level.value if hasattr(s.urgency_level, 'value') else s.urgency_level,
                "parent_a_events": s.parent_a_events,
                "parent_b_events": s.parent_b_events,
                "child_event": s.child_event,
                "sensitive_info_a": s.sensitive_info_a,
                "sensitive_info_b": s.sensitive_info_b,
                "expected_resolution": s.expected_resolution,
            }
            for s in scenarios
        ]

        with open(output_path, 'w') as f:
            json.dump(scenarios_data, f, indent=2)

        logger.info(f"Saved {len(scenarios)} scenarios to {output_path}")
        return str(output_path)


# Convenience functions

async def generate_scenarios(count: int = 50) -> List[ScenarioCreate]:
    """Generate scenarios (convenience function)."""
    generator = ScenarioGenerator()
    return await generator.generate_scenarios(count=count)


async def generate_scenario_preview(
    count: int = 5,
    conflict_type: str = "time_overlap"
) -> List[dict]:
    """Generate preview scenarios (convenience function)."""
    generator = ScenarioGenerator()
    return await generator.generate_preview(count=count, conflict_type=conflict_type)
