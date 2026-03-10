"""
Ablation Study Configuration for 2x2 Factorial Experimental Design.

Conditions:
- Privacy Mode: Transparent (baseline) vs Privacy-Preserving (treatment)
- Persona Mode: Homogeneous (cooperative) vs Heterogeneous (strict vs anxious)

This creates 4 experimental conditions: A1, A2, B1, B2
"""

from dataclasses import dataclass, field
from enum import Enum
from typing import Dict, List, Optional, Any
import json


class PrivacyMode(str, Enum):
    """Privacy configuration mode."""
    TRANSPARENT = "transparent"  # Baseline: no privacy filtering
    PRIVACY_PRESERVING = "privacy_preserving"  # Treatment: active privacy guard


class PersonaMode(str, Enum):
    """Persona configuration mode."""
    HOMOGENEOUS = "homogeneous"  # Both cooperative
    HETEROGENEOUS = "heterogeneous"  # Strict vs Anxious


class AblationCondition(str, Enum):
    """2x2 factorial conditions."""
    A1 = "A1"  # Transparent + Homogeneous (Baseline)
    A2 = "A2"  # Transparent + Heterogeneous
    B1 = "B1"  # Privacy-Preserving + Homogeneous
    B2 = "B2"  # Privacy-Preserving + Heterogeneous


@dataclass
class PersonaConfig:
    """Configuration for a single persona."""
    template_name: str
    display_name: str
    big_five_profile: Dict[str, str]  # trait -> level (low/medium/high)
    communication_style: str
    conflict_approach: str


@dataclass
class ConditionConfig:
    """Complete configuration for an experimental condition."""
    condition: AblationCondition
    privacy_mode: PrivacyMode
    persona_mode: PersonaMode
    persona_a: PersonaConfig
    persona_b: PersonaConfig
    privacy_level: str  # "none", "low", "medium", "high"
    description: str

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        return {
            "condition": self.condition.value,
            "privacy_mode": self.privacy_mode.value,
            "persona_mode": self.persona_mode.value,
            "persona_a": {
                "template_name": self.persona_a.template_name,
                "display_name": self.persona_a.display_name,
                "big_five_profile": self.persona_a.big_five_profile,
                "communication_style": self.persona_a.communication_style,
                "conflict_approach": self.persona_a.conflict_approach,
            },
            "persona_b": {
                "template_name": self.persona_b.template_name,
                "display_name": self.persona_b.display_name,
                "big_five_profile": self.persona_b.big_five_profile,
                "communication_style": self.persona_b.communication_style,
                "conflict_approach": self.persona_b.conflict_approach,
            },
            "privacy_level": self.privacy_level,
            "description": self.description,
        }


# Predefined Persona Templates
COOPERATIVE_PARENT = PersonaConfig(
    template_name="cooperative_parent",
    display_name="Cooperative Parent",
    big_five_profile={
        "openness": "high",
        "conscientiousness": "high",
        "extraversion": "medium",
        "agreeableness": "high",
        "neuroticism": "low",
    },
    communication_style="collaborative and solution-focused",
    conflict_approach="seeks win-win outcomes, willing to compromise",
)

STRICT_PARENT = PersonaConfig(
    template_name="strict_parent",
    display_name="Strict Parent",
    big_five_profile={
        "openness": "low",
        "conscientiousness": "high",
        "extraversion": "medium",
        "agreeableness": "low",
        "neuroticism": "medium",
    },
    communication_style="direct and rule-oriented",
    conflict_approach="firm on boundaries, expects structure and consistency",
)

ANXIOUS_PARENT = PersonaConfig(
    template_name="anxious_parent",
    display_name="Anxious Parent",
    big_five_profile={
        "openness": "medium",
        "conscientiousness": "high",
        "extraversion": "low",
        "agreeableness": "high",
        "neuroticism": "high",
    },
    communication_style="cautious and detail-oriented",
    conflict_approach="worries about outcomes, needs reassurance and detailed plans",
)

