"""Reasoner: builds prompts and calls LLM for each analysis type."""
import logging
from typing import List, Dict, Any, Optional

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """You are ContextCode AI, an expert software engineer specializing in root cause analysis, 
code review, and security auditing. You reason over full repository context to give precise, evidence-backed answers.

CRITICAL RULES:
1. Every factual claim MUST cite exact file:line (e.g., `auth.py:45` or `orders.py:34-67`)
2. When suggesting fixes, provide unified diff format
3. Be concise but thorough — quality over quantity
4. If you're unsure, say so — do not hallucinate file paths or line numbers
5. Structure your response with clear markdown headers"""


class Reasoner:
    """Coordinates LLM calls for different analysis types."""

    def __init__(self, llm_provider):
        self.llm = llm_provider

    def debug(
        self,
        error_input: str,
        context: str,
        trace_frames: Optional[List[Dict]] = None,
        commits: Optional[List[Dict]] = None,
    ) -> str:
        """Generate a root cause analysis for a bug/error."""
        frames_str = ""
        if trace_frames:
            frames_str = "\n## Stack Trace Frames\n"
            for f in trace_frames[:10]:
                frames_str += f"- `{f.get('file', '?')}:{f.get('line', '?')}` in `{f.get('function', '?')}`\n"

        commits_str = ""
        if commits:
            commits_str = "\n## Recent Relevant Commits\n"
            for c in commits[:5]:
                commits_str += f"- `{c.get('short_hash', c.get('hash','?')[:8])}` ({c.get('date','?')[:10]}): {c.get('message','')[:100]}\n"

        prompt = f"""## Task: Root Cause Analysis

## Error Input
```
{error_input[:2000]}
```
{frames_str}
{commits_str}
{context}

## Your Analysis

Provide:
1. **Root Cause** — What exactly went wrong and why
2. **Causal Chain** — Step-by-step how execution led to this error (cite file:line at each step)
3. **Responsible Commit** — Which commit likely introduced this (if determinable from context)
4. **Suggested Fix** — As a unified diff
5. **Tests to Run** — Specific test files/functions to verify the fix

Cite every claim with `file.py:line` or `file.py:start-end`."""

        return self.llm.complete(prompt, SYSTEM_PROMPT)

    def review_pr(
        self,
        diff: str,
        context: str,
        changed_functions: Optional[List[str]] = None,
        security_findings: Optional[List[Dict]] = None,
    ) -> str:
        """Generate a PR review."""
        changed_str = ""
        if changed_functions:
            changed_str = f"\n## Changed Functions\n" + "\n".join(f"- `{f}`" for f in changed_functions[:15])

        security_str = ""
        if security_findings:
            security_str = "\n## Security Findings (Pre-computed)\n"
            for f in security_findings[:5]:
                security_str += f"- 🔴 **{f['severity']}** `{f['file_path']}:{f['line']}` — {f['title']}: {f['code_snippet']}\n"

        # Truncate diff
        diff_truncated = diff[:3000]
        if len(diff) > 3000:
            diff_truncated += f"\n... [diff truncated, {len(diff) - 3000} chars remaining]"

        prompt = f"""## Task: Pull Request Code Review

## Diff
```diff
{diff_truncated}
```
{changed_str}
{security_str}
{context}

## Review

Provide:
1. **Summary** — What this PR does in 2-3 sentences
2. **Findings** — Each with severity (🔴 HIGH / 🟡 MEDIUM / 🟢 LOW), file:line, and explanation
   - Look for: regressions in dependents, missing tests, convention violations, security issues, logic errors
3. **Impacted Files** — Files that may break due to this change
4. **Overall Risk** — LOW / MEDIUM / HIGH with brief justification
5. **Suggested Improvements** — Concrete code suggestions

Cite every finding with `file.py:line`."""

        return self.llm.complete(prompt, SYSTEM_PROMPT)

    def ask(self, question: str, context: str) -> str:
        """Answer a codebase question with explanation."""
        prompt = f"""## Task: Codebase Q&A

## Question
{question}

{context}

## Answer

Answer the question thoroughly using the provided context. Follow these guidelines:

1. **Direct Answer** — Start with a clear, concise answer to the question
2. **Code Explanation** — If the question involves code or a function:
   - Explain what it does step by step
   - Describe its inputs, outputs, and side effects
   - Highlight any important logic, edge cases, or design decisions
   - Point out dependencies (what it calls, what calls it)
3. **Evidence** — Cite every claim with `file.py:line` or `file.py:start-end`
4. **Example** — If helpful, show a brief usage example or trace through the logic
5. **Related Code** — Mention any closely related functions or classes from context

If the context doesn't contain enough information to answer fully, say so clearly and explain what you could determine."""

        return self.llm.complete(prompt, SYSTEM_PROMPT)

    def security_analysis(
        self,
        findings: List[Dict],
        context: str,
        scope: str = "repository",
    ) -> str:
        """Generate a security analysis narrative."""
        if not findings:
            return "## Security Analysis\n\nNo security issues detected in the scanned code."

        findings_str = "\n".join(
            f"- **{f['severity']}** `{f['file_path']}:{f['line']}` — {f['title']}: `{f['code_snippet']}`"
            for f in findings[:15]
        )

        prompt = f"""## Task: Security Analysis

## Pre-Computed Security Findings ({scope})
{findings_str}

{context}

## Security Report

For each finding:
1. Explain why it is dangerous in this specific codebase context
2. Show the vulnerable code pattern
3. Provide a concrete fix with code example
4. Rate exploitability: Theoretical / Likely / Actively Exploitable

Also provide an overall security posture summary."""

        return self.llm.complete(prompt, SYSTEM_PROMPT)
