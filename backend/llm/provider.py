"""LLM provider abstraction with Gemini, Ollama and Mock support."""
import time
import random
import logging
from abc import ABC, abstractmethod
from typing import Optional, Tuple
import httpx

logger = logging.getLogger(__name__)

# Fallback state
_fallback_active = False
_active_provider_name = "unknown"


def is_fallback_active() -> bool:
    return _fallback_active


def get_active_provider_name() -> str:
    return _active_provider_name


class LLMProvider(ABC):
    """Abstract base class for LLM providers."""

    @abstractmethod
    def complete(self, prompt: str, system: str = "") -> str:
        pass

    @property
    @abstractmethod
    def name(self) -> str:
        pass


class MockProvider(LLMProvider):
    """Context-aware mock that echoes back key details from the prompt.
    Useful for UI/integration testing without a real LLM key."""

    @property
    def name(self) -> str:
        return "mock"

    def complete(self, prompt: str, system: str = "") -> str:
        prompt_lower = prompt.lower()

        if "root cause analysis" in prompt_lower or "stack trace" in prompt_lower:
            return self._debug_response(prompt)
        elif "pull request" in prompt_lower or "code review" in prompt_lower:
            return self._review_response(prompt)
        elif "security" in prompt_lower and "findings" in prompt_lower:
            return self._security_response(prompt)
        else:
            return self._qa_response(prompt)

    def _extract_snippet(self, prompt: str, max_len: int = 300) -> str:
        """Pull a meaningful excerpt from the prompt to include in the mock response."""
        lines = [l.strip() for l in prompt.splitlines() if l.strip()
                 and not l.startswith("#") and not l.startswith("```")]
        text = " ".join(lines)
        return text[:max_len] + ("..." if len(text) > max_len else "")

    def _debug_response(self, prompt: str) -> str:
        snippet = self._extract_snippet(prompt)
        return f"""## Root Cause Analysis

> ⚠️ **Mock Mode** — Connect a real LLM (Gemini or Ollama) in `.env` for actual analysis.

**Input received:**
```
{snippet}
```

**Root Cause:** Unable to determine — no LLM is configured. The mock provider cannot reason over your actual error input.

**To get real analysis:**
- Set `LLM_PROVIDER=gemini` and add your `GEMINI_API_KEY` in `.env`
- Or set `LLM_PROVIDER=ollama` with Ollama running locally

**What was indexed:** The retrieved code context above shows the functions relevant to your query — a real LLM would reason over them to pinpoint the root cause."""

    def _review_response(self, prompt: str) -> str:
        snippet = self._extract_snippet(prompt)
        return f"""## PR Review

> ⚠️ **Mock Mode** — Connect a real LLM (Gemini or Ollama) in `.env` for actual code review.

**Diff received (preview):**
```
{snippet}
```

**Overall Risk:** Unknown — no LLM configured.

**To get real review:**
- Set `LLM_PROVIDER=gemini` and add your `GEMINI_API_KEY` in `.env`
- Or set `LLM_PROVIDER=ollama` with Ollama running locally

**Note:** The security scanner (static analysis) above runs independently of the LLM and its findings are real."""

    def _security_response(self, prompt: str) -> str:
        snippet = self._extract_snippet(prompt)
        return f"""## Security Analysis

> ⚠️ **Mock Mode** — Connect a real LLM (Gemini or Ollama) in `.env` for narrative analysis.

**Findings passed for analysis (preview):**
```
{snippet}
```

**Note:** The security findings listed above were detected by the static rule engine and are accurate. The LLM would normally explain each finding in context and suggest specific fixes for your codebase.

**To get real analysis:**
- Set `LLM_PROVIDER=gemini` and add your `GEMINI_API_KEY` in `.env`"""

    def _qa_response(self, prompt: str) -> str:
        snippet = self._extract_snippet(prompt)
        return f"""## Answer

> ⚠️ **Mock Mode** — Connect a real LLM (Gemini or Ollama) in `.env` for actual Q&A.

**Question received (preview):**
```
{snippet}
```

**Note:** The retrieved code context shown above is real — pulled from your indexed repository. A real LLM would reason over it to answer your question with specific file:line citations.

**To get real answers:**
- Set `LLM_PROVIDER=gemini` and add your `GEMINI_API_KEY` in `.env`
- Or set `LLM_PROVIDER=ollama` with Ollama running locally"""


