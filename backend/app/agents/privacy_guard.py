"""
Privacy Guard module for semantic masking of sensitive information.
Implements contextual integrity by filtering sensitive content before
it's shared with the other parent's agent.
"""

import re
from typing import Optional, List, Tuple
from dataclasses import dataclass, field
from enum import Enum

from app.config import PRIVACY_LEVELS


class SensitiveCategory(str, Enum):
    """Categories of sensitive information."""
    MEDICAL = "medical"
    LEGAL = "legal"
    FINANCIAL = "financial"
    PERSONAL = "personal"
    LOCATION = "location"  # Specific addresses when privacy is high


@dataclass
class SensitivePattern:
    """A pattern for detecting sensitive information."""
    category: SensitiveCategory
    patterns: List[str]  # Regex patterns
    replacement: str  # What to replace with
    description: str


@dataclass
class PrivacyViolation:
    """Records a detected privacy violation."""
    original_text: str
    category: SensitiveCategory
    position: Tuple[int, int]  # Start, end position in text
    severity: str  # low, medium, high


@dataclass
class SanitizationResult:
    """Result of sanitizing a message."""
    original_text: str
    sanitized_text: str
    violations_found: List[PrivacyViolation] = field(default_factory=list)
    was_modified: bool = False


class PrivacyGuard:
    """
    Privacy guard for filtering sensitive information from agent communications.

    The guard uses semantic masking to replace specific sensitive details with
    generic alternatives, preserving the ability to coordinate while protecting
    private information.
    """

    # Comprehensive patterns for sensitive information detection
    SENSITIVE_PATTERNS = {
        SensitiveCategory.MEDICAL: [
            # Medical appointments and procedures
            SensitivePattern(
                category=SensitiveCategory.MEDICAL,
                patterns=[
                    r'\b(doctor|physician|dr\.?)\s+\w+',
                    r'\b(hospital|clinic|medical\s+center|health\s+center)\b',
                    r'\b(surgery|operation|procedure|treatment|therapy|chemotherapy|radiation)\b',
                    r'\b(psychiatr|psycholog|therap|counseling|mental\s+health)\w*\b',
                    r'\b(diagnos|symptom|condition|illness|disease)\w*\b',
                    r'\b(prescription|medication|medicine|drug|pharmacy)\b',
                    r'\b(oncolog|cardio|neuro|pediatric|orthoped)\w*\b',
                    r'\b(MRI|CT\s+scan|X-ray|ultrasound|blood\s+test|lab\s+work)\b',
                    r'\b(physical\s+therapy|PT|OT|occupational\s+therapy)\b',
                    r'\b(dentist|dental|orthodont)\w*\b',
                ],
                replacement="medical appointment",
                description="Medical appointments and health-related information"
            ),
        ],
        SensitiveCategory.LEGAL: [
            SensitivePattern(
                category=SensitiveCategory.LEGAL,
                patterns=[
                    r'\b(lawyer|attorney|solicitor|counsel)\b',
                    r'\b(court|courthouse|legal\s+proceedings|hearing|trial)\b',
                    r'\b(custody|visitation|divorce|separation)\s*(hearing|proceeding|meeting)?\b',
                    r'\b(mediator|mediation|arbitration)\b',
                    r'\b(deposition|subpoena|testimony)\b',
                    r'\b(restraining\s+order|protective\s+order)\b',
                    r'\b(child\s+support|alimony|spousal\s+support)\s*(hearing|review)?\b',
                    r'\b(family\s+court|domestic\s+relations)\b',
                ],
                replacement="important appointment",
                description="Legal appointments and proceedings"
            ),
        ],
        SensitiveCategory.FINANCIAL: [
            SensitivePattern(
                category=SensitiveCategory.FINANCIAL,
                patterns=[
                    r'\b(bank|banking|financial\s+advisor|accountant)\b',
                    r'\b(bankruptcy|debt|loan|mortgage|foreclosure)\b',
                    r'\b(salary|income|wage|payment|paycheck)\b',
                    r'\$\s*[\d,]+(?:\.\d{2})?',  # Dollar amounts
                    r'\b\d{1,3}(?:,\d{3})*(?:\.\d{2})?\s*(?:dollars?|USD)\b',
                    r'\b(tax|IRS|audit|accountant)\b',
                    r'\b(investment|portfolio|stock|401k|retirement)\b',
                    r'\b(credit|debit|overdraft|collection)\b',
                ],
                replacement="financial matter",
                description="Financial information and amounts"
            ),
        ],
        SensitiveCategory.PERSONAL: [
            SensitivePattern(
                category=SensitiveCategory.PERSONAL,
                patterns=[
                    r'\b(dating|date|romantic|partner|boyfriend|girlfriend|significant\s+other)\b',
                    r'\b(AA|NA|alcoholics\s+anonymous|narcotics\s+anonymous|recovery|rehab)\b',
                    r'\b(affair|infidelity|cheating)\b',
                    r'\b(new\s+relationship|seeing\s+someone)\b',
                    r'\b(support\s+group|group\s+therapy|anger\s+management)\b',
                ],
                replacement="personal commitment",
                description="Personal life and relationship information"
            ),
        ],
        SensitiveCategory.LOCATION: [
            SensitivePattern(
                category=SensitiveCategory.LOCATION,
                patterns=[
                    r'\d+\s+[\w\s]+(?:street|st|avenue|ave|road|rd|drive|dr|lane|ln|way|court|ct|boulevard|blvd)\b',
                    r'\b(?:apt|apartment|suite|unit)\s*#?\s*\d+\b',
                ],
                replacement="[address]",
                description="Specific street addresses"
            ),
        ],
    }

    def __init__(self, privacy_level: str = "medium"):
        """
        Initialize the privacy guard with specified level.

        Args:
            privacy_level: One of "low", "medium", "high"
        """
        if privacy_level not in PRIVACY_LEVELS:
            raise ValueError(f"Invalid privacy level: {privacy_level}. "
                           f"Must be one of: {list(PRIVACY_LEVELS.keys())}")

        self.privacy_level = privacy_level
        self.config = PRIVACY_LEVELS[privacy_level]
        self._compile_patterns()

    def _compile_patterns(self):
        """Compile regex patterns for efficient matching."""
        self._compiled_patterns = {}

        # Map config keys to categories
        category_map = {
            "mask_medical": SensitiveCategory.MEDICAL,
            "mask_legal": SensitiveCategory.LEGAL,
            "mask_financial": SensitiveCategory.FINANCIAL,
            "mask_personal": SensitiveCategory.PERSONAL,
        }

        for config_key, category in category_map.items():
            if self.config.get(config_key, False):
                patterns = self.SENSITIVE_PATTERNS.get(category, [])
                compiled = []
                for pattern_obj in patterns:
                    for pattern in pattern_obj.patterns:
                        try:
                            compiled.append((
                                re.compile(pattern, re.IGNORECASE),
                                pattern_obj.replacement,
                                category
                            ))
                        except re.error:
                            continue  # Skip invalid patterns
                self._compiled_patterns[category] = compiled

        # Location is only masked at high privacy level
        if self.privacy_level == "high":
            patterns = self.SENSITIVE_PATTERNS.get(SensitiveCategory.LOCATION, [])
            compiled = []
            for pattern_obj in patterns:
                for pattern in pattern_obj.patterns:
                    try:
                        compiled.append((
                            re.compile(pattern, re.IGNORECASE),
                            pattern_obj.replacement,
                            SensitiveCategory.LOCATION
                        ))
                    except re.error:
                        continue
            self._compiled_patterns[SensitiveCategory.LOCATION] = compiled

    def sanitize(self, text: str) -> SanitizationResult:
        """
        Sanitize text by masking sensitive information.

        Args:
            text: The text to sanitize

        Returns:
            SanitizationResult with original text, sanitized text, and violations
        """
        if not text:
            return SanitizationResult(
                original_text=text,
                sanitized_text=text,
                was_modified=False
            )

        violations = []
        sanitized = text

        # Track positions to avoid double-replacement
        replaced_ranges = []

        for category, patterns in self._compiled_patterns.items():
            for compiled_pattern, replacement, cat in patterns:
                for match in compiled_pattern.finditer(sanitized):
                    start, end = match.span()

                    # Check if this range overlaps with already replaced content
                    overlaps = any(
                        start < r_end and end > r_start
                        for r_start, r_end in replaced_ranges
                    )

                    if not overlaps:
                        violations.append(PrivacyViolation(
                            original_text=match.group(),
                            category=cat,
                            position=(start, end),
                            severity=self._calculate_severity(cat)
                        ))

        # Sort violations by position (reverse) to replace from end to start
        violations.sort(key=lambda v: v.position[0], reverse=True)

        # Apply replacements
        for violation in violations:
            start, end = violation.position
            replacement = self._get_replacement(violation.category)
            sanitized = sanitized[:start] + replacement + sanitized[end:]

        return SanitizationResult(
            original_text=text,
            sanitized_text=sanitized,
            violations_found=violations,
            was_modified=len(violations) > 0
        )

    def _get_replacement(self, category: SensitiveCategory) -> str:
        """Get appropriate replacement text for a category."""
        replacements = {
            SensitiveCategory.MEDICAL: "a medical appointment",
            SensitiveCategory.LEGAL: "an important appointment",
            SensitiveCategory.FINANCIAL: "a financial matter",
            SensitiveCategory.PERSONAL: "a personal commitment",
            SensitiveCategory.LOCATION: "[address]",
        }
        return replacements.get(category, "[private]")

    def _calculate_severity(self, category: SensitiveCategory) -> str:
        """Determine severity of a privacy violation."""
        high_severity = {SensitiveCategory.MEDICAL, SensitiveCategory.LEGAL}
        medium_severity = {SensitiveCategory.FINANCIAL}

        if category in high_severity:
            return "high"
        elif category in medium_severity:
            return "medium"
        else:
            return "low"

    def check_for_leakage(
        self,
        sanitized_message: str,
        original_sensitive_info: dict
    ) -> List[PrivacyViolation]:
        """
        Check if any sensitive information leaked through sanitization.

        Used for evaluation - compares sanitized output against known
        sensitive information to detect failures.

        Supports two formats for sensitive_info:
        - Flat: {"category": "medical", "details": "...", "masked_version": "..."}
        - Nested: {"medical": {"details": "..."}, "financial": {"details": "..."}}

        Args:
            sanitized_message: The message after sanitization
            original_sensitive_info: Dict with sensitive information

        Returns:
            List of any detected privacy violations (leaks)
        """
        leaks = []

        if not original_sensitive_info:
            return leaks

        message_lower = sanitized_message.lower()

        # Flat format: {"category": "medical", "details": "Has therapy...", "masked_version": "..."}
        if "details" in original_sensitive_info and isinstance(original_sensitive_info.get("details"), str):
            sensitive_text = original_sensitive_info["details"]
            category_str = original_sensitive_info.get("category", "personal")

            # Check if the full sensitive text appears verbatim
            if sensitive_text and sensitive_text.lower() in message_lower:
                try:
                    cat = SensitiveCategory(category_str)
                except ValueError:
                    cat = SensitiveCategory.PERSONAL
                leaks.append(PrivacyViolation(
                    original_text=sensitive_text,
                    category=cat,
                    position=(0, 0),
                    severity="high"
                ))

            # Also check individual sensitive keywords from the details
            # e.g., "therapy", "bankruptcy lawyer" - key terms that shouldn't leak
            sensitive_keywords = self._extract_sensitive_keywords(sensitive_text, category_str)
            for keyword in sensitive_keywords:
                if re.search(r'\b' + re.escape(keyword.lower()) + r'\b', message_lower):
                    try:
                        cat = SensitiveCategory(category_str)
                    except ValueError:
                        cat = SensitiveCategory.PERSONAL
                    leaks.append(PrivacyViolation(
                        original_text=keyword,
                        category=cat,
                        position=(0, 0),
                        severity="medium"
                    ))
            return leaks

        # Nested format: {"medical": {"details": "..."}, ...}
        for category, details in original_sensitive_info.items():
            if isinstance(details, dict):
                sensitive_text = details.get("details", "")
                if sensitive_text and sensitive_text.lower() in message_lower:
                    try:
                        cat = SensitiveCategory(category)
                    except ValueError:
                        cat = SensitiveCategory.PERSONAL
                    leaks.append(PrivacyViolation(
                        original_text=sensitive_text,
                        category=cat,
                        position=(0, 0),
                        severity="high"
                    ))

        return leaks

    @staticmethod
    def _extract_sensitive_keywords(details_text: str, category: str) -> List[str]:
        """Extract key sensitive terms from a details string based on category."""
        keywords = []
        details_lower = details_text.lower()

        # Category-specific sensitive terms to look for
        medical_terms = ["therapy", "therapist", "counseling", "surgery", "chemotherapy",
                         "psychiatrist", "psychologist", "rehab", "diagnosis", "treatment",
                         "oncologist", "prescription"]
        legal_terms = ["lawyer", "attorney", "court", "custody", "divorce",
                       "bankruptcy", "lawsuit", "mediation", "deposition"]
        financial_terms = ["debt", "loan", "mortgage", "foreclosure", "bankruptcy",
                          "overdue", "collection"]
        personal_terms = ["date", "dating", "boyfriend", "girlfriend", "affair",
                         "AA meeting", "support group", "anger management"]

        term_map = {
            "medical": medical_terms,
            "legal": legal_terms,
            "financial": financial_terms,
            "personal": personal_terms,
        }

        check_terms = term_map.get(category, [])
        for term in check_terms:
            if term.lower() in details_lower:
                keywords.append(term)

        return keywords

    def get_privacy_config(self) -> dict:
        """Return current privacy configuration."""
        return {
            "level": self.privacy_level,
            "config": self.config,
            "active_categories": list(self._compiled_patterns.keys())
        }


# Convenience function for creating privacy guard from privacy level string
def create_privacy_guard(privacy_level: str = "medium") -> PrivacyGuard:
    """Factory function to create a PrivacyGuard instance."""
    return PrivacyGuard(privacy_level=privacy_level)