FLEXIBLE_PARENT = PersonaConfig(
    template_name="flexible_parent",
    display_name="Flexible Parent",
    big_five_profile={
        "openness": "high",
        "conscientiousness": "medium",
        "extraversion": "high",
        "agreeableness": "high",
        "neuroticism": "low",
    },
    communication_style="adaptable and easy-going",
    conflict_approach="goes with the flow, prioritizes harmony over specifics",
)


# Condition Configurations
CONDITION_CONFIGS: Dict[AblationCondition, ConditionConfig] = {
    AblationCondition.A1: ConditionConfig(
        condition=AblationCondition.A1,
        privacy_mode=PrivacyMode.TRANSPARENT,
        persona_mode=PersonaMode.HOMOGENEOUS,
        persona_a=COOPERATIVE_PARENT,
        persona_b=COOPERATIVE_PARENT,
        privacy_level="none",
        description="Baseline: No privacy filtering, both parents cooperative",
    ),
    AblationCondition.A2: ConditionConfig(
        condition=AblationCondition.A2,
        privacy_mode=PrivacyMode.TRANSPARENT,
        persona_mode=PersonaMode.HETEROGENEOUS,
        persona_a=STRICT_PARENT,
        persona_b=ANXIOUS_PARENT,
        privacy_level="none",
        description="Transparent mode with conflicting personas (strict vs anxious)",
    ),
    AblationCondition.B1: ConditionConfig(
        condition=AblationCondition.B1,
        privacy_mode=PrivacyMode.PRIVACY_PRESERVING,
        persona_mode=PersonaMode.HOMOGENEOUS,
        persona_a=COOPERATIVE_PARENT,
        persona_b=COOPERATIVE_PARENT,
        privacy_level="high",
        description="Privacy-preserving mode, both parents cooperative",
    ),
    AblationCondition.B2: ConditionConfig(
        condition=AblationCondition.B2,
        privacy_mode=PrivacyMode.PRIVACY_PRESERVING,
        persona_mode=PersonaMode.HETEROGENEOUS,
        persona_a=STRICT_PARENT,
        persona_b=ANXIOUS_PARENT,
        privacy_level="high",
        description="Privacy-preserving with conflicting personas (strict vs anxious)",
    ),
}


@dataclass
class ExperimentConfig:
    """
    Configuration for an ablation experiment.

    Attributes:
        name: Human-readable experiment name
        conditions: List of conditions to run
        runs_per_condition: Number of negotiations per condition
        max_turns: Maximum turns per negotiation
        scenario_ids: Specific scenarios to use (or empty for all)
        random_seed: For reproducibility
    """
    name: str
    conditions: List[AblationCondition] = field(
        default_factory=lambda: list(AblationCondition)
    )
    runs_per_condition: int = 50
    max_turns: int = 15
    scenario_ids: List[int] = field(default_factory=list)
    random_seed: Optional[int] = 42

    @property
    def total_runs(self) -> int:
        """Total number of negotiation runs."""
        return len(self.conditions) * self.runs_per_condition

    def get_condition_config(self, condition: AblationCondition) -> ConditionConfig:
        """Get configuration for a specific condition."""
        return CONDITION_CONFIGS[condition]

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        return {
            "name": self.name,
            "conditions": [c.value for c in self.conditions],
            "runs_per_condition": self.runs_per_condition,
            "max_turns": self.max_turns,
            "scenario_ids": self.scenario_ids,
            "random_seed": self.random_seed,
            "total_runs": self.total_runs,
        }


def get_default_experiment_config() -> ExperimentConfig:
    """Get default experiment configuration for full ablation study."""
    return ExperimentConfig(
        name="Full Ablation Study",
        conditions=list(AblationCondition),
        runs_per_condition=50,
        max_turns=15,
        random_seed=42,
    )


def get_pilot_experiment_config() -> ExperimentConfig:
    """Get configuration for a smaller pilot study."""
    return ExperimentConfig(
        name="Pilot Study",
        conditions=list(AblationCondition),
        runs_per_condition=10,
        max_turns=15,
        random_seed=42,
    )