class GeminiProvider(LLMProvider):
    """Google Gemini via google-genai SDK (free tier)."""

    def __init__(self, api_key: str, model: str = "gemini-1.5-flash"):
        self.api_key = api_key
        self.model = model
        self._client = None
        self._init_client()

    def _init_client(self):
        try:
            import google.generativeai as genai
            genai.configure(api_key=self.api_key)
            self._client = genai.GenerativeModel(self.model)
        except ImportError:
            logger.warning("google-generativeai not installed, falling back to mock")
            self._client = None

    @property
    def name(self) -> str:
        return "gemini"

    def complete(self, prompt: str, system: str = "") -> str:
        if not self._client:
            raise RuntimeError("Gemini client not initialized")

        full_prompt = f"{system}\n\n{prompt}" if system else prompt
        max_retries = 3
        for attempt in range(max_retries):
            try:
                response = self._client.generate_content(full_prompt)
                return response.text
            except Exception as e:
                error_str = str(e).lower()
                if "quota" in error_str or "rate" in error_str or "429" in error_str:
                    if attempt < max_retries - 1:
                        wait = (2 ** attempt) + random.uniform(0, 1)
                        logger.warning(f"Gemini rate limited, retrying in {wait:.1f}s")
                        time.sleep(wait)
                    else:
                        raise
                else:
                    raise


class OllamaProvider(LLMProvider):
    """Local Ollama provider."""

    def __init__(self, base_url: str = "http://localhost:11434", model: str = "qwen2.5-coder:1.5b"):
        self.base_url = base_url.rstrip("/")
        self.model = model

    @property
    def name(self) -> str:
        return f"ollama:{self.model}"

    def complete(self, prompt: str, system: str = "") -> str:
        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})

        max_retries = 2
        for attempt in range(max_retries):
            try:
                with httpx.Client(timeout=120.0) as client:
                    resp = client.post(
                        f"{self.base_url}/api/chat",
                        json={"model": self.model, "messages": messages, "stream": False},
                    )
                    resp.raise_for_status()
                    data = resp.json()
                    return data["message"]["content"]
            except Exception as e:
                if attempt < max_retries - 1:
                    time.sleep(2 ** attempt)
                else:
                    raise


class FallbackProvider(LLMProvider):
    """Wraps a primary provider with fallback to mock."""

    def __init__(self, primary: LLMProvider):
        self.primary = primary
        self.mock = MockProvider()
        self._using_fallback = False

    @property
    def name(self) -> str:
        if self._using_fallback:
            return f"{self.primary.name}(fallback:mock)"
        return self.primary.name

    @property
    def is_fallback(self) -> bool:
        return self._using_fallback

    def complete(self, prompt: str, system: str = "") -> str:
        global _fallback_active
        if self._using_fallback:
            return self.mock.complete(prompt, system)
        try:
            result = self.primary.complete(prompt, system)
            self._using_fallback = False
            _fallback_active = False
            return result
        except Exception as e:
            logger.warning(f"LLM provider {self.primary.name} failed: {e}. Falling back to mock.")
            self._using_fallback = True
            _fallback_active = True
            return self.mock.complete(prompt, system)


_provider_instance: Optional[LLMProvider] = None


def get_llm_provider() -> LLMProvider:
    """Get the configured LLM provider (singleton)."""
    global _provider_instance, _active_provider_name

    if _provider_instance is not None:
        return _provider_instance

    from backend.config import LLM_PROVIDER, GEMINI_API_KEY, GEMINI_MODEL, OLLAMA_BASE_URL, OLLAMA_MODEL

    if LLM_PROVIDER == "mock":
        _provider_instance = MockProvider()
        _active_provider_name = "mock"
    elif LLM_PROVIDER == "ollama":
        primary = OllamaProvider(OLLAMA_BASE_URL, OLLAMA_MODEL)
        _provider_instance = FallbackProvider(primary)
        _active_provider_name = "ollama"
    else:  # default: gemini
        if not GEMINI_API_KEY:
            logger.warning("GEMINI_API_KEY not set, using mock provider")
            _provider_instance = MockProvider()
            _active_provider_name = "mock"
        else:
            primary = GeminiProvider(GEMINI_API_KEY, GEMINI_MODEL)
            _provider_instance = FallbackProvider(primary)
            _active_provider_name = "gemini"

    return _provider_instance


def reset_provider():
    """Reset provider singleton (useful for testing)."""
    global _provider_instance
    _provider_instance = None
