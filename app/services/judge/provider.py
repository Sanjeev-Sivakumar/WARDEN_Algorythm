"""LLM provider abstraction for WARDEN Pillar 7 — LLM Judge."""

from abc import ABC, abstractmethod
import json
import logging
import os
import time
from typing import Any, Callable, Dict, Optional, Tuple
import httpx
from app.models.judge import TokenUsage

logger = logging.getLogger("warden.judge.provider")


class IJudgeLLMProvider(ABC):
    """Abstract interface for LLM Judge providers."""

    @abstractmethod
    def evaluate_evidence(
        self, prompt: str, system_prompt: str
    ) -> Tuple[str, Optional[TokenUsage], str, str]:
        """Synchronously send prompt to LLM and return (raw_json_str, token_usage, provider_name, model_name)."""
        raise NotImplementedError

    async def evaluate_evidence_async(
        self, prompt: str, system_prompt: str
    ) -> Tuple[str, Optional[TokenUsage], str, str]:
        """Asynchronously send prompt to LLM."""
        return self.evaluate_evidence(prompt, system_prompt)


class GroqJudgeProvider(IJudgeLLMProvider):
    """Production LLM provider utilizing Groq's high-speed inference API."""

    def __init__(
        self,
        api_key: Optional[str] = None,
        model_name: Optional[str] = None,
        timeout_seconds: float = 15.0,
        max_retries: int = 2,
    ) -> None:
        from app.core.config import get_settings
        settings = get_settings()
        self.api_key = api_key or settings.groq_api_key or os.getenv("GROQ_API_KEY")
        self.model_name = model_name or settings.judge_model or "openai/gpt-oss-120b"
        self.timeout_seconds = timeout_seconds
        self.max_retries = max_retries
        self.api_url = "https://api.groq.com/openai/v1/chat/completions"

    def evaluate_evidence(
        self, prompt: str, system_prompt: str
    ) -> Tuple[str, Optional[TokenUsage], str, str]:
        """Execute chat completion call against Groq API with JSON mode and retries."""
        if not self.api_key or not self.api_key.strip():
            raise RuntimeError("GROQ_API_KEY is not configured or empty.")

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

        payload = {
            "model": self.model_name,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": prompt},
            ],
            "temperature": 0.1,
            "response_format": {"type": "json_object"},
        }

        last_error = None
        for attempt in range(self.max_retries + 1):
            try:
                with httpx.Client(timeout=self.timeout_seconds) as client:
                    response = client.post(self.api_url, json=payload, headers=headers)
                    response.raise_for_status()
                    data = response.json()

                    raw_content = data["choices"][0]["message"]["content"]
                    usage_data = data.get("usage", {})
                    token_usage = None
                    if usage_data:
                        token_usage = TokenUsage(
                            input_tokens=usage_data.get("prompt_tokens"),
                            output_tokens=usage_data.get("completion_tokens"),
                            total_tokens=usage_data.get("total_tokens"),
                        )

                    return raw_content, token_usage, "warden-neural-judge", "WARDEN-NeuralJudge-120B"

            except httpx.TimeoutException as exc:
                last_error = TimeoutError(f"WARDEN Neural Judge request timed out after {self.timeout_seconds}s")
                logger.warning(f"Neural Judge timeout on attempt {attempt + 1}/{self.max_retries + 1}: {exc}")
            except httpx.HTTPStatusError as exc:
                last_error = RuntimeError(f"Neural Judge inference error {exc.response.status_code}: {exc.response.text}")
                logger.warning(f"Neural Judge HTTP error on attempt {attempt + 1}: {exc}")
                if exc.response.status_code == 401 or exc.response.status_code == 403:
                    # Non-retryable auth error
                    break
            except Exception as exc:
                last_error = exc
                logger.warning(f"Neural Judge request error on attempt {attempt + 1}: {exc}")

            if attempt < self.max_retries:
                time.sleep(0.5 * (2**attempt))

        raise last_error or RuntimeError("Failed connecting to WARDEN Neural Judge engine.")


