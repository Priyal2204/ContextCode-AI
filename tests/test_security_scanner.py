"""Unit tests for the security scanner."""
import sys
import pytest
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from backend.security.scanner import SecurityScanner


VULNERABLE_CODE = '''import os
import pickle
import hashlib
import subprocess

SECRET_KEY = "hardcoded-secret-abc123"
DEBUG = True

def get_user(username):
    query = f"SELECT * FROM users WHERE username = '{username}'"
    cursor.execute(query)

def risky_eval(user_input):
    return eval(user_input)

def load_data(f):
    return pickle.load(f)

def hash_pass(password):
    return hashlib.md5(password.encode()).hexdigest()

def run_cmd(cmd):
    subprocess.run(cmd, shell=True)
'''

SAFE_CODE = '''import os

SECRET_KEY = os.environ.get("SECRET_KEY")

def get_user(user_id):
    cursor.execute("SELECT * FROM users WHERE id = ?", (user_id,))

def hash_pass(password):
    import bcrypt
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt())
'''


@pytest.fixture
def scanner():
    return SecurityScanner()


@pytest.fixture
def vuln_file(tmp_path):
    f = tmp_path / "vuln.py"
    f.write_text(VULNERABLE_CODE)
    return str(f)


@pytest.fixture
def safe_file(tmp_path):
    f = tmp_path / "safe.py"
    f.write_text(SAFE_CODE)
    return str(f)


def test_detects_hardcoded_secret(scanner, vuln_file):
    findings = scanner.scan_file(vuln_file)
    rule_ids = [f.rule_id for f in findings]
    assert "SEC001" in rule_ids


def test_detects_sql_injection(scanner, vuln_file):
    findings = scanner.scan_file(vuln_file)
    rule_ids = [f.rule_id for f in findings]
    assert "SEC002" in rule_ids


def test_detects_eval(scanner, vuln_file):
    findings = scanner.scan_file(vuln_file)
    rule_ids = [f.rule_id for f in findings]
    assert "SEC003" in rule_ids


def test_detects_pickle(scanner, vuln_file):
    findings = scanner.scan_file(vuln_file)
    rule_ids = [f.rule_id for f in findings]
    assert "SEC005" in rule_ids


def test_detects_md5(scanner, vuln_file):
    findings = scanner.scan_file(vuln_file)
    rule_ids = [f.rule_id for f in findings]
    assert "SEC007" in rule_ids


def test_detects_subprocess_shell(scanner, vuln_file):
    findings = scanner.scan_file(vuln_file)
    rule_ids = [f.rule_id for f in findings]
    assert "SEC009" in rule_ids


def test_detects_debug_true(scanner, vuln_file):
    findings = scanner.scan_file(vuln_file)
    rule_ids = [f.rule_id for f in findings]
    assert "SEC010" in rule_ids


def test_safe_code_fewer_findings(scanner, safe_file):
    findings = scanner.scan_file(safe_file)
    rule_ids = [f.rule_id for f in findings]
    # Safe code should NOT have SQL injection or hardcoded secrets
    assert "SEC002" not in rule_ids


def test_finding_has_required_fields(scanner, vuln_file):
    findings = scanner.scan_file(vuln_file)
    assert len(findings) > 0
    f = findings[0]
    assert f.rule_id
    assert f.severity in ("CRITICAL", "HIGH", "MEDIUM", "LOW")
    assert f.file_path
    assert f.line > 0
    assert f.suggested_fix


def test_scan_diff(scanner):
    diff = '''--- a/auth.py\n+++ b/auth.py
@@ -10,3 +10,4 @@
+SECRET_KEY = "my-secret-abc123"
+query = f"SELECT * FROM users WHERE id = '{user_id}'"
'''
    findings = scanner.scan_diff(diff)
    rule_ids = [f.rule_id for f in findings]
    assert "SEC001" in rule_ids or "SEC002" in rule_ids


def test_summarize(scanner, vuln_file):
    findings = scanner.scan_file(vuln_file)
    summary = scanner.summarize(findings)
    assert summary["total"] == len(findings)
    assert "by_severity" in summary
    assert isinstance(summary["has_critical"], bool)


def test_scan_repo(scanner, tmp_path):
    (tmp_path / "a.py").write_text(VULNERABLE_CODE)
    (tmp_path / "b.py").write_text(SAFE_CODE)
    findings = scanner.scan_repo(str(tmp_path))
    assert len(findings) > 0
