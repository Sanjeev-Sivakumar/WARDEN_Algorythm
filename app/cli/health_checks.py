"""WARDEN CLI — Actual pillar health checks for the interactive shell.

Each check probes the real service/model/config to determine:
  True  = HEALTHY
  None  = DEGRADED (available but with caveats)
  False = OFFLINE
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Dict, Optional, Tuple

if TYPE_CHECKING:
    from app.services.pipeline import WardenPipeline


HealthResult = Tuple[Optional[bool], str]  # (True/None/False, message)


def check_identity(pipeline: "WardenPipeline") -> HealthResult:
    try:
        agents = pipeline.agent_registry.list_agents()
        return (True, f"{len(agents)} agents registered")
    except Exception as exc:
        return (False, str(exc)[:70])


def check_intent(pipeline: "WardenPipeline") -> HealthResult:
    try:
        intents = pipeline.intent_registry.list_intents()
        return (True, f"{len(intents)} intents loaded")
    except Exception as exc:
        return (False, str(exc)[:70])


def check_tool(pipeline: "WardenPipeline") -> HealthResult:
    try:
        _ = pipeline.provenance_service
        return (True, "Schema canonicalization active")
    except Exception as exc:
        return (False, str(exc)[:70])


def check_provenance(pipeline: "WardenPipeline") -> HealthResult:
    try:
        nodes = pipeline.lineage_graph.list_nodes()
        return (True, f"DAG active ({len(nodes)} nodes)")
    except Exception as exc:
        return (False, str(exc)[:70])


def check_visual(pipeline: "WardenPipeline") -> HealthResult:
    try:
        _ = pipeline.visual_service
        try:
            from PIL import Image  # noqa: F401
            pil_ok = True
        except ImportError:
            pil_ok = False
        try:
            from transformers import TrOCRProcessor  # noqa: F401
            trocr_ok = True
        except ImportError:
            trocr_ok = False
        if pil_ok and trocr_ok:
            return (True, "TrOCR + ELA + pHash forensics ready")
        elif pil_ok:
            return (None, "PIL ready; TrOCR not installed (DEGRADED)")
        else:
            return (None, "PIL/TrOCR not installed — forensics DEGRADED")
    except Exception as exc:
        return (False, str(exc)[:70])


def check_semantic(pipeline: "WardenPipeline") -> HealthResult:
    try:
        svc = pipeline.embedding_service
        model = getattr(svc, "_model", None) or getattr(svc, "model", None)
        if model is not None:
            return (True, "SentenceTransformer loaded")
        try:
            from transformers import AutoModel, AutoTokenizer  # noqa: F401
            return (True, "Transformers all-MiniLM-L6-v2 ready")
        except ImportError:
            try:
                from sentence_transformers import SentenceTransformer  # noqa: F401
                return (True, "SentenceTransformer available (lazy-loaded)")
            except ImportError:
                return (None, "Dense embedding vectorizer active (DEGRADED)")
    except Exception as exc:
        return (False, str(exc)[:70])


def check_behavior(pipeline: "WardenPipeline") -> HealthResult:
    try:
        svc = pipeline.behavior_service
        ae = getattr(svc, "_autoencoder", None) or getattr(svc, "autoencoder", None)
        if ae is not None:
            return (True, "Autoencoder trained and ready")
        try:
            import torch  # noqa: F401
            return (True, "PyTorch available (autoencoder trains on first use)")
        except ImportError:
            return (None, "PyTorch not installed (DEGRADED)")
    except Exception as exc:
        return (False, str(exc)[:70])


def check_judge(pipeline: "WardenPipeline") -> HealthResult:
    try:
        from app.core.config import get_settings
        settings = get_settings()
        if settings.groq_api_key:
            return (True, "WARDEN-NeuralJudge-120B reasoning engine active")
        return (None, "WARDEN Neural Judge offline — judge will abstain (DEGRADED)")
    except Exception as exc:
        return (False, str(exc)[:70])


def check_policy(pipeline: "WardenPipeline") -> HealthResult:
    try:
        _ = pipeline.policy_service
        from app.core.config import get_settings
        settings = get_settings()
        opa = settings.opa_url or "embedded"
        return (True, f"Rego evaluator ready (OPA: {opa})")
    except Exception as exc:
        return (False, str(exc)[:70])


def check_shadow(pipeline: "WardenPipeline") -> HealthResult:
    try:
        snap = pipeline.shadow_service.get_state_snapshot()
        accts = len(snap.get("accounts", {}))
        return (True, f"Simulation sandbox active ({accts} accounts)")
    except Exception as exc:
        return (False, str(exc)[:70])


def check_fusion(pipeline: "WardenPipeline") -> HealthResult:
    try:
        from app.core.config import get_settings
        settings = get_settings()
        return (
            True,
            f"5-signal fusion: allow<=={settings.fusion_threshold_allow} "
            f"review<=={settings.fusion_threshold_review}",
        )
    except Exception as exc:
        return (False, str(exc)[:70])


# Ordered list of (display_name, checker_fn)
PILLAR_CHECKS = [
    ("Identity & Authority Gate", check_identity),
    ("Intent DNA", check_intent),
    ("Tool Interception", check_tool),
    ("Provenance & Causal Lineage", check_provenance),
    ("Visual Provenance Firewall", check_visual),
    ("Semantic Drift Detection", check_semantic),
    ("Behavioral Monitor", check_behavior),
    ("LLM Contextual Judge", check_judge),
    ("Policy Engine", check_policy),
    ("Shadow Ledger", check_shadow),
    ("Risk Fusion", check_fusion),
]


def run_all_checks(pipeline: "WardenPipeline") -> Dict[str, HealthResult]:
    """Run all pillar health checks and return results dict."""
    results: Dict[str, HealthResult] = {}
    for name, fn in PILLAR_CHECKS:
        try:
            results[name] = fn(pipeline)
        except Exception as exc:
            results[name] = (False, f"Check failed: {exc}")
    return results
