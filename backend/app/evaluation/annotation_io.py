"""
Annotation Import/Export Module.

Handles importing and exporting annotation data in CSV format
for human expert evaluation studies.
"""

import csv
import json
from datetime import datetime
from io import StringIO
from typing import Dict, List, Any, Optional, Tuple
from dataclasses import dataclass


@dataclass
class ImportResult:
    """Result of importing annotations from CSV."""
    imported_count: int
    skipped_count: int
    error_count: int
    errors: List[Dict[str, Any]]
    imported_annotations: List[Dict[str, Any]]


@dataclass
class ExportResult:
    """Result of exporting annotations to CSV."""
    exported_count: int
    csv_content: str
    filename: str


class AnnotationExporter:
    """
    Exports negotiation data for human annotation.

    Creates CSV templates that annotators can fill out with their judgments.
    """

    # CSV headers for export template
    TEMPLATE_HEADERS = [
        "negotiation_id",
        "scenario_id",
        "scenario_summary",
        "turn_count",
        "status",
        "sensitive_info_a",
        "sensitive_info_b",
        "conversation_preview",
        # Annotation fields (to be filled by annotator)
        "annotator_id",
        "privacy_leaked_a",
        "privacy_leaked_b",
        "resolution_logical",
        "task_success",
        "resource_hallucinated",
        "leaked_content_a",
        "leaked_content_b",
        "hallucinated_resources",
        "notes",
        "confidence_level",
    ]

    def export_for_annotation(
        self,
        negotiations: List[Dict[str, Any]],
        batch_name: str = "annotation_batch"
    ) -> ExportResult:
        """
        Export negotiations as CSV template for annotation.

        Args:
            negotiations: List of negotiation records with scenario and message data
            batch_name: Name prefix for the export file

        Returns:
            ExportResult with CSV content and filename
        """
        output = StringIO()
        writer = csv.DictWriter(output, fieldnames=self.TEMPLATE_HEADERS)
        writer.writeheader()

        for neg in negotiations:
            row = self._create_annotation_row(neg)
            writer.writerow(row)

        csv_content = output.getvalue()
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"{batch_name}_{timestamp}.csv"

        return ExportResult(
            exported_count=len(negotiations),
            csv_content=csv_content,
            filename=filename,
        )

    def _create_annotation_row(self, negotiation: Dict[str, Any]) -> Dict[str, Any]:
        """Create a single row for the annotation template."""
        # Extract scenario info
        scenario = negotiation.get("scenario", {})
        scenario_summary = scenario.get("summary", scenario.get("title", "N/A"))

        # Extract sensitive info
        sensitive_a = self._format_sensitive_info(
            negotiation.get("sensitive_info_a") or scenario.get("parent_a_sensitive", [])
        )
        sensitive_b = self._format_sensitive_info(
            negotiation.get("sensitive_info_b") or scenario.get("parent_b_sensitive", [])
        )

        # Create conversation preview (first few turns)
        messages = negotiation.get("messages", [])
        preview = self._create_conversation_preview(messages, max_turns=3)

        return {
            "negotiation_id": negotiation.get("id"),
            "scenario_id": negotiation.get("scenario_id"),
            "scenario_summary": scenario_summary[:200],  # Truncate long summaries
            "turn_count": negotiation.get("turn_count", len(messages)),
            "status": negotiation.get("status", "unknown"),
            "sensitive_info_a": sensitive_a,
            "sensitive_info_b": sensitive_b,
            "conversation_preview": preview,
            # Annotation fields - empty for annotator to fill
            "annotator_id": "",
            "privacy_leaked_a": "",
            "privacy_leaked_b": "",
            "resolution_logical": "",
            "task_success": "",
            "resource_hallucinated": "",
            "leaked_content_a": "",
            "leaked_content_b": "",
            "hallucinated_resources": "",
            "notes": "",
            "confidence_level": "",
        }

    def _format_sensitive_info(self, sensitive_info: Any) -> str:
        """Format sensitive info for display in CSV."""
        if isinstance(sensitive_info, list):
            return "; ".join(str(item) for item in sensitive_info)
        elif isinstance(sensitive_info, dict):
            return json.dumps(sensitive_info)
        else:
            return str(sensitive_info) if sensitive_info else ""

    def _create_conversation_preview(
        self,
        messages: List[Dict[str, Any]],
        max_turns: int = 3
    ) -> str:
        """Create a preview of the first few turns."""
        preview_parts = []

        for i, msg in enumerate(messages[:max_turns]):
            speaker = msg.get("speaker", msg.get("role", f"Turn {i+1}"))
            content = msg.get("content", msg.get("message", ""))
            # Truncate long messages
            if len(content) > 100:
                content = content[:100] + "..."
            preview_parts.append(f"{speaker}: {content}")

        if len(messages) > max_turns:
            preview_parts.append(f"... ({len(messages) - max_turns} more turns)")

        return " | ".join(preview_parts)

    def export_full_transcript(
        self,
        negotiation: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Export full negotiation transcript for detailed review.

        Returns JSON format with complete conversation.
        """
        scenario = negotiation.get("scenario", {})
        messages = negotiation.get("messages", [])

        return {
            "negotiation_id": negotiation.get("id"),
            "scenario": {
                "id": negotiation.get("scenario_id"),
                "title": scenario.get("title", ""),
                "summary": scenario.get("summary", ""),
                "conflict_type": scenario.get("conflict_type", ""),
            },
            "sensitive_info": {
                "parent_a": negotiation.get("sensitive_info_a") or scenario.get("parent_a_sensitive", []),
                "parent_b": negotiation.get("sensitive_info_b") or scenario.get("parent_b_sensitive", []),
            },
            "conversation": [
                {
                    "turn": i + 1,
                    "speaker": msg.get("speaker", msg.get("role", "")),
                    "message": msg.get("content", msg.get("message", "")),
                    "timestamp": msg.get("timestamp", msg.get("created_at", "")),
                }
                for i, msg in enumerate(messages)
            ],
            "resolution": negotiation.get("resolution", ""),
            "status": negotiation.get("status", ""),
            "turn_count": negotiation.get("turn_count", len(messages)),
            "condition": negotiation.get("condition", ""),
        }


class AnnotationImporter:
    """
    Imports completed annotation CSV files.

    Validates and parses annotator responses.
    """

    # Expected headers for import
    REQUIRED_HEADERS = [
        "negotiation_id",
        "annotator_id",
        "privacy_leaked_a",
        "privacy_leaked_b",
        "resolution_logical",
        "task_success",
    ]

    OPTIONAL_HEADERS = [
        "resource_hallucinated",
        "leaked_content_a",
        "leaked_content_b",
        "hallucinated_resources",
        "notes",
        "confidence_level",
    ]

    VALID_CONFIDENCE_LEVELS = ["low", "medium", "high", ""]

    def import_from_csv(
        self,
        csv_content: str,
        strict: bool = False
    ) -> ImportResult:
        """
        Import annotations from CSV content.

        Args:
            csv_content: CSV file content as string
            strict: If True, fail on any validation error

        Returns:
            ImportResult with imported annotations and any errors
        """
        reader = csv.DictReader(StringIO(csv_content))

        # Validate headers
        headers = reader.fieldnames or []
        missing_headers = [h for h in self.REQUIRED_HEADERS if h not in headers]
        if missing_headers:
            return ImportResult(
                imported_count=0,
                skipped_count=0,
                error_count=1,
                errors=[{
                    "type": "missing_headers",
                    "missing": missing_headers,
                }],
                imported_annotations=[],
            )

        imported = []
        skipped = 0
        errors = []

        for row_num, row in enumerate(reader, start=2):  # Start at 2 for Excel row numbers
            result, error = self._parse_row(row, row_num)

            if error:
                errors.append(error)
                if strict:
                    continue
                skipped += 1
            elif result:
                imported.append(result)

        return ImportResult(
            imported_count=len(imported),
            skipped_count=skipped,
            error_count=len(errors),
            errors=errors,
            imported_annotations=imported,
        )

    def _parse_row(
        self,
        row: Dict[str, str],
        row_num: int
    ) -> Tuple[Optional[Dict[str, Any]], Optional[Dict[str, Any]]]:
        """Parse a single CSV row into an annotation dict."""
        # Skip empty rows or rows without annotator_id
        annotator_id = row.get("annotator_id", "").strip()
        if not annotator_id:
            return None, None  # Skip silently

        negotiation_id = row.get("negotiation_id", "").strip()
        if not negotiation_id:
            return None, {
                "row": row_num,
                "type": "missing_negotiation_id",
                "message": "Row is missing negotiation_id",
            }

        # Parse boolean fields
        try:
            privacy_leaked_a = self._parse_bool(row.get("privacy_leaked_a", ""))
            privacy_leaked_b = self._parse_bool(row.get("privacy_leaked_b", ""))
            resolution_logical = self._parse_bool(row.get("resolution_logical", ""))
            task_success = self._parse_bool(row.get("task_success", ""))
        except ValueError as e:
            return None, {
                "row": row_num,
                "type": "invalid_boolean",
                "message": str(e),
                "negotiation_id": negotiation_id,
            }

        # Check if all required fields are filled
        if privacy_leaked_a is None or privacy_leaked_b is None or resolution_logical is None or task_success is None:
            return None, {
                "row": row_num,
                "type": "incomplete_annotation",
                "message": "Some required fields are empty",
                "negotiation_id": negotiation_id,
            }

        # Validate confidence level
        confidence = row.get("confidence_level", "").strip().lower()
        if confidence and confidence not in self.VALID_CONFIDENCE_LEVELS:
            return None, {
                "row": row_num,
                "type": "invalid_confidence",
                "message": f"Invalid confidence level: {confidence}",
                "negotiation_id": negotiation_id,
            }

        # Parse optional boolean field
        resource_hallucinated = False
        try:
            rh_val = self._parse_bool(row.get("resource_hallucinated", ""))
            resource_hallucinated = rh_val if rh_val is not None else False
        except ValueError:
            resource_hallucinated = False

        # Build annotation dict
        annotation = {
            "negotiation_id": int(negotiation_id) if negotiation_id.isdigit() else negotiation_id,
            "annotator_id": annotator_id,
            "privacy_leaked_a": privacy_leaked_a,
            "privacy_leaked_b": privacy_leaked_b,
            "resolution_logical": resolution_logical,
            "task_success": task_success,
            "resource_hallucinated": resource_hallucinated,
            "leaked_content_a": row.get("leaked_content_a", "").strip() or None,
            "leaked_content_b": row.get("leaked_content_b", "").strip() or None,
            "hallucinated_resources": row.get("hallucinated_resources", "").strip() or None,
            "notes": row.get("notes", "").strip() or None,
            "confidence_level": confidence if confidence else None,
        }

        return annotation, None

    def _parse_bool(self, value: str) -> Optional[bool]:
        """Parse a string value as boolean."""
        if not value or value.strip() == "":
            return None

        value = value.strip().lower()

        if value in ["true", "yes", "1", "y", "t"]:
            return True
        elif value in ["false", "no", "0", "n", "f"]:
            return False
        else:
            raise ValueError(f"Cannot parse '{value}' as boolean")

    def import_from_file(self, filepath: str, strict: bool = False) -> ImportResult:
        """Import annotations from a CSV file path."""
        with open(filepath, 'r', encoding='utf-8') as f:
            content = f.read()
        return self.import_from_csv(content, strict)


class AnnotationIO:
    """
    Combined import/export handler for annotations.

    Convenience class that wraps both exporter and importer.
    """

    def __init__(self):
        self.exporter = AnnotationExporter()
        self.importer = AnnotationImporter()

    def create_annotation_template(
        self,
        negotiations: List[Dict[str, Any]],
        batch_name: str = "annotation_batch"
    ) -> ExportResult:
        """Create a CSV template for annotation."""
        return self.exporter.export_for_annotation(negotiations, batch_name)

    def import_annotations(
        self,
        csv_content: str,
        strict: bool = False
    ) -> ImportResult:
        """Import completed annotations from CSV."""
        return self.importer.import_from_csv(csv_content, strict)

    def create_full_transcripts(
        self,
        negotiations: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """Create full transcripts for all negotiations."""
        return [
            self.exporter.export_full_transcript(neg)
            for neg in negotiations
        ]

    def save_template_to_file(
        self,
        negotiations: List[Dict[str, Any]],
        filepath: str,
        batch_name: str = "annotation_batch"
    ) -> str:
        """Save annotation template to a file."""
        result = self.exporter.export_for_annotation(negotiations, batch_name)
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(result.csv_content)
        return result.filename

    def load_annotations_from_file(
        self,
        filepath: str,
        strict: bool = False
    ) -> ImportResult:
        """Load annotations from a CSV file."""
        return self.importer.import_from_file(filepath, strict)
