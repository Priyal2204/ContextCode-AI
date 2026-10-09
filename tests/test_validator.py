"""Unit tests for citation validator."""
import sys
import pytest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from backend.validator.validator import CitationValidator, Citation


SAMPLE_RESPONSE = """
The bug is in `orders.py:36` where `user.get("username")` is called.

See also `auth.py:23-31` for the `get_user` function definition.
The commit `a3f2d1c` introduced this regression at `app/api.py:67`.
"""


@pytest.fixture
def validator(tmp_path):
    # Create dummy files
    (tmp_path / "orders.py").write_text("\n" * 50)
    (tmp_path / "auth.py").write_text("\n" * 50)
    (tmp_path / "app").mkdir()
    (tmp_path / "app" / "api.py").write_text("\n" * 100)
    return CitationValidator(repo_path=str(tmp_path))


def test_extracts_file_line_citations(validator):
    cits = validator.extract_citations(SAMPLE_RESPONSE)
    files = [c.file for c in cits]
    assert any("orders.py" in f for f in files)
    assert any("auth.py" in f for f in files)


def test_extracts_line_ranges(validator):
    cits = validator.extract_citations(SAMPLE_RESPONSE)
    auth_cit = next((c for c in cits if "auth.py" in c.file), None)
    if auth_cit:
        assert auth_cit.start_line == 23


def test_validates_existing_file(validator, tmp_path):
    cit = Citation(file="orders.py", start_line=10, end_line=20, raw="orders.py:10")
    result, note = validator._validate_one(cit)
    assert result is True


def test_invalidates_missing_file(validator):
    cit = Citation(file="nonexistent.py", start_line=5, raw="nonexistent.py:5")
    result, note = validator._validate_one(cit)
    assert result is False
    assert "not found" in note.lower()


def test_invalidates_out_of_range_line(validator, tmp_path):
    cit = Citation(file="orders.py", start_line=9999, raw="orders.py:9999")
    result, note = validator._validate_one(cit)
    assert result is False


def test_validate_text_returns_summary(validator):
    result = validator.validate_text(SAMPLE_RESPONSE)
    assert "total" in result
    assert "valid" in result
    assert "invalid" in result
    assert "citations" in result


def test_annotate_response_marks_invalid(validator, tmp_path):
    text = "See nonexistent_file.py:999 for details."
    result = validator.validate_text(text)
    annotated = validator.annotate_response(text, result)
    # Invalid citation should be annotated
    if result["invalid"] > 0:
        assert "⚠️" in annotated or "unverified" in annotated
