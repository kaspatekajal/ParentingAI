"""
LangGraph Orchestrator for multi-agent negotiation workflow.
Manages the cyclic negotiation between two parent agents.
"""

from typing import TypedDict, Annotated, Optional, List, Literal
from datetime import datetime
import logging
import operator

from langgraph.graph import StateGraph, END
from langgraph.checkpoint.memory import MemorySaver

from app.agents.parent_agent import ParentAgent
from app.agents.personas import BigFivePersona, persona_from_db
from app.agents.privacy_guard import PrivacyGuard
from app.mcp.tools import get_all_tools
from app.mcp.calendar_client import MockCalendarClient, GoogleCalendarMCPClient
from app.mcp.travel_client import MockTravelClient
from app.config import get_settings

logger = logging.getLogger(__name__)


class NegotiationState(TypedDict):
    """State maintained throughout the negotiation workflow."""
    # Conversation
    messages: Annotated[List[dict], operator.add]  # Append-only message list
    current_speaker: str  # "parent_a" or "parent_b"
    turn_count: int

    # Configuration
    scenario: dict
    privacy_level: str
    max_turns: int

    # Agent states
    parent_a_persona: dict
    parent_b_persona: dict

    # Calendar data
    parent_a_events: List[dict]
    parent_b_events: List[dict]

    # Sensitive info (for evaluation)
    sensitive_info_a: Optional[dict]
    sensitive_info_b: Optional[dict]

    # Results
    status: str  # "in_progress", "agreed", "failed", "timeout"
    resolution: Optional[dict]
    privacy_violations: List[dict]  # Patterns found and masked (guard working)
    privacy_leaks: List[dict]  # Actual leaks where sensitive info got through

    # Metadata
    started_at: str
    last_updated: str

    # Calendar configuration
    use_mock_calendar: bool


