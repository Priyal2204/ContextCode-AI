"""Rule-based security scanner for common Python vulnerabilities."""
import re
import os
import ast
import logging
from dataclasses import dataclass
from pathlib import Path
from typing import List, Dict, Any, Optional

logger = logging.getLogger(__name__)


@dataclass
class SecurityFinding:
    """A single security finding."""
    rule_id: str
    severity: str          # CRITICAL, HIGH, MEDIUM, LOW
    title: str
    description: str
    file_path: str
    line: int
    code_snippet: str
    suggested_fix: str

    def to_dict(self):
        return {
            "rule_id": self.rule_id,
            "severity": self.severity,
            "title": self.title,
            "description": self.description,
            "file_path": self.file_path,
            "line": self.line,
            "code_snippet": self.code_snippet,
            "suggested_fix": self.suggested_fix,
        }


# Security rules: (rule_id, severity, title, regex_pattern, description, fix)
SECURITY_RULES = [
    (
        "SEC001", "CRITICAL", "Hardcoded Secret / API Key",
        re.compile(
            r'(?:password|secret|secret_key|api_key|apikey|token|passwd|pwd|auth_key)\s*=\s*["\'][^"\']{6,}["\']',
            re.IGNORECASE
        ),
        "Hardcoded credentials found in source code. These can be exposed via version control.",
        "Use environment variables: `os.environ.get('SECRET_KEY')` or a secrets manager.",
    ),
    (
        "SEC002", "CRITICAL", "SQL Injection via String Concatenation",
        re.compile(
            r'(?:'
            r'(?:execute|cursor\.execute|db\.execute)\s*\([^)]*(?:f[\'"]|[\'"].*\{|\+\s*\w|%\s*\w)'
            r'|'
            r"query\s*=\s*f['\"]SELECT\b"
            r')',
            re.IGNORECASE
        ),
        "SQL query built with string concatenation allows attackers to inject malicious SQL.",
        "Use parameterized queries: `cursor.execute('SELECT ... WHERE id = ?', (user_id,))`",
    ),
    (
        "SEC003", "HIGH", "Use of eval() with Potentially Untrusted Input",
        re.compile(r'\beval\s*\(', re.IGNORECASE),
        "eval() executes arbitrary Python code. If input is user-controlled this is dangerous.",
        "Use ast.literal_eval() for safe evaluation of literals, or restructure logic.",
    ),
    (
        "SEC004", "HIGH", "Use of exec() with Potentially Untrusted Input",
        re.compile(r'\bexec\s*\(', re.IGNORECASE),
        "exec() executes arbitrary Python code. Avoid with untrusted input.",
        "Restructure logic to avoid exec() with dynamic code.",
    ),
    (
        "SEC005", "HIGH", "Unsafe pickle.load()",
        re.compile(r'\bpickle\.load\s*\(', re.IGNORECASE),
        "pickle.load() can execute arbitrary code when deserializing untrusted data.",
        "Use JSON or another safe serialization format for untrusted data.",
    ),
    (
        "SEC006", "HIGH", "Unsafe yaml.load() without Loader",
        re.compile(r'\byaml\.load\s*\([^)]*\)', re.IGNORECASE),
        "yaml.load() without Loader=yaml.SafeLoader can execute arbitrary code.",
        "Use `yaml.safe_load()` or `yaml.load(data, Loader=yaml.SafeLoader)`",
    ),
    (
        "SEC007", "MEDIUM", "Weak Hashing Algorithm (MD5)",
        re.compile(r'\bhashlib\.md5\s*\(|\bmd5\s*\(', re.IGNORECASE),
        "MD5 is cryptographically broken and should not be used for passwords or security.",
        "Use bcrypt, argon2, or hashlib.sha256 for non-security hashing.",
    ),
    (
        "SEC008", "MEDIUM", "Weak Hashing Algorithm (SHA1)",
        re.compile(r'\bhashlib\.sha1\s*\(|\bsha1\s*\(', re.IGNORECASE),
        "SHA1 has known collision vulnerabilities.",
        "Use SHA-256 or stronger: `hashlib.sha256(data).hexdigest()`",
    ),
    (
        "SEC009", "HIGH", "subprocess with shell=True",
        re.compile(r'\bsubprocess\.\w+\s*\([^)]*shell\s*=\s*True', re.IGNORECASE),
        "shell=True with subprocess passes command to shell, enabling command injection.",
        "Avoid shell=True. Use a list of arguments: `subprocess.run(['cmd', arg])`",
    ),
    (
        "SEC010", "MEDIUM", "Debug Mode in Production",
        re.compile(r'\bdebug\s*=\s*True\b', re.IGNORECASE),
        "DEBUG=True in production exposes sensitive information and should never be deployed.",
        "Use environment variables to control debug mode: `debug=os.getenv('DEBUG','false').lower()=='true'`",
    ),
    (
        "SEC011", "LOW", "Bare Except Clause",
        re.compile(r'\bexcept\s*:', re.IGNORECASE),
        "Bare except catches all exceptions including KeyboardInterrupt and SystemExit.",
        "Specify exception types: `except (ValueError, TypeError) as e:`",
    ),
    (
        "SEC012", "MEDIUM", "Potential Path Traversal",
        re.compile(r'open\s*\(\s*(?:request|user|input|param)', re.IGNORECASE),
        "Opening files based on user input may allow path traversal attacks.",
        "Validate and sanitize file paths: use `os.path.abspath()` and check against allowed dirs.",
    ),
    (
        "SEC013", "HIGH", "Hardcoded IP Address / Localhost Credential",
        re.compile(r'(?:host|server|endpoint)\s*=\s*["\'](?:0\.0\.0\.0|127\.0\.0\.1)["\']', re.IGNORECASE),
        "Hardcoded IP addresses should be configurable via environment.",
        "Use configuration files or environment variables for server addresses.",
    ),
]


