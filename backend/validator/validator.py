"""Citation validator: verifies every file:line claim against the actual repo."""
import re
import os
import logging
from pathlib import Path
from typing import List, Dict, Any, Tuple, Optional

logger = logging.getLogger(__name__)

# Patterns to extract citations from LLM output
CITATION_PATTERNS = [
    # file.py:123 or file.py:123-456
    re.compile(r'`?([a-zA-Z0-9_/\\.-]+\.py):(\d+)(?:-(\d+))?`?'),
    # file.py, line 123
    re.compile(r'`?([a-zA-Z0-9_/\\.-]+\.py)`?,?\s+line\s+(\d+)'),
    # function_name (file.py:123)
    re.compile(r'\(([a-zA-Z0-9_/\\.-]+\.py):(\d+)\)'),
]

COMMIT_PATTERN = re.compile(r'\b([0-9a-f]{7,40})\b')
FUNCTION_PATTERN = re.compile(r'`([a-zA-Z_][a-zA-Z0-9_.]+)\(\)`')


class Citation:
    def __init__(self, file: str, start_line: int, end_line: Optional[int] = None,
                 function: Optional[str] = None, commit: Optional[str] = None,
                 raw: str = ""):
        self.file = file
        self.start_line = start_line
        self.end_line = end_line or start_line
        self.function = function
        self.commit = commit
        self.raw = raw
        self.is_valid = False
        self.validation_note = ""

    def to_dict(self):
        return {
            "file": self.file,
            "start_line": self.start_line,
            "end_line": self.end_line,
            "function": self.function,
            "commit": self.commit,
            "raw": self.raw,
            "is_valid": self.is_valid,
            "validation_note": self.validation_note,
        }


class CitationValidator:
    """Validates citations in LLM responses against actual repo content."""

    def __init__(self, repo_path: str, commits: Optional[List[Dict]] = None,
                 modules: Optional[List] = None):
        self.repo_path = repo_path
        self.commits = {c["short_hash"]: c for c in (commits or [])}
        self.commits.update({c["hash"][:8]: c for c in (commits or [])})
        # Build file+function index from modules
        self._file_line_counts: Dict[str, int] = {}
        self._function_locations: Dict[str, Tuple[str, int, int]] = {}
        if modules:
            self._build_index(modules)

    def _build_index(self, modules):
        for module in modules:
            if module.error:
                continue
            rel_path = os.path.relpath(module.file_path, self.repo_path)
            self._file_line_counts[rel_path] = module.lines
            self._file_line_counts[rel_path.replace("\\", "/")] = module.lines
            for func in module.functions:
                self._function_locations[func.name] = (rel_path, func.start_line, func.end_line)
                self._function_locations[func.full_name] = (rel_path, func.start_line, func.end_line)

    def extract_citations(self, text: str) -> List[Citation]:
        """Extract all file:line citations from text."""
        citations = []
        seen = set()

        for pattern in CITATION_PATTERNS:
            for match in pattern.finditer(text):
                groups = match.groups()
                file_path = groups[0]
                start_line = int(groups[1])
                end_line = int(groups[2]) if len(groups) > 2 and groups[2] else start_line

                key = (file_path, start_line)
                if key in seen:
                    continue
                seen.add(key)
                citations.append(Citation(
                    file=file_path,
                    start_line=start_line,
                    end_line=end_line,
                    raw=match.group(0),
                ))

        return citations

    def validate_citations(self, citations: List[Citation]) -> List[Citation]:
        """Validate each citation against the indexed repo."""
        for citation in citations:
            citation.is_valid, citation.validation_note = self._validate_one(citation)
        return citations

    def _validate_one(self, citation: Citation) -> Tuple[bool, str]:
        """Return (is_valid, note)."""
        fp = citation.file
        fp_normalized = fp.replace("\\", "/")

        # Check if file exists (relative to repo)
        abs_path = os.path.join(self.repo_path, fp)
        abs_path_norm = os.path.join(self.repo_path, fp_normalized)

        if not (os.path.exists(abs_path) or os.path.exists(abs_path_norm)):
            # Try partial match
            found = False
            for root, _, files in os.walk(self.repo_path):
                for f in files:
                    full = os.path.join(root, f)
                    if full.endswith(fp.replace("/", os.sep)):
                        abs_path = full
                        found = True
                        break
                if found:
                    break
            if not found:
                return False, f"File not found: {fp}"

        # Check line range
        max_lines = self._file_line_counts.get(fp) or self._file_line_counts.get(fp_normalized)
        if max_lines is None:
            # Count lines directly
            try:
                with open(abs_path, encoding="utf-8", errors="replace") as f:
                    max_lines = sum(1 for _ in f)
            except Exception:
                return True, "File exists (line count unavailable)"

        if citation.start_line < 1 or citation.start_line > max_lines:
            return False, f"Line {citation.start_line} out of range (file has {max_lines} lines)"

        if citation.end_line > max_lines:
            citation.end_line = max_lines  # clamp

        return True, "Valid"

    def validate_text(self, text: str) -> Dict[str, Any]:
        """Extract, validate all citations in text, return summary."""
        citations = self.extract_citations(text)
        validated = self.validate_citations(citations)
        valid_count = sum(1 for c in validated if c.is_valid)
        return {
            "total": len(validated),
            "valid": valid_count,
            "invalid": len(validated) - valid_count,
            "citations": [c.to_dict() for c in validated],
        }

    def annotate_response(self, text: str, validation_result: Dict) -> str:
        """Add validation badges to invalid citations in the response text."""
        for citation in validation_result.get("citations", []):
            if not citation["is_valid"] and citation["raw"]:
                replacement = f"{citation['raw']} ⚠️[unverified: {citation['validation_note']}]"
                text = text.replace(citation["raw"], replacement, 1)
        return text
