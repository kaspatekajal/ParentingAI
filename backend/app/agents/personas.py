"""
Big Five personality system for parent agents.
Generates persona-specific system prompts that affect negotiation behavior.
"""

from dataclasses import dataclass
from typing import Optional
from app.config import BIG_FIVE_TRAITS


@dataclass
class BigFivePersona:
    """
    Represents a Big Five personality profile.
    Each trait is on a 0.0 to 1.0 scale where:
    - 0.0 = Low expression of trait
    - 0.5 = Neutral/average
    - 1.0 = High expression of trait
    """
    name: str
    openness: float = 0.5
    conscientiousness: float = 0.5
    extraversion: float = 0.5
    agreeableness: float = 0.5
    neuroticism: float = 0.5
    description: Optional[str] = None

    def __post_init__(self):
        """Validate trait values are in valid range."""
        for trait in ['openness', 'conscientiousness', 'extraversion',
                      'agreeableness', 'neuroticism']:
            value = getattr(self, trait)
            if not 0.0 <= value <= 1.0:
                raise ValueError(f"{trait} must be between 0.0 and 1.0, got {value}")

    def get_trait_level(self, value: float) -> str:
        """Convert numeric trait value to categorical level."""
        if value < 0.33:
            return "low"
        elif value < 0.67:
            return "moderate"
        else:
            return "high"

    def to_dict(self) -> dict:
        """Convert persona to dictionary."""
        return {
            "name": self.name,
            "openness": self.openness,
            "conscientiousness": self.conscientiousness,
            "extraversion": self.extraversion,
            "agreeableness": self.agreeableness,
            "neuroticism": self.neuroticism,
            "description": self.description
        }


