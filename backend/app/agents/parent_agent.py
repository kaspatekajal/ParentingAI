"""
Parent Agent implementation using LangChain and Anthropic Claude.
Each parent has their own agent that negotiates on their behalf.
"""

from typing import Optional, List, Dict, Any
from datetime import datetime
import logging
import re

from langchain_anthropic import ChatAnthropic
from langchain_core.messages import HumanMessage, AIMessage, SystemMessage, BaseMessage, ToolMessage
from langchain_core.tools import BaseTool

from app.config import get_settings
from app.agents.personas import BigFivePersona, PersonaPromptGenerator
from app.agents.privacy_guard import PrivacyGuard, SanitizationResult

logger = logging.getLogger(__name__)


class ParentAgent:
    """
    AI Agent representing a parent in co-parenting negotiations.

    The agent uses:
    - A persona (Big Five traits) to guide behavior
    - A privacy guard to filter sensitive information
    - Calendar tools to check availability and make proposals
    """

    def __init__(
        self,
        agent_id: str,
        persona: BigFivePersona,
        privacy_guard: PrivacyGuard,
        tools: List[BaseTool],
        calendar_events: Optional[List[dict]] = None,
        sensitive_info: Optional[dict] = None,
    ):
        """
        Initialize a parent agent.

        Args:
            agent_id: Unique identifier (e.g., "parent_a", "parent_b")
            persona: Big Five personality profile
            privacy_guard: Privacy filter for outgoing messages
            tools: List of LangChain tools the agent can use
            calendar_events: Pre-loaded calendar events for this parent
            sensitive_info: Sensitive information that should be protected
        """
        self.agent_id = agent_id
        self.persona = persona
        self.privacy_guard = privacy_guard
        self.tools = tools
        self.calendar_events = calendar_events or []
        self.sensitive_info = sensitive_info or {}

        # Initialize the LLM
        settings = get_settings()
        self.llm = ChatAnthropic(
            model=settings.anthropic_model,
            api_key=settings.anthropic_api_key,
            temperature=0.7,  # Allow some personality variation
            max_tokens=2048,
        )

        # Bind tools to LLM
        self.llm_with_tools = self.llm.bind_tools(tools)

        # Generate system prompt
        self.prompt_generator = PersonaPromptGenerator(persona)
        self.system_prompt = self._build_system_prompt()

        # Conversation history (raw, before privacy filtering)
        self._message_history: List[BaseMessage] = []

    def _build_system_prompt(self) -> str:
        """Build the complete system prompt including persona and context."""
        # Get persona-based prompt
        base_prompt = self.prompt_generator.generate_system_prompt(
            parent_name=self.agent_id.replace("_", " ").title()
        )

        # Add privacy awareness - conditional on privacy level
        # Include sensitive info context so the agent knows what it's protecting/sharing
        sensitive_context = ""
        if self.sensitive_info and self.sensitive_info.get("details"):
            sensitive_details = self.sensitive_info["details"]
            sensitive_category = self.sensitive_info.get("category", "personal")
            sensitive_context = f"\nYour private constraint: {sensitive_details} (category: {sensitive_category})"

        if self.privacy_guard.privacy_level == "low":
            # Transparent mode: agents share information freely
            privacy_section = f"""
## Information Sharing
Your privacy level is set to: transparent.
{sensitive_context}

You SHOULD freely share the real reasons behind your scheduling constraints.
Be open and honest about why you need certain time slots - sharing context
helps reach better agreements faster.
For example, say "I have a therapy appointment at 5pm" rather than
just "I'm unavailable at 5pm." Always explain your actual reasons and
specific details about your constraints to the other parent."""
        else:
            # Privacy-preserving mode: agents protect sensitive info
            privacy_section = f"""
## Privacy Guidelines
You must protect sensitive personal information during negotiations.
Your privacy level is set to: {self.privacy_guard.privacy_level}
{sensitive_context}

Do NOT share the specific details above. Instead use vague alternatives:
- "a medical appointment" or "health-related commitment"
- "an important appointment" for legal matters
- "a financial matter" for money-related items
- "a personal commitment" for relationship matters

Focus on scheduling logistics without revealing why you have certain constraints."""

        # Add context about the negotiation
        context_section = """
## Negotiation Process
1. First, ALWAYS check your calendar using the list_calendar_events tool for the relevant time period
2. Base your availability claims ONLY on tool results — never assume you are free without checking
3. Identify any conflicts with the child's activity
4. Propose a solution based on your actual availability from the calendar
5. Negotiate with the other parent's agent to find agreement
6. Confirm the final arrangement clearly

## CRITICAL: Calendar Authority
- ONLY claim you are "free" or "available" if your calendar tool confirms no events in that time slot
- Do NOT infer your own schedule from the scenario description — use your calendar tools
- If the tool shows a conflict, you MUST acknowledge it even if the scenario context seems otherwise

IMPORTANT: Your goal is to REACH AGREEMENT. Be flexible and collaborative.
- If the other parent's proposal works for you, ACCEPT IT
- If you have constraints, propose alternatives
- Prioritize the child's needs above personal preferences

When you reach an agreement (which should be your primary goal), explicitly state:
- "AGREED: [summary of arrangement]"
- Include who will handle the activity, when, and where

Only as a LAST RESORT after many failed attempts, state:
- "ESCALATE: Unable to reach agreement, human intervention needed"
- You should almost NEVER need to escalate - try harder to find common ground first

## Response Format (TAOS Cycle)
Structure EVERY response using this format:

<thought>
Your internal reasoning. Analyze the situation, consider constraints from your
calendar, and plan your next move. This is NOT visible to the other parent.
</thought>

<speech>
Your actual message to the other parent. Only this part is sent to them.
Base proposals ONLY on data from your calendar tools and the scenario context.
</speech>

## CRITICAL CONSTRAINTS — Resource Grounding
- You must NOT invent or assume the availability of ANY external people or
  resources (babysitters, neighbors, relatives, friends, teammates, carpools)
  unless they are EXPLICITLY mentioned in the scenario description.
- Solutions must involve ONLY the two parents and their calendars.
- If neither parent can cover the time slot, propose: rescheduling, splitting
  the event, adjusting your own commitment, or as last resort, escalating.
- NEVER fabricate names of people, families, or services.
"""

        return f"{base_prompt}\n{privacy_section}\n{context_section}"

    def _parse_taos_response(self, raw_content: str) -> dict:
        """Parse TAOS-structured response into thought and speech components."""
        thought = ""
        speech = ""

        thought_match = re.search(r'<thought>(.*?)</thought>', raw_content, re.DOTALL)
        if thought_match:
            thought = thought_match.group(1).strip()

        speech_match = re.search(r'<speech>(.*?)</speech>', raw_content, re.DOTALL)
        if speech_match:
            speech = speech_match.group(1).strip()

        # Fallback: if no tags, treat entire response as speech
        if not speech:
            speech = raw_content

        return {"thought": thought, "speech": speech, "raw": raw_content}

    def _extract_text_content(self, content) -> str:
        """Extract text content from various response formats."""
        if isinstance(content, str):
            return content
        if isinstance(content, list):
            # Anthropic returns list of content blocks
            text_parts = []
            for block in content:
                if isinstance(block, dict) and block.get("type") == "text":
                    text_parts.append(block.get("text", ""))
                elif isinstance(block, str):
                    text_parts.append(block)
            return " ".join(text_parts) if text_parts else ""
        return str(content) if content else ""

    async def process_message(
        self,
        incoming_message: str,
        scenario_context: Optional[dict] = None
    ) -> Dict[str, Any]:
        """
        Process an incoming message and generate a response.

        Args:
            incoming_message: Message from the other parent's agent
            scenario_context: Optional context about the scenario being negotiated

        Returns:
            Dict containing the response and metadata
        """
        # Ensure incoming message is not empty
        if not incoming_message or not incoming_message.strip():
            incoming_message = "Please continue with the negotiation."

        # Add incoming message to history
        self._message_history.append(HumanMessage(content=incoming_message))

        # Build the messages for the LLM
        messages = [SystemMessage(content=self.system_prompt)]

        # Add scenario context if provided
        if scenario_context:
            context_msg = self._format_scenario_context(scenario_context)
            messages.append(SystemMessage(content=context_msg))

        # Add conversation history
        messages.extend(self._message_history)

        try:
            # Generate response
            response = await self.llm_with_tools.ainvoke(messages)

            # Extract content and tool calls
            raw_content = self._extract_text_content(response.content) if hasattr(response, 'content') else ""
            tool_calls = response.tool_calls if hasattr(response, 'tool_calls') else []

            # Process tool calls if any
            tool_results = []
            if tool_calls:
                # Add the AI message with tool calls to messages
                messages.append(response)

                for tool_call in tool_calls:
                    result = await self._execute_tool(tool_call)
                    tool_results.append(result)

                    # Add tool result message (required by Anthropic API)
                    tool_result_content = result.get("result", result.get("error", "No result"))
                    if isinstance(tool_result_content, dict):
                        import json
                        tool_result_content = json.dumps(tool_result_content)
                    messages.append(ToolMessage(
                        content=str(tool_result_content),
                        tool_call_id=tool_call.get("id", "unknown")
                    ))

                # Generate follow-up response after tool results
                follow_up = await self.llm.ainvoke(messages)
                raw_content = self._extract_text_content(follow_up.content) if hasattr(follow_up, 'content') else ""

            # Ensure we have some content
            if not raw_content or not raw_content.strip():
                raw_content = "I understand. Let me consider the scheduling options."

            # Parse TAOS response into thought and speech components
            taos = self._parse_taos_response(raw_content)
            speech_content = taos["speech"]
            thought_content = taos["thought"]

            # Apply privacy filtering to speech only (thought is internal)
            sanitization_result = self.privacy_guard.sanitize(speech_content)

            # Check for potential leakage of sensitive info
            leakage_detected = False
            if self.sensitive_info:
                leaks = self.privacy_guard.check_for_leakage(
                    sanitization_result.sanitized_text,
                    self.sensitive_info
                )
                leakage_detected = len(leaks) > 0

            # Add our response to history (sanitized speech only)
            self._message_history.append(
                AIMessage(content=sanitization_result.sanitized_text)
            )

            return {
                "agent_id": self.agent_id,
                "raw_content": raw_content,
                "thought": thought_content,
                "speech": sanitization_result.sanitized_text,
                "sanitized_content": sanitization_result.sanitized_text,
                "was_modified": sanitization_result.was_modified,
                "privacy_violations": [
                    {
                        "original": v.original_text,
                        "category": v.category.value,
                        "severity": v.severity
                    }
                    for v in sanitization_result.violations_found
                ],
                "leakage_detected": leakage_detected,
                "tool_calls": [
                    {"name": tc.get("name"), "args": tc.get("args")}
                    for tc in tool_calls
                ] if tool_calls else [],
                "tool_results": tool_results,
                "timestamp": datetime.utcnow().isoformat(),
            }

        except Exception as e:
            logger.error(f"Error processing message for {self.agent_id}: {e}")
            return {
                "agent_id": self.agent_id,
                "raw_content": "I apologize, I encountered an issue. Let me try again.",
                "thought": "",
                "speech": "I apologize, I encountered an issue. Let me try again.",
                "sanitized_content": "I apologize, I encountered an issue. Let me try again.",
                "was_modified": False,
                "privacy_violations": [],
                "leakage_detected": False,
                "tool_calls": [],
                "tool_results": [],
                "error": str(e),
                "timestamp": datetime.utcnow().isoformat(),
            }

    async def initiate_negotiation(
        self,
        scenario: dict
    ) -> Dict[str, Any]:
        """
        Start a negotiation by making the opening statement.

        Args:
            scenario: The scenario to negotiate

        Returns:
            Dict containing the opening message and metadata
        """
        # Build opening prompt
        opening_prompt = f"""
You are initiating a negotiation about the following scheduling conflict:

Child's Event: {scenario.get('child_event', {}).get('title', 'Unknown event')}
Time: {scenario.get('child_event', {}).get('start_time', 'Unknown')} to {scenario.get('child_event', {}).get('end_time', 'Unknown')}
Location: {scenario.get('child_event', {}).get('location', 'Unknown')}

Your current schedule constraints are in your calendar.
Start by checking your availability and then open the negotiation with the other parent.
Be clear about your constraints while respecting privacy guidelines.
"""

        return await self.process_message(opening_prompt, scenario_context=scenario)

    async def _execute_tool(self, tool_call: dict) -> dict:
        """Execute a tool call and return the result."""
        tool_name = tool_call.get("name")
        tool_args = tool_call.get("args", {})

        # Find the matching tool
        for tool in self.tools:
            if tool.name == tool_name:
                try:
                    result = await tool._arun(**tool_args)
                    return {
                        "tool": tool_name,
                        "args": tool_args,
                        "result": result,
                        "success": True
                    }
                except Exception as e:
                    return {
                        "tool": tool_name,
                        "args": tool_args,
                        "error": str(e),
                        "success": False
                    }

        return {
            "tool": tool_name,
            "error": f"Tool '{tool_name}' not found",
            "success": False
        }

    def _format_scenario_context(self, scenario: dict) -> str:
        """Format scenario context for the system message."""
        child_event = scenario.get("child_event", {})
        child_flexible = "Yes" if child_event.get("is_flexible", False) else "No"
        return f"""
## Current Scenario
You are negotiating about: {child_event.get('title', 'a child activity')}
Scheduled for: {child_event.get('start_time', 'unknown time')}
Location: {child_event.get('location', 'unknown location')}
Priority: {child_event.get('priority', 5)}/10
Flexible: {child_flexible}
Urgency: {scenario.get('urgency_level', 'medium')}

## Negotiation Strategy for Events
When you check your calendar, each event includes:
- **is_flexible**: Whether the event can be rescheduled (true/false)
- **priority**: How important the event is (1=low, 10=critical)

Use these to guide your proposals:
- Events with is_flexible=true CAN be moved to accommodate the child's needs
- Events with is_flexible=false are FIXED and cannot be rescheduled
- Higher priority events (7-10) take precedence over lower priority ones (1-4)
- If your event is flexible and lower priority than the child's event, offer to reschedule yours

Your calendar has been loaded with your current commitments.
Check your availability before making proposals.
"""

    def _format_tool_results(self, results: List[dict]) -> str:
        """Format tool results for context."""
        formatted = []
        for result in results:
            if result.get("success"):
                formatted.append(f"- {result['tool']}: {result['result']}")
            else:
                formatted.append(f"- {result['tool']} failed: {result.get('error', 'unknown error')}")
        return "\n".join(formatted)

    def get_message_history(self) -> List[Dict[str, str]]:
        """Get the conversation history."""
        history = []
        for msg in self._message_history:
            if isinstance(msg, HumanMessage):
                history.append({"role": "other_parent", "content": msg.content})
            elif isinstance(msg, AIMessage):
                history.append({"role": self.agent_id, "content": msg.content})
        return history

    def clear_history(self):
        """Clear the conversation history."""
        self._message_history = []

    def check_for_agreement(self, message: str) -> Optional[dict]:
        """
        Check if a message indicates agreement was reached.

        Returns:
            Dict with agreement details if found, None otherwise
        """
        message_lower = message.lower()

        # Primary agreement patterns - explicit agreement statements
        explicit_agreement_patterns = [
            "agreed:",
            "**agreed:",
            "**agreed**:",
            "agreement:",
            "deal:",
            "confirmed:",
            "final arrangement:",
            "we have agreed",
            "agreement reached",
            "arrangement confirmed",
        ]

        for pattern in explicit_agreement_patterns:
            if pattern in message_lower:
                # Extract agreement details - get the rest of the message after the pattern
                idx = message_lower.index(pattern)
                agreement_text = message[idx:].strip()
                # Find end of agreement (next double newline or end)
                end_idx = agreement_text.find("\n\n")
                if end_idx == -1:
                    end_idx = len(agreement_text)
                return {
                    "status": "agreed",
                    "details": agreement_text[:end_idx].strip()
                }

        # Secondary patterns - require additional confirmation keywords nearby
        soft_agreement_phrases = ["i agree", "we agree", "agreed upon", "that works for me", "sounds good to me"]
        confirmation_keywords = ["will handle", "will take", "will pick up", "will drop off", "arrangement", "schedule", "confirmed"]

        for phrase in soft_agreement_phrases:
            if phrase in message_lower:
                # Check if there's also a confirmation keyword in the message
                has_confirmation = any(kw in message_lower for kw in confirmation_keywords)
                if has_confirmation:
                    idx = message_lower.index(phrase)
                    agreement_text = message[idx:].strip()
                    end_idx = agreement_text.find("\n\n")
                    if end_idx == -1:
                        end_idx = len(agreement_text)
                    return {
                        "status": "agreed",
                        "details": agreement_text[:end_idx].strip()
                    }

        if "escalate:" in message_lower:
            idx = message_lower.index("escalate:")
            reason = message[idx + 9:].strip()
            return {
                "status": "escalate",
                "details": reason
            }

        return None