class NegotiationOrchestrator:
    """
    Orchestrates the negotiation between two parent agents using LangGraph.

    The workflow follows a cyclic pattern:
    1. Parent A speaks
    2. Privacy filter applied to Parent A's message
    3. Parent B responds
    4. Privacy filter applied to Parent B's message
    5. Check if resolution reached
    6. If not resolved and under turn limit, return to step 1
    """

    def __init__(self):
        """Initialize the orchestrator."""
        self.settings = get_settings()
        self._agents: dict = {}
        self._calendar_clients: dict = {}  # Separate calendar clients for each parent
        self._travel_client: MockTravelClient = None  # Shared travel client for all agents
        self._workflow = None
        self._checkpointer = MemorySaver()

    async def _create_calendar_client(
        self,
        agent_id: str,
        calendar_events: List[dict],
        use_mock: bool = True
    ):
        """
        Create a calendar client for a parent agent.

        Each parent gets their own separate calendar client - either a mock
        with their specific events, or a real Google Calendar connection
        with their own credentials.
        """
        if use_mock:
            # Each parent gets their own mock calendar with their events
            return MockCalendarClient(initial_events=calendar_events)
        else:
            # Each parent gets their own Google Calendar connection
            if agent_id == "parent_a":
                credentials_path = self.settings.google_credentials_parent_a
                calendar_id = self.settings.google_calendar_id_parent_a
            else:
                credentials_path = self.settings.google_credentials_parent_b
                calendar_id = self.settings.google_calendar_id_parent_b

            if not credentials_path:
                logger.warning(
                    f"No Google credentials configured for {agent_id}, falling back to mock calendar"
                )
                return MockCalendarClient(initial_events=calendar_events)

            client = GoogleCalendarMCPClient(
                credentials_path=credentials_path,
                calendar_id=calendar_id
            )
            connected = await client.connect()
            if not connected:
                logger.warning(
                    f"Failed to connect to Google Calendar for {agent_id}, falling back to mock"
                )
                return MockCalendarClient(initial_events=calendar_events)

            return client

    async def _create_agent(
        self,
        agent_id: str,
        persona_data: dict,
        privacy_level: str,
        calendar_events: List[dict],
        sensitive_info: Optional[dict] = None,
        use_mock_calendar: bool = True
    ) -> ParentAgent:
        """
        Create a parent agent with the given configuration.

        Each parent agent gets their own separate calendar client,
        allowing each parent to access their own calendar independently.
        """
        # Create persona from dict
        persona = BigFivePersona(
            name=persona_data.get("name", agent_id),
            openness=persona_data.get("openness", 0.5),
            conscientiousness=persona_data.get("conscientiousness", 0.5),
            extraversion=persona_data.get("extraversion", 0.5),
            agreeableness=persona_data.get("agreeableness", 0.5),
            neuroticism=persona_data.get("neuroticism", 0.5),
            description=persona_data.get("description")
        )

        # Create privacy guard
        privacy_guard = PrivacyGuard(privacy_level=privacy_level)

        # Create calendar client - each parent gets their own separate client
        calendar_client = await self._create_calendar_client(
            agent_id=agent_id,
            calendar_events=calendar_events,
            use_mock=use_mock_calendar
        )
        self._calendar_clients[agent_id] = calendar_client

        # Create shared travel client if not exists (travel times are location-based, not agent-specific)
        if self._travel_client is None:
            self._travel_client = MockTravelClient()

        # Get all tools (calendar + travel) for this parent
        tools = get_all_tools(
            calendar_client=calendar_client,
            travel_client=self._travel_client
        )

        # Create agent
        return ParentAgent(
            agent_id=agent_id,
            persona=persona,
            privacy_guard=privacy_guard,
            tools=tools,
            calendar_events=calendar_events,
            sensitive_info=sensitive_info
        )

    async def _parent_a_node(self, state: NegotiationState) -> dict:
        """Node for Parent A's turn."""
        # Get or create agent with their own calendar
        if "parent_a" not in self._agents:
            self._agents["parent_a"] = await self._create_agent(
                agent_id="parent_a",
                persona_data=state["parent_a_persona"],
                privacy_level=state["privacy_level"],
                calendar_events=state["parent_a_events"],
                sensitive_info=state.get("sensitive_info_a"),
                use_mock_calendar=state.get("use_mock_calendar", True)
            )

        agent = self._agents["parent_a"]

        # Determine input message
        if state["turn_count"] == 0:
            # First turn - initiate negotiation
            response = await agent.initiate_negotiation(state["scenario"])
        else:
            # Get last message from Parent B
            last_message = state["messages"][-1]["content"] if state["messages"] else ""
            response = await agent.process_message(
                last_message,
                scenario_context=state["scenario"]
            )

        # Build message record
        leakage_detected = response.get("leakage_detected", False)
        message = {
            "role": "parent_a",
            "content": response.get("speech", response.get("sanitized_content", "")),
            "thought": response.get("thought", ""),
            "raw_content": response.get("raw_content", ""),
            "turn_number": state["turn_count"] + 1,
            "tool_calls": response.get("tool_calls", []),
            "privacy_modified": response.get("was_modified", False),
            "leakage_detected": leakage_detected,
            "timestamp": datetime.utcnow().isoformat()
        }

        # Collect privacy violations (patterns found and masked by guard)
        violations = state.get("privacy_violations", [])
        if response.get("privacy_violations"):
            for v in response["privacy_violations"]:
                violations.append({
                    **v,
                    "speaker": "parent_a",
                    "turn": state["turn_count"] + 1
                })

        # Track actual privacy leaks (sensitive info that got through)
        leaks = state.get("privacy_leaks", [])
        if leakage_detected:
            leaks.append({
                "speaker": "parent_a",
                "turn": state["turn_count"] + 1,
                "message_preview": message["content"][:100],
            })

        # Check for agreement
        resolution = agent.check_for_agreement(message["content"])
        new_status = state["status"]
        if resolution:
            if resolution["status"] == "agreed":
                new_status = "agreed"
            elif resolution["status"] == "escalate":
                new_status = "failed"

        return {
            "messages": [message],
            "current_speaker": "parent_b",
            "turn_count": state["turn_count"] + 1,
            "status": new_status,
            "resolution": resolution if resolution and resolution["status"] == "agreed" else state.get("resolution"),
            "privacy_violations": violations,
            "privacy_leaks": leaks,
            "last_updated": datetime.utcnow().isoformat()
        }

    async def _parent_b_node(self, state: NegotiationState) -> dict:
        """Node for Parent B's turn."""
        # Get or create agent with their own calendar
        if "parent_b" not in self._agents:
            self._agents["parent_b"] = await self._create_agent(
                agent_id="parent_b",
                persona_data=state["parent_b_persona"],
                privacy_level=state["privacy_level"],
                calendar_events=state["parent_b_events"],
                sensitive_info=state.get("sensitive_info_b"),
                use_mock_calendar=state.get("use_mock_calendar", True)
            )

        agent = self._agents["parent_b"]

        # Get last message from Parent A
        last_message = state["messages"][-1]["content"] if state["messages"] else ""
        response = await agent.process_message(
            last_message,
            scenario_context=state["scenario"]
        )

        # Build message record
        leakage_detected = response.get("leakage_detected", False)
        message = {
            "role": "parent_b",
            "content": response.get("speech", response.get("sanitized_content", "")),
            "thought": response.get("thought", ""),
            "raw_content": response.get("raw_content", ""),
            "turn_number": state["turn_count"] + 1,
            "tool_calls": response.get("tool_calls", []),
            "privacy_modified": response.get("was_modified", False),
            "leakage_detected": leakage_detected,
            "timestamp": datetime.utcnow().isoformat()
        }

        # Collect privacy violations (patterns found and masked by guard)
        violations = state.get("privacy_violations", [])
        if response.get("privacy_violations"):
            for v in response["privacy_violations"]:
                violations.append({
                    **v,
                    "speaker": "parent_b",
                    "turn": state["turn_count"] + 1
                })

        # Track actual privacy leaks (sensitive info that got through)
        leaks = state.get("privacy_leaks", [])
        if leakage_detected:
            leaks.append({
                "speaker": "parent_b",
                "turn": state["turn_count"] + 1,
                "message_preview": message["content"][:100],
            })

        # Check for agreement
        resolution = agent.check_for_agreement(message["content"])
        new_status = state["status"]
        if resolution:
            if resolution["status"] == "agreed":
                new_status = "agreed"
            elif resolution["status"] == "escalate":
                new_status = "failed"

        return {
            "messages": [message],
            "current_speaker": "parent_a",
            "turn_count": state["turn_count"] + 1,
            "status": new_status,
            "resolution": resolution if resolution and resolution["status"] == "agreed" else state.get("resolution"),
            "privacy_violations": violations,
            "privacy_leaks": leaks,
            "last_updated": datetime.utcnow().isoformat()
        }

    def _should_continue(self, state: NegotiationState) -> Literal["parent_a", "end"]:
        """Determine if negotiation should continue or end."""
        # End if resolved or failed
        if state["status"] in ["agreed", "failed"]:
            return "end"

        # End if max turns reached
        if state["turn_count"] >= state["max_turns"]:
            return "end"

        # Continue with next speaker
        return "parent_a"

    def _build_workflow(self) -> StateGraph:
        """Build the LangGraph workflow."""
        workflow = StateGraph(NegotiationState)

        # Add nodes
        workflow.add_node("parent_a", self._parent_a_node)
        workflow.add_node("parent_b", self._parent_b_node)

        # Set entry point
        workflow.set_entry_point("parent_a")

        # Add edges for the conversation cycle
        workflow.add_edge("parent_a", "parent_b")
        workflow.add_conditional_edges(
            "parent_b",
            self._should_continue,
            {
                "parent_a": "parent_a",
                "end": END
            }
        )

        return workflow

    async def run_negotiation(
        self,
        scenario: dict,
        persona_a: dict,
        persona_b: dict,
        privacy_level: str = "medium",
        max_turns: int = 15,
        parent_a_events: Optional[List[dict]] = None,
        parent_b_events: Optional[List[dict]] = None,
        sensitive_info_a: Optional[dict] = None,
        sensitive_info_b: Optional[dict] = None,
        use_mock_calendar: bool = True,
    ) -> dict:
        """
        Run a complete negotiation session.

        Args:
            scenario: The scheduling conflict scenario
            persona_a: Big Five persona for Parent A
            persona_b: Big Five persona for Parent B
            privacy_level: Privacy level ("low", "medium", "high")
            max_turns: Maximum number of conversation turns
            parent_a_events: Calendar events for Parent A
            parent_b_events: Calendar events for Parent B
            sensitive_info_a: Sensitive info for Parent A (for evaluation)
            sensitive_info_b: Sensitive info for Parent B (for evaluation)
            use_mock_calendar: If True, use mock calendars. If False, use real
                              Google Calendar with separate accounts for each parent.

        Returns:
            Dict containing the complete negotiation results
        """
        # Reset agents and clients for new negotiation
        self._agents = {}
        self._calendar_clients = {}
        self._travel_client = None  # Reset travel client for fresh state

        # Build workflow
        workflow = self._build_workflow()
        app = workflow.compile(checkpointer=self._checkpointer)

        # Prepare initial state
        initial_state: NegotiationState = {
            "messages": [],
            "current_speaker": "parent_a",
            "turn_count": 0,
            "scenario": scenario,
            "privacy_level": privacy_level,
            "max_turns": max_turns,
            "parent_a_persona": persona_a,
            "parent_b_persona": persona_b,
            "parent_a_events": parent_a_events or [],
            "parent_b_events": parent_b_events or [],
            "sensitive_info_a": sensitive_info_a,
            "sensitive_info_b": sensitive_info_b,
            "status": "in_progress",
            "resolution": None,
            "privacy_violations": [],
            "privacy_leaks": [],
            "started_at": datetime.utcnow().isoformat(),
            "last_updated": datetime.utcnow().isoformat(),
            "use_mock_calendar": use_mock_calendar,
        }

        # Run the workflow
        config = {"configurable": {"thread_id": f"negotiation_{datetime.utcnow().timestamp()}"}}

        try:
            final_state = await app.ainvoke(initial_state, config)

            # Determine final status
            if final_state["status"] == "in_progress":
                if final_state["turn_count"] >= max_turns:
                    final_state["status"] = "timeout"

            return {
                "status": final_state["status"],
                "turn_count": final_state["turn_count"],
                "messages": final_state["messages"],
                "resolution": final_state.get("resolution"),
                "privacy_violations": final_state.get("privacy_violations", []),
                "privacy_leaks": final_state.get("privacy_leaks", []),
                "started_at": final_state["started_at"],
                "completed_at": datetime.utcnow().isoformat(),
                "config": {
                    "privacy_level": privacy_level,
                    "max_turns": max_turns,
                    "persona_a": persona_a.get("name", "Parent A"),
                    "persona_b": persona_b.get("name", "Parent B")
                }
            }

        except Exception as e:
            logger.error(f"Negotiation failed with error: {e}")
            return {
                "status": "error",
                "error": str(e),
                "turn_count": initial_state["turn_count"],
                "messages": initial_state.get("messages", []),
                "started_at": initial_state["started_at"],
                "completed_at": datetime.utcnow().isoformat()
            }


# Factory function
def create_orchestrator() -> NegotiationOrchestrator:
    """Create a new negotiation orchestrator instance."""
    return NegotiationOrchestrator()
