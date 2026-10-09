"""Unit tests for the code parser module."""
import os
import sys
import tempfile
import pytest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from backend.parser_module.parser import CodeParser


SAMPLE_CODE = '''"""Sample module for testing."""
import os
from typing import Optional


GLOBAL_VAR = "test"


class UserService:
    """Handles user operations."""
    
    def __init__(self, db):
        self.db = db
    
    def get_user(self, user_id: int) -> Optional[dict]:
        """Fetch user by ID."""
        return self.db.find(user_id)
    
    def create_user(self, name: str, email: str) -> dict:
        """Create a new user."""
        if not name:
            raise ValueError("Name is required")
        return self.db.insert({"name": name, "email": email})


def validate_email(email: str) -> bool:
    """Validate email format."""
    return "@" in email and "." in email
'''


@pytest.fixture
def parser():
    return CodeParser()


@pytest.fixture
def sample_file(tmp_path):
    f = tmp_path / "sample.py"
    f.write_text(SAMPLE_CODE, encoding="utf-8")
    return str(f)


def test_parse_file_returns_module(parser, sample_file):
    module = parser.parse_file(sample_file)
    assert module is not None
    assert module.error is None
    assert module.module_name == "sample"


def test_parse_extracts_classes(parser, sample_file):
    module = parser.parse_file(sample_file)
    class_names = [c.name for c in module.classes]
    assert "UserService" in class_names


def test_parse_extracts_functions(parser, sample_file):
    module = parser.parse_file(sample_file)
    func_names = [f.name for f in module.functions]
    assert "validate_email" in func_names
    # Class methods also extracted
    method_names = [f.name for f in module.functions]
    assert any(n in method_names for n in ["get_user", "create_user", "__init__"])


def test_parse_extracts_imports(parser, sample_file):
    module = parser.parse_file(sample_file)
    modules = [i.module for i in module.imports]
    assert "os" in modules
    assert "typing" in modules


def test_parse_extracts_docstrings(parser, sample_file):
    module = parser.parse_file(sample_file)
    assert module.docstring == "Sample module for testing."
    cls = next(c for c in module.classes if c.name == "UserService")
    assert cls.docstring == "Handles user operations."


def test_parse_line_numbers(parser, sample_file):
    module = parser.parse_file(sample_file)
    cls = next(c for c in module.classes if c.name == "UserService")
    assert cls.start_line >= 1
    assert cls.end_line > cls.start_line


def test_parse_global_vars(parser, sample_file):
    module = parser.parse_file(sample_file)
    assert "GLOBAL_VAR" in module.global_vars


def test_parse_invalid_file(parser, tmp_path):
    f = tmp_path / "bad.py"
    f.write_text("def broken(:\n    pass\n", encoding="utf-8")
    module = parser.parse_file(str(f))
    assert module.error is not None
    assert "SyntaxError" in module.error


def test_parse_missing_file(parser):
    module = parser.parse_file("/nonexistent/path/file.py")
    assert module.error is not None


def test_parse_stack_trace(parser):
    trace = """Traceback (most recent call last):
  File "app/api.py", line 67, in handle_request
    result = service.process()
  File "app/service.py", line 23, in process
    return self.db.query(user_id)
AttributeError: 'NoneType' object has no attribute 'query'"""
    result = parser.parse_stack_trace(trace)
    assert len(result["frames"]) == 2
    assert result["frames"][0]["file"] == "app/api.py"
    assert result["frames"][0]["line"] == 67
    assert result["frames"][1]["file"] == "app/service.py"
    assert result["errors"][0]["type"] == "AttributeError"


def test_function_call_extraction(parser, sample_file):
    module = parser.parse_file(sample_file)
    validate_fn = next(f for f in module.functions if f.name == "validate_email")
    # validate_email calls "in" but no direct function calls
    assert isinstance(validate_fn.calls, list)