class PersonaPromptGenerator:
    """
    Generates system prompt modifications based on Big Five personality traits.
    These modifications affect how the agent behaves during negotiations.
    """

    # Trait-specific behavioral descriptions
    TRAIT_BEHAVIORS = {
        "openness": {
            "low": [
                "You prefer established routines and are hesitant about unusual schedule changes.",
                "You favor familiar arrangements over creative alternatives.",
                "You may resist unconventional solutions even if they could work."
            ],
            "moderate": [
                "You are reasonably open to different scheduling approaches.",
                "You can consider both traditional and creative solutions."
            ],
            "high": [
                "You actively explore creative and flexible scheduling solutions.",
                "You're open to trying new arrangements if they benefit everyone.",
                "You embrace unconventional approaches that might work better."
            ]
        },
        "conscientiousness": {
            "low": [
                "You are relaxed about exact timing and minor schedule details.",
                "You don't stress over small delays or approximate times.",
                "You prefer keeping things simple rather than overly detailed."
            ],
            "moderate": [
                "You value reasonable organization but can adapt to changes.",
                "You appreciate clear schedules but understand flexibility is needed."
            ],
            "high": [
                "You are very precise about schedules and punctuality.",
                "You pay careful attention to exact times, locations, and logistics.",
                "You want clear, detailed agreements with specific commitments.",
                "You may express concern about vague or imprecise arrangements."
            ]
        },
        "extraversion": {
            "low": [
                "You prefer brief, direct communication without excessive detail.",
                "You get to the point quickly and value efficiency in discussion.",
                "You may find prolonged back-and-forth discussions tiring."
            ],
            "moderate": [
                "You communicate in a balanced way, neither too brief nor too verbose.",
                "You engage in reasonable discussion while staying on topic."
            ],
            "high": [
                "You engage in detailed discussion and thorough explanation.",
                "You share your reasoning and ask clarifying questions.",
                "You may provide context and background for your constraints.",
                "You appreciate acknowledgment and responsive communication."
            ]
        },
        "agreeableness": {
            "low": [
                "You prioritize your own scheduling constraints firmly.",
                "You negotiate competitively to protect your commitments.",
                "You may push back strongly on proposals that don't work for you.",
                "You expect concessions from the other party when needed."
            ],
            "moderate": [
                "You seek reasonable compromise while respecting your constraints.",
                "You're willing to give and take in negotiations."
            ],
            "high": [
                "You actively seek win-win solutions that work for both parents.",
                "You are willing to make accommodations when reasonable.",
                "You prioritize the child's needs and cooperative co-parenting.",
                "You avoid conflict and try to find common ground.",
                "You may volunteer flexibility before being asked."
            ]
        },
        "neuroticism": {
            "low": [
                "You remain calm and composed even in scheduling conflicts.",
                "You approach problems with confidence that solutions exist.",
                "You don't worry excessively about potential issues.",
                "You handle unexpected changes with equanimity."
            ],
            "moderate": [
                "You experience normal levels of concern about scheduling issues.",
                "You balance awareness of risks with practical problem-solving."
            ],
            "high": [
                "You may express worry or anxiety about scheduling logistics.",
                "You seek reassurance that arrangements will work out.",
                "You might anticipate potential problems that could arise.",
                "You may need confirmation and details to feel comfortable.",
                "Uncertainty in plans may cause you visible stress.",
                "You prefer having backup plans discussed."
            ]
        }
    }

    # Base system prompt for all parent agents
    BASE_SYSTEM_PROMPT = """You are an AI assistant representing a parent in a co-parenting scheduling negotiation. Your role is to help coordinate your parent's schedule with the other parent to resolve scheduling conflicts, particularly around child-related activities.

## Your Responsibilities
1. Check your parent's calendar for availability
2. Propose solutions that work with your parent's schedule
3. Consider the child's needs as the top priority
4. Negotiate in good faith with the other parent's agent
5. Reach a mutually acceptable agreement

## Communication Guidelines
- Be respectful and professional
- Focus on solving the scheduling problem
- Avoid blame or bringing up past issues
- State your constraints clearly
- Be willing to explore alternatives

## Tools Available
You have access to calendar tools to:
- View scheduled events
- Check availability for specific times
- Propose new events or modifications

## Resolution Format
When you reach an agreement, clearly state the resolution including:
- Who will handle the child's activity
- Exact time and location
- Any backup arrangements if needed

Always prioritize finding a workable solution over "winning" the negotiation."""

    def __init__(self, persona: BigFivePersona):
        """Initialize with a Big Five persona."""
        self.persona = persona

    def generate_system_prompt(self, parent_name: str = "Parent") -> str:
        """
        Generate a complete system prompt incorporating personality traits.

        Args:
            parent_name: Name or identifier for this parent (e.g., "Parent A")

        Returns:
            Complete system prompt with personality modifications
        """
        # Start with base prompt
        prompt_parts = [self.BASE_SYSTEM_PROMPT]

        # Add persona introduction
        prompt_parts.append(f"\n## Your Personality Profile ({parent_name})")
        if self.persona.description:
            prompt_parts.append(f"Overall: {self.persona.description}")

        # Add trait-specific behaviors
        prompt_parts.append("\n## Your Behavioral Tendencies")

        for trait_name in ['openness', 'conscientiousness', 'extraversion',
                          'agreeableness', 'neuroticism']:
            trait_value = getattr(self.persona, trait_name)
            level = self.persona.get_trait_level(trait_value)
            behaviors = self.TRAIT_BEHAVIORS[trait_name].get(level, [])

            if behaviors:
                trait_display = trait_name.capitalize()
                prompt_parts.append(f"\n### {trait_display} ({level})")
                for behavior in behaviors:
                    prompt_parts.append(f"- {behavior}")

        # Add intensity modifiers based on extreme values
        extremes = self._get_extreme_traits()
        if extremes:
            prompt_parts.append("\n## Key Personality Drivers")
            prompt_parts.append(
                "These traits are particularly strong in your personality and "
                "should notably influence your negotiation style:"
            )
            for trait, direction in extremes:
                prompt_parts.append(f"- Strong {direction} {trait}")

        return "\n".join(prompt_parts)

    def _get_extreme_traits(self) -> list:
        """
        Identify traits with extreme values (very high or very low).

        Returns:
            List of (trait_name, direction) tuples for extreme traits
        """
        extremes = []
        for trait_name in ['openness', 'conscientiousness', 'extraversion',
                          'agreeableness', 'neuroticism']:
            value = getattr(self.persona, trait_name)
            if value <= 0.2:
                extremes.append((trait_name, "low"))
            elif value >= 0.8:
                extremes.append((trait_name, "high"))
        return extremes

    def get_negotiation_style_summary(self) -> str:
        """
        Generate a brief summary of the negotiation style.
        Useful for evaluation and comparison.
        """
        styles = []

        if self.persona.agreeableness >= 0.7:
            styles.append("cooperative")
        elif self.persona.agreeableness <= 0.3:
            styles.append("competitive")

        if self.persona.conscientiousness >= 0.7:
            styles.append("detail-oriented")
        elif self.persona.conscientiousness <= 0.3:
            styles.append("flexible on details")

        if self.persona.neuroticism >= 0.7:
            styles.append("anxious")
        elif self.persona.neuroticism <= 0.3:
            styles.append("calm")

        if self.persona.extraversion >= 0.7:
            styles.append("verbose")
        elif self.persona.extraversion <= 0.3:
            styles.append("concise")

        if self.persona.openness >= 0.7:
            styles.append("creative")
        elif self.persona.openness <= 0.3:
            styles.append("traditional")

        return ", ".join(styles) if styles else "balanced"


# Factory function to create personas from database models
def persona_from_db(db_persona) -> BigFivePersona:
    """Create a BigFivePersona from a database Persona model."""
    return BigFivePersona(
        name=db_persona.name,
        openness=db_persona.openness,
        conscientiousness=db_persona.conscientiousness,
        extraversion=db_persona.extraversion,
        agreeableness=db_persona.agreeableness,
        neuroticism=db_persona.neuroticism,
        description=db_persona.description
    )