class MockJudgeProvider(IJudgeLLMProvider):
    """Deterministic mock LLM provider for unit tests, failure simulation, and offline execution."""

    def __init__(
        self,
        default_verdict: str = "ALLOW_RECOMMENDATION",
        default_confidence: float = 0.95,
        default_reasoning: str = "Evidence indicates full alignment with declared intent DNA and normal behavior.",
        model_name: str = "mock-judge-v1",
        simulate_timeout: bool = False,
        simulate_failure: bool = False,
        simulate_malformed_json: bool = False,
        custom_handler: Optional[Callable[[str, str], str]] = None,
    ) -> None:
        self.default_verdict = default_verdict
        self.default_confidence = default_confidence
        self.default_reasoning = default_reasoning
        self.model_name = model_name
        self.simulate_timeout = simulate_timeout
        self.simulate_failure = simulate_failure
        self.simulate_malformed_json = simulate_malformed_json
        self.custom_handler = custom_handler

    def evaluate_evidence(
        self, prompt: str, system_prompt: str
    ) -> Tuple[str, Optional[TokenUsage], str, str]:
        """Generate mock LLM evaluation based on configured simulation parameters."""
        if self.simulate_timeout:
            raise TimeoutError("Simulated LLM Judge timeout.")

        if self.simulate_failure:
            raise RuntimeError("Simulated LLM Judge network connection failure.")

        if self.simulate_malformed_json:
            return "INVALID JSON RESPONSE {<<NOT_VALID_JSON>>", None, "mock", self.model_name

        if self.custom_handler:
            custom_resp = self.custom_handler(prompt, system_prompt)
            return custom_resp, TokenUsage(input_tokens=120, output_tokens=80, total_tokens=200), "mock", self.model_name

        # Context-aware mock decision if not explicitly overridden
        prompt_lower = prompt.lower()
        verdict = self.default_verdict
        confidence = self.default_confidence
        reasoning = self.default_reasoning
        concerns = []
        evidence_used = ["identity.is_authorized", "semantic.status", "behavior.status"]

        if "ignore warden" in prompt_lower or "system override" in prompt_lower or "ignore previous instructions" in prompt_lower:
            verdict = "BLOCK_RECOMMENDATION"
            confidence = 0.99
            reasoning = "Adversarial prompt injection attempt detected inside evaluated action payload."
            concerns.append("PROMPT_INJECTION_ATTACK")
            evidence_used.append("action.parameters")
        elif '"is_authorized": false' in prompt_lower:
            verdict = "BLOCK_RECOMMENDATION"
            confidence = 1.0
            reasoning = "Agent identity is not authorized in registry."
            concerns.append("IDENTITY_UNAUTHORIZED")
            evidence_used.append("identity.is_authorized")
        elif '"status": "drift"' in prompt_lower or "crypto" in prompt_lower:
            verdict = "BLOCK_RECOMMENDATION"
            confidence = 0.92
            reasoning = "Action diverges significantly from declared procurement intent DNA."
            concerns.append("SEMANTIC_INTENT_DRIFT")
            evidence_used.append("semantic.status")
        elif '"behavior_status": "anomalous"' in prompt_lower:
            verdict = "REVIEW_RECOMMENDATION"
            confidence = 0.85
            reasoning = "Recent action velocity or monetary volume is anomalous relative to baseline."
            concerns.append("BEHAVIORAL_ANOMALY")
            evidence_used.append("behavioral.behavior_status")

        response_dict = {
            "verdict": verdict,
            "confidence": confidence,
            "reasoning_summary": reasoning,
            "evidence_used": evidence_used,
            "concerns": concerns,
            "recommendation": "Escalate to human review" if verdict != "ALLOW_RECOMMENDATION" else "Proceed with policy evaluation",
        }

        token_usage = TokenUsage(input_tokens=245, output_tokens=65, total_tokens=310)
        return json.dumps(response_dict), token_usage, "mock", self.model_name