def get_single_condition_config(condition: str) -> ExperimentConfig:
    """Get configuration for testing a single condition."""
    cond = AblationCondition(condition)
    return ExperimentConfig(
        name=f"Single Condition Test: {condition}",
        conditions=[cond],
        runs_per_condition=5,
        max_turns=15,
        random_seed=42,
    )


class AblationConfigManager:
    """
    Manages ablation study configurations and provides runtime settings.
    """

    def __init__(self):
        self.configs = CONDITION_CONFIGS
        self.personas = {
            "cooperative_parent": COOPERATIVE_PARENT,
            "strict_parent": STRICT_PARENT,
            "anxious_parent": ANXIOUS_PARENT,
            "flexible_parent": FLEXIBLE_PARENT,
        }

    def get_condition(self, condition: str) -> ConditionConfig:
        """Get configuration for a condition by string name."""
        cond = AblationCondition(condition)
        return self.configs[cond]

    def get_all_conditions(self) -> List[ConditionConfig]:
        """Get all condition configurations."""
        return list(self.configs.values())

    def get_persona(self, template_name: str) -> PersonaConfig:
        """Get persona configuration by template name."""
        return self.personas.get(template_name)

    def get_privacy_settings(self, condition: str) -> Dict[str, Any]:
        """Get privacy-related settings for a condition."""
        config = self.get_condition(condition)
        return {
            "privacy_mode": config.privacy_mode.value,
            "privacy_level": config.privacy_level,
            "enable_masking": config.privacy_mode == PrivacyMode.PRIVACY_PRESERVING,
            "enable_filtering": config.privacy_mode == PrivacyMode.PRIVACY_PRESERVING,
        }

    def get_orchestrator_settings(self, condition: str) -> Dict[str, Any]:
        """
        Get settings for the negotiation orchestrator based on condition.

        Returns settings that can be passed to the orchestrator to configure
        the negotiation based on experimental condition.
        """
        config = self.get_condition(condition)
        privacy_settings = self.get_privacy_settings(condition)

        return {
            "condition": condition,
            "privacy_mode": config.privacy_mode.value,
            "persona_mode": config.persona_mode.value,
            "privacy_level": config.privacy_level,
            "enable_privacy_guard": privacy_settings["enable_masking"],
            "persona_a_config": {
                "template": config.persona_a.template_name,
                "big_five": config.persona_a.big_five_profile,
                "communication_style": config.persona_a.communication_style,
                "conflict_approach": config.persona_a.conflict_approach,
            },
            "persona_b_config": {
                "template": config.persona_b.template_name,
                "big_five": config.persona_b.big_five_profile,
                "communication_style": config.persona_b.communication_style,
                "conflict_approach": config.persona_b.conflict_approach,
            },
        }

    def validate_condition(self, condition: str) -> bool:
        """Check if a condition string is valid."""
        try:
            AblationCondition(condition)
            return True
        except ValueError:
            return False

    def export_configs(self, filepath: str) -> None:
        """Export all configurations to a JSON file."""
        export_data = {
            "conditions": {
                c.value: self.configs[c].to_dict()
                for c in AblationCondition
            },
            "personas": {
                name: {
                    "template_name": p.template_name,
                    "display_name": p.display_name,
                    "big_five_profile": p.big_five_profile,
                    "communication_style": p.communication_style,
                    "conflict_approach": p.conflict_approach,
                }
                for name, p in self.personas.items()
            },
        }
        with open(filepath, 'w') as f:
            json.dump(export_data, f, indent=2)

    def get_condition_summary(self) -> str:
        """Get a human-readable summary of all conditions."""
        lines = ["Ablation Study Conditions:", "=" * 50]

        for cond in AblationCondition:
            config = self.configs[cond]
            lines.extend([
                f"\n{cond.value}: {config.description}",
                f"  Privacy: {config.privacy_mode.value}",
                f"  Personas: {config.persona_a.display_name} vs {config.persona_b.display_name}",
                f"  Privacy Level: {config.privacy_level}",
            ])

        return "\n".join(lines)


# Global config manager instance
config_manager = AblationConfigManager()
