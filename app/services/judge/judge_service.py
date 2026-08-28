"""Contextual Security Judge Service orchestrating LLM reasoning, DAG lineage, and fail-safe evaluation."""

from datetime import datetime, timezone
import json
import logging
import time
from typing import Any, Dict, List, Optional, Tuple
from app.core.config import get_settings
from app.models.events import EventStatus, EventType, WardenEvent, WardenLayer
from app.models.judge import JudgeRequest, JudgeResult, JudgeVerdict, TokenUsage
from app.models.provenance import LineageNode, NodeType
from app.services.judge.prompts import JUDGE_SYSTEM_PROMPT, build_judge_prompt
from app.services.judge.provider import (
    GroqJudgeProvider,
    IJudgeLLMProvider,
    MockJudgeProvider,
)
from app.services.provenance_service import ProvenanceLineageService

logger = logging.getLogger("warden.judge.service")


class LLMJudgeService:
    """Enterprise contextual security judge synthesizing multi-layer evidence using LLM reasoning."""

    def __init__(
        self,
        provider: Optional[IJudgeLLMProvider] = None,
        provenance_service: Optional[ProvenanceLineageService] = None,
    ) -> None:
        self.provenance_service = provenance_service
        settings = get_settings()

        if provider is not None:
            self.provider = provider
        elif settings.groq_api_key:
            self.provider = GroqJudgeProvider(
                api_key=settings.groq_api_key,
                model_name=settings.judge_model,
                timeout_seconds=settings.judge_timeout_seconds,
                max_retries=settings.judge_max_retries,
            )
        else:
            logger.info("GROQ_API_KEY not configured — defaulting to MockJudgeProvider for Judge.")
            self.provider = MockJudgeProvider(model_name=settings.judge_model)

    def evaluate_context(
        self, request: JudgeRequest
    ) -> Tuple[JudgeResult, WardenEvent]:
        """Evaluate agent action and multi-layer evidence through the contextual LLM Judge."""
        start_time = time.perf_counter()
        tx_id = request.transaction_id
        agent_id = request.agent_id

        # Validate input
        if not tx_id or not tx_id.strip():
            return self._create_error_result(
                tx_id="UNKNOWN",
                agent_id=agent_id or "UNKNOWN",
                error_msg="Transaction ID cannot be empty",
                start_time=start_time,
            )

        try:
            # 1. Build sanitized prompt
            prompt = build_judge_prompt(request)

            # 2. Invoke LLM provider
            raw_response, token_usage, provider_name, model_name = (
                self.provider.evaluate_evidence(prompt, JUDGE_SYSTEM_PROMPT)
            )

            # 3. Parse JSON response
            parsed_data = self._parse_llm_json(raw_response)
            verdict_str = parsed_data.get("verdict", "REVIEW_RECOMMENDATION")

            try:
                verdict = JudgeVerdict(verdict_str)
            except ValueError:
                verdict = JudgeVerdict.REVIEW_RECOMMENDATION

            confidence = float(parsed_data.get("confidence", 0.8))
            confidence = max(0.0, min(1.0, confidence))

            reasoning = parsed_data.get(
                "reasoning_summary", "Evaluation completed based on available evidence."
            )
            evidence_used = parsed_data.get("evidence_used", [])
            concerns = parsed_data.get("concerns", [])
            recommendation = parsed_data.get("recommendation", "")

            # Hard boundary invariant check:
            # If identity evidence explicitly states is_authorized == False,
            # enforce that Judge cannot override unauthorized identity to ALLOW.
            if request.identity_evidence and request.identity_evidence.get("is_authorized") is False:
                if verdict == JudgeVerdict.ALLOW_RECOMMENDATION:
                    verdict = JudgeVerdict.BLOCK_RECOMMENDATION
                    concerns.append("IDENTITY_OVERRIDE_PREVENTED: Agent is unauthorized in registry.")
                    reasoning = f"[HARD BOUNDARY ENFORCED: Unauthorized Identity] {reasoning}"

            latency_ms = round((time.perf_counter() - start_time) * 1000.0, 2)

            result = JudgeResult(
                transaction_id=tx_id,
                agent_id=agent_id,
                provider=provider_name,
                model_name=model_name,
                verdict=verdict,
                confidence=confidence,
                reasoning_summary=reasoning,
                evidence_used=evidence_used,
                concerns=concerns,
                recommendation=recommendation,
                token_usage=token_usage,
                processing_time_ms=latency_ms,
            )

            # 4. Attach to Layer 3 Causal Lineage DAG
            if self.provenance_service:
                try:
                    judge_node = LineageNode(
                        transaction_id=tx_id,
                        agent_id=agent_id,
                        node_type=NodeType.SECURITY_CHECK,
                        metadata={
                            "layer": "LAYER_7_LLM_JUDGE",
                            "analysis_id": result.analysis_id,
                            "verdict": result.verdict.value,
                            "confidence": result.confidence,
                            "provider": result.provider,
                            "model": result.model_name,
                            "latency_ms": latency_ms,
                        },
                    )
                    self.provenance_service.lineage_graph.add_node(judge_node)
                except Exception as p_exc:
                    logger.warning(f"Failed attaching Judge node to DAG lineage: {p_exc}")

            # 5. Emit WardenEvent
            event_status = (
                EventStatus.FLAGGED
                if verdict in [JudgeVerdict.BLOCK_RECOMMENDATION, JudgeVerdict.REVIEW_RECOMMENDATION]
                else EventStatus.SUCCESS
            )
            event = WardenEvent.create(
                transaction_id=tx_id,
                agent_id=agent_id,
                layer=WardenLayer.LAYER_7_LLM_JUDGE,
                event_type=EventType.LLM_JUDGEMENT,
                status=event_status,
                payload=result.model_dump(),
                metadata={"latency_ms": latency_ms, "provider": provider_name},
            )

            return result, event

        except TimeoutError as exc:
            logger.error(f"Judge request timed out for {tx_id}: {exc}")
            return self._create_unavailable_result(
                tx_id=tx_id,
                agent_id=agent_id,
                reason=f"LLM Provider timeout: {str(exc)}",
                start_time=start_time,
            )
        except Exception as exc:
            logger.error(f"Judge evaluation failed for {tx_id}: {exc}", exc_info=True)
            return self._create_error_result(
                tx_id=tx_id,
                agent_id=agent_id,
                error_msg=str(exc),
                start_time=start_time,
            )

    def _parse_llm_json(self, raw_str: str) -> Dict[str, Any]:
        """Safely extract and parse JSON object from LLM response string."""
        raw_str = raw_str.strip()
        # Handle markdown ```json codeblocks
        if "```json" in raw_str:
            raw_str = raw_str.split("```json")[1].split("```")[0].strip()
        elif "```" in raw_str:
            raw_str = raw_str.split("```")[1].split("```")[0].strip()

        try:
            return json.loads(raw_str)
        except json.JSONDecodeError as exc:
            raise ValueError(f"LLM produced malformed non-JSON output: {exc}")

    def _create_unavailable_result(
        self, tx_id: str, agent_id: str, reason: str, start_time: float
    ) -> Tuple[JudgeResult, WardenEvent]:
        """Generate fail-closed UNAVAILABLE result."""
        latency_ms = round((time.perf_counter() - start_time) * 1000.0, 2)
        res = JudgeResult(
            transaction_id=tx_id,
            agent_id=agent_id,
            provider="unknown",
            model_name="unknown",
            verdict=JudgeVerdict.UNAVAILABLE,
            confidence=0.0,
            reasoning_summary=f"LLM Judge service unavailable: {reason}",
            evidence_used=[],
            concerns=["JUDGE_SERVICE_UNAVAILABLE"],
            recommendation="Escalate to manual security review due to governance component outage.",
            processing_time_ms=latency_ms,
        )
        ev = WardenEvent.create(
            transaction_id=tx_id,
            agent_id=agent_id,
            layer=WardenLayer.LAYER_7_LLM_JUDGE,
            event_type=EventType.LLM_JUDGEMENT,
            status=EventStatus.ERROR,
            payload=res.model_dump(),
            metadata={"error": reason},
        )
        return res, ev

    def _create_error_result(
        self, tx_id: str, agent_id: str, error_msg: str, start_time: float
    ) -> Tuple[JudgeResult, WardenEvent]:
        """Generate fail-closed ERROR result."""
        latency_ms = round((time.perf_counter() - start_time) * 1000.0, 2)
        res = JudgeResult(
            transaction_id=tx_id,
            agent_id=agent_id,
            provider="unknown",
            model_name="unknown",
            verdict=JudgeVerdict.ERROR,
            confidence=0.0,
            reasoning_summary=f"LLM Judge execution error: {error_msg}",
            evidence_used=[],
            concerns=["JUDGE_EXECUTION_ERROR"],
            recommendation="Block execution or hold for operator intervention.",
            processing_time_ms=latency_ms,
        )
        ev = WardenEvent.create(
            transaction_id=tx_id,
            agent_id=agent_id,
            layer=WardenLayer.LAYER_7_LLM_JUDGE,
            event_type=EventType.LLM_JUDGEMENT,
            status=EventStatus.ERROR,
            payload=res.model_dump(),
            metadata={"error": error_msg},
        )
        return res, ev