class SecurityScanner:
    """Scans Python files for common security vulnerabilities."""

    def scan_file(self, file_path: str, repo_path: str = "") -> List[SecurityFinding]:
        """Scan a single file for security issues."""
        try:
            content = Path(file_path).read_text(encoding="utf-8", errors="replace")
        except Exception as e:
            logger.warning(f"Cannot read {file_path}: {e}")
            return []

        rel_path = os.path.relpath(file_path, repo_path) if repo_path else file_path
        lines = content.splitlines()
        findings = []

        for line_no, line in enumerate(lines, start=1):
            for rule_id, severity, title, pattern, description, fix in SECURITY_RULES:
                if pattern.search(line):
                    findings.append(SecurityFinding(
                        rule_id=rule_id,
                        severity=severity,
                        title=title,
                        description=description,
                        file_path=rel_path.replace("\\", "/"),
                        line=line_no,
                        code_snippet=line.strip()[:200],
                        suggested_fix=fix,
                    ))

        return findings

    def scan_repo(self, repo_path: str) -> List[SecurityFinding]:
        """Scan all Python files in a repository."""
        all_findings = []
        for root, dirs, files in os.walk(repo_path):
            dirs[:] = [d for d in dirs if not d.startswith(".") and d not in {"venv", "__pycache__"}]
            for f in files:
                if f.endswith(".py"):
                    findings = self.scan_file(os.path.join(root, f), repo_path)
                    all_findings.extend(findings)
        return all_findings

    def scan_diff(self, diff_text: str) -> List[SecurityFinding]:
        """Scan a unified diff for security issues in added lines."""
        findings = []
        current_file = "unknown"
        current_line = 0

        for line in diff_text.splitlines():
            if line.startswith("+++ b/"):
                current_file = line[6:].strip()
            elif line.startswith("+++ "):
                current_file = line[4:].strip()
            elif line.startswith("@@ "):
                match = re.search(r'\+(\d+)', line)
                if match:
                    current_line = int(match.group(1)) - 1
            elif line.startswith("+") and not line.startswith("+++"):
                current_line += 1
                added_line = line[1:]
                for rule_id, severity, title, pattern, description, fix in SECURITY_RULES:
                    if pattern.search(added_line):
                        findings.append(SecurityFinding(
                            rule_id=rule_id,
                            severity=severity,
                            title=title,
                            description=description,
                            file_path=current_file,
                            line=current_line,
                            code_snippet=added_line.strip()[:200],
                            suggested_fix=fix,
                        ))
            elif not line.startswith("-"):
                current_line += 1

        return findings

    def summarize(self, findings: List[SecurityFinding]) -> Dict[str, Any]:
        """Summarize findings by severity."""
        by_severity: Dict[str, int] = {}
        for f in findings:
            by_severity[f.severity] = by_severity.get(f.severity, 0) + 1
        return {
            "total": len(findings),
            "by_severity": by_severity,
            "has_critical": any(f.severity == "CRITICAL" for f in findings),
            "findings": [f.to_dict() for f in findings],
        }
