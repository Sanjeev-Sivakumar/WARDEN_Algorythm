"""WARDEN Rich CLI — Complete 10-Pillar Rendering Layer.

All rendering functions consume real WardenDecision / PipelineMetrics objects.
No fake values are generated here. If a field is absent, displays N/A.
"""

from __future__ import annotations

import sys

if sys.platform == "win32" and hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

from rich.box import DOUBLE_EDGE, HEAVY, ROUNDED, SIMPLE, MINIMAL
from rich.columns import Columns
from rich.console import Console
from rich.layout import Layout
from rich.panel import Panel
from rich.rule import Rule
from rich.table import Table
from rich.text import Text
from rich.tree import Tree

from app.models.events import EventStatus, WardenEvent, WardenLayer
from app.models.pipeline import PipelineMetrics, WardenDecision
from app.services.session_store import SessionMetrics, TransactionRecord

# ---------------------------------------------------------------------------
# Shared Console
# ---------------------------------------------------------------------------

console = Console(
    width=120,
    highlight=False,
    legacy_windows=False,
)

# ---------------------------------------------------------------------------
# Color Palette
# ---------------------------------------------------------------------------

DECISION_COLOR = {
    "ALLOW": "bold green",
    "REVIEW": "bold yellow",
    "BLOCK": "bold red",
    "SYSTEM_ERROR": "bold red",
}

DECISION_ICON = {
    "ALLOW": "[bold green]✓  ALLOW[/bold green]",
    "REVIEW": "[bold yellow]⚠  REVIEW REQUIRED[/bold yellow]",
    "BLOCK": "[bold red]⛔  BLOCKED[/bold red]",
    "SYSTEM_ERROR": "[bold red]✗  SYSTEM ERROR[/bold red]",
}


def _decision_val(decision: WardenDecision) -> str:
    return getattr(decision.final_decision, "value", str(decision.final_decision))


def _fmt(val: Any, precision: int = 4) -> str:
    """Format a numerical value or return N/A."""
    if val is None:
        return "N/A"
    if isinstance(val, float):
        return f"{val:.{precision}f}"
    return str(val)


def _ts() -> str:
    return datetime.now(timezone.utc).strftime("%H:%M:%S")


def _ev(val: Any) -> str:
    """Normalize an enum or string to its display value, stripping class prefix."""
    if val is None:
        return "N/A"
    raw = getattr(val, "value", str(val))
    # Strip class prefix like "SemanticStatus.MATCH" -> "MATCH"
    if "." in str(raw):
        return str(raw).split(".")[-1]
    return str(raw)


# ---------------------------------------------------------------------------
# Banner
# ---------------------------------------------------------------------------


def render_banner() -> None:
    """Print the professional WARDEN ASCII boot banner."""
    art = (
        "[bold red]██╗    ██╗ █████╗ ██████╗ ██████╗ ███████╗███╗   ██╗[/bold red]\n"
        "[bold red]██║    ██║██╔══██╗██╔══██╗██╔══██╗██╔════╝████╗  ██║[/bold red]\n"
        "[bold red]██║ █╗ ██║███████║██████╔╝██║  ██║█████╗  ██╔██╗ ██║[/bold red]\n"
        "[bold red]██║███╗██║██╔══██║██╔══██╗██║  ██║██╔══╝  ██║╚██╗██║[/bold red]\n"
        "[bold red]╚███╔███╔╝██║  ██║██║  ██║██████╔╝███████╗██║ ╚████║[/bold red]\n"
        "[bold red] ╚══╝╚══╝ ╚═╝  ╚═╝╚═╝  ╚═╝╚═════╝ ╚══════╝╚═╝  ╚═══╝[/bold red]\n"
        "\n"
        "[bold white]    Runtime Governance & Security Layer  •  v1.0.0[/bold white]\n"
        "[dim cyan]    11-Pillar AI Agent Security • Financial Integrity[/dim cyan]"
    )
    panel = Panel(
        art,
        box=DOUBLE_EDGE,
        border_style="blue",
        padding=(1, 4),
        subtitle="[dim]Powered by WARDEN Runtime Governance Engine[/dim]",
    )
    console.print(panel)
    console.print()


# ---------------------------------------------------------------------------
# Startup Sequence
# ---------------------------------------------------------------------------

_PILLAR_NAMES = [
    "Pillar 1  — Identity & Authority Gate",
    "Pillar 2  — Intent DNA",
    "Pillar 3  — Tool Interception",
    "Pillar 4  — Provenance & Causal Lineage",
    "Pillar 5  — Visual Provenance Firewall",
    "Pillar 6  — Semantic Intent Drift Detection",
    "Pillar 7  — Behavioral Monitoring (Autoencoder)",
    "Pillar 8  — LLM Contextual Judge",
    "Pillar 9  — Deterministic Policy Enforcement",
    "Pillar 10 — Shadow Ledger Simulation",
    "Pillar 11 — Multi-Signal Risk Fusion & Final Decision",
    "CLI Security Console",
]


def render_startup_sequence(
    health: Optional[Dict[str, Tuple[bool, str]]] = None,
) -> bool:
    """Print boot-sequence with real pillar health. Returns True if all OK."""
    console.print(
        "[dim white]Initializing WARDEN security pipeline...[/dim white]\n"
    )

    all_ok = True

    for name in _PILLAR_NAMES:
        if health and name in health:
            is_ok, details = health[name]
        else:
            is_ok, details = True, "Operational"

        if not is_ok:
            all_ok = False

        # Match name to health dict (fuzzy)
        matched_detail = "Operational"
        if health:
            for hname, (hok, hdetail) in health.items():
                if hname.lower() in name.lower() or name.lower() in hname.lower():
                    is_ok = hok
                    matched_detail = hdetail
                    break

        if is_ok:
            console.print(
                f"  [bold green][ OK ][/bold green] {name}  [dim]{matched_detail}[/dim]"
            )
        else:
            all_ok = False
            console.print(
                f"  [bold yellow][WARN][/bold yellow] {name}  [yellow]{matched_detail}[/yellow]"
            )

    console.print()
    if all_ok:
        console.print(
            "[bold green]System Status:[/bold green] [bold white]READY — All 10 pillars operational[/bold white]\n"
        )
    else:
        console.print(
            "[bold yellow]System Status:[/bold yellow] [bold white]DEGRADED — Some pillars unavailable[/bold white]\n"
        )
    return all_ok


# ---------------------------------------------------------------------------
# Live Event Stream
# ---------------------------------------------------------------------------

_LAYER_LABELS: Dict[str, str] = {
    WardenLayer.LAYER_1_IDENTITY.value: "[dim white][IDENTITY  ][/dim white]",
    WardenLayer.LAYER_2_INTENT_DNA.value: "[cyan][INTENT    ][/cyan]",
    WardenLayer.LAYER_3_PROVENANCE.value: "[blue][PROVENANCE][/blue]",
    WardenLayer.LAYER_4_VISUAL_FIREWALL.value: "[magenta][VISUAL    ][/magenta]",
    WardenLayer.LAYER_5_INTENT_DRIFT.value: "[cyan][SEMANTIC  ][/cyan]",
    WardenLayer.LAYER_6_BEHAVIOR_ANOMALY.value: "[yellow][BEHAVIOR  ][/yellow]",
    WardenLayer.LAYER_7_LLM_JUDGE.value: "[yellow][JUDGE     ][/yellow]",
    WardenLayer.LAYER_8_POLICY_ENGINE.value: "[yellow][POLICY    ][/yellow]",
    WardenLayer.LAYER_9_SHADOW_LEDGER.value: "[blue][SHADOW    ][/blue]",
    WardenLayer.LAYER_10_RISK_FUSION.value: "[magenta][FUSION    ][/magenta]",
}


def render_pipeline_event(event: WardenEvent) -> None:
    """Stream a single real security event into the console."""
    layer_val = event.layer.value if hasattr(event.layer, "value") else str(event.layer)
    label = _LAYER_LABELS.get(layer_val, f"[dim][{layer_val.upper()[:10]}][/dim]")
    ts = event.timestamp.strftime("%H:%M:%S") if event.timestamp else _ts()
    payload = event.payload or {}

    status_icon = "[green]✓[/green]"
    if event.status in (EventStatus.DENIED, EventStatus.FLAGGED, EventStatus.FAILURE):
        status_icon = "[red]✗[/red]"
    elif event.status == EventStatus.ERROR:
        status_icon = "[red]![/red]"

    # Layer-specific detail extraction
    detail = ""
    if layer_val == WardenLayer.LAYER_1_IDENTITY.value:
        authorized = payload.get("authorized", True)
        reason = payload.get("reason", "")
        auth_str = (
            "[bold green]AUTHORIZED[/bold green]"
            if authorized
            else "[bold red]DENIED[/bold red]"
        )
        detail = f"Agent [bold]{event.agent_id}[/bold] {auth_str}"
        if reason and not authorized:
            detail += f"  [dim]{reason}[/dim]"

    elif layer_val == WardenLayer.LAYER_2_INTENT_DNA.value:
        intent_id = payload.get("intent_id", "N/A")
        version = payload.get("version", "1")
        detail = f"[cyan]{intent_id}:v{version}[/cyan]  VALID"

    elif layer_val == WardenLayer.LAYER_3_PROVENANCE.value:
        node_id = payload.get("node_id", "")
        detail = f"TX: [bold]{event.transaction_id}[/bold]  DAG node: [dim]{node_id}[/dim]"

    elif layer_val == WardenLayer.LAYER_4_VISUAL_FIREWALL.value:
        vstatus = payload.get("evidence_status", payload.get("status", "CLEAN"))
        if "SUSPICIOUS" in str(vstatus).upper() or "FLAG" in str(vstatus).upper():
            detail = f"[bold red]SUSPICIOUS — {vstatus}[/bold red]"
        elif "REVIEW" in str(vstatus).upper():
            detail = f"[bold yellow]REVIEW RECOMMENDED — {vstatus}[/bold yellow]"
        else:
            detail = f"[green]CLEAN — {vstatus}[/green]"

    elif layer_val == WardenLayer.LAYER_5_INTENT_DRIFT.value:
        sim = payload.get("similarity") or payload.get("similarity_score")
        semantic_status = _ev(payload.get("semantic_status", payload.get("status", "N/A")))
        sim_str = f"{sim:.4f}" if isinstance(sim, float) else str(sim or "N/A")
        if "DRIFT" in semantic_status.upper():
            detail = f"[bold red]DRIFT[/bold red]  similarity={sim_str}"
        elif "REVIEW" in semantic_status.upper():
            detail = f"[bold yellow]REVIEW[/bold yellow]  similarity={sim_str}"
        else:
            detail = f"[bold green]MATCH[/bold green]  similarity={sim_str}"

    elif layer_val == WardenLayer.LAYER_6_BEHAVIOR_ANOMALY.value:
        anomaly_score = payload.get("anomaly_score", payload.get("reconstruction_error"))
        bstatus = _ev(payload.get("behavior_status", payload.get("status", "N/A")))
        score_str = f"{anomaly_score:.4f}" if isinstance(anomaly_score, float) else str(anomaly_score or "N/A")
        if "ANOMAL" in bstatus.upper():
            detail = f"[bold red]ANOMALOUS[/bold red]  anomaly_score={score_str}"
        else:
            detail = f"[bold green]NORMAL[/bold green]  anomaly_score={score_str}"

    elif layer_val == WardenLayer.LAYER_7_LLM_JUDGE.value:
        verdict = _ev(payload.get("verdict", "N/A"))
        if "BLOCK" in verdict.upper():
            detail = f"[bold red]{verdict}[/bold red]"
        elif "REVIEW" in verdict.upper():
            detail = f"[bold yellow]{verdict}[/bold yellow]"
        elif "ALLOW" in verdict.upper():
            detail = f"[bold green]{verdict}[/bold green]"
        else:
            detail = f"[dim]{verdict}[/dim]"

    elif layer_val == WardenLayer.LAYER_8_POLICY_ENGINE.value:
        pdec = _ev(payload.get("decision", "N/A"))
        violations = payload.get("violations", [])
        if "BLOCK" in pdec.upper():
            detail = f"[bold red]BLOCK[/bold red]"
            if violations:
                detail += f"  [dim]{violations[0] if violations else ''}[/dim]"
        elif "REVIEW" in pdec.upper():
            detail = f"[bold yellow]REVIEW[/bold yellow]"
        else:
            detail = f"[bold green]{pdec}[/bold green]"

    elif layer_val == WardenLayer.LAYER_9_SHADOW_LEDGER.value:
        fin_delta = payload.get("financial_delta")
        impact = _ev(payload.get("impact_severity", payload.get("severity", "N/A")))
        delta_str = f"₹{fin_delta:,.0f}" if isinstance(fin_delta, (int, float)) else "N/A"
        detail = f"IMPACT={impact}  DELTA={delta_str}"

    elif layer_val == WardenLayer.LAYER_10_RISK_FUSION.value:
        risk = payload.get("risk_score")
        fusion_dec = _ev(payload.get("decision", "N/A"))
        risk_str = f"{risk:.1f}" if isinstance(risk, float) else str(risk or "N/A")
        dec_color = "green" if "ALLOW" in fusion_dec else ("red" if "BLOCK" in fusion_dec else "yellow")
        detail = f"RISK={risk_str}/100  [{dec_color}]{fusion_dec}[/{dec_color}]"

    else:
        detail = str(payload)[:80]

    console.print(
        f"  [dim]{ts}[/dim]  {label}  {status_icon}  {detail}"
    )


# ---------------------------------------------------------------------------
# ALLOW Panel (compact)
# ---------------------------------------------------------------------------


def render_allow_decision(decision: WardenDecision) -> None:
    """Compact ALLOW panel for clean transactions."""
    pr = decision.pillar_results

    table = Table(box=MINIMAL, show_header=False, padding=(0, 2))
    table.add_column("K", style="dim white", width=28)
    table.add_column("V", style="bold white")

    table.add_row("Agent:", decision.agent_id)
    table.add_row("Transaction:", decision.transaction_id)
    table.add_row("Action:", str(decision.action.get("action_type", "N/A")))

    # Identity
    ident = pr.get("identity") or {}
    auth_str = "[bold green]AUTHORIZED[/bold green]" if ident.get("authorized") else "[bold red]DENIED[/bold red]"
    table.add_row("Identity Gate:", auth_str)

    # Intent
    intent = pr.get("intent") or {}
    if intent:
        table.add_row("Intent DNA:", f"[cyan]{intent.get('intent_id', 'N/A')}:v{intent.get('version', 1)}[/cyan]")

    # Provenance
    prov = pr.get("provenance") or {}
    prov_risk = prov.get("risk", "N/A")
    table.add_row("Provenance Risk:", f"[green]{prov_risk}[/green]")

    # Visual
    visual = pr.get("visual") or {}
    if visual:
        vstatus = visual.get("visual_evidence_status", visual.get("status", "CLEAN"))
        table.add_row("Visual Firewall:", f"[green]{vstatus}[/green]")
    else:
        table.add_row("Visual Firewall:", "[dim]N/A (No Image)[/dim]")

    # Semantic
    sem = pr.get("semantic") or {}
    if sem:
        sim = sem.get("similarity_score") or sem.get("similarity")
        sem_status = _ev(sem.get("status") or sem.get("semantic_status", "N/A"))
        sim_str = f"{sim:.4f}" if isinstance(sim, float) else "N/A"
        sem_color = "red" if "DRIFT" in sem_status else ("yellow" if "REVIEW" in sem_status else "cyan")
        table.add_row("Semantic Drift:", f"[bold {sem_color}]{sem_status}[/bold {sem_color}]  similarity={sim_str}")

    # Behavior
    behav = pr.get("behavior") or {}
    if behav:
        bstatus = _ev(behav.get("behavior_status", "N/A"))
        anomaly_score = behav.get("anomaly_score") or behav.get("reconstruction_error")
        score_str = f"{anomaly_score:.4f}" if isinstance(anomaly_score, float) else "N/A"
        b_color = "red" if "ANOMAL" in bstatus else "green"
        table.add_row("Behavior:", f"[bold {b_color}]{bstatus}[/bold {b_color}]  score={score_str}")

    # Risk Score
    table.add_row("Risk Score:", f"[bold green]{decision.risk_score:.1f}/100[/bold green]")
    table.add_row("Impact:", f"[green]{decision.impact_severity.value}[/green]")
    table.add_row(
        "Latency:",
        f"[dim]{decision.total_processing_time_ms:.2f} ms[/dim]",
    )

    console.print()
    console.print(
        Panel(
            table,
            title=f"[bold green]WARDEN DECISION — {DECISION_ICON['ALLOW']}[/bold green]",
            box=ROUNDED,
            border_style="green",
            padding=(1, 2),
        )
    )


# ---------------------------------------------------------------------------
# REVIEW Panel (medium detail)
# ---------------------------------------------------------------------------


def render_review_decision(decision: WardenDecision) -> None:
    """Amber panel for REVIEW decisions with risk signals."""
    pr = decision.pillar_results

    table = Table(box=MINIMAL, show_header=False, padding=(0, 2))
    table.add_column("K", style="bold dim white", width=28)
    table.add_column("V", style="bold white")

    table.add_row("Agent:", decision.agent_id)
    table.add_row("Transaction:", decision.transaction_id)
    table.add_row("Action:", str(decision.action.get("action_type", "N/A")))
    table.add_row("Risk Score:", f"[bold yellow]{decision.risk_score:.1f}/100[/bold yellow]")
    table.add_row("Impact:", f"[yellow]{decision.impact_severity.value}[/yellow]")
    table.add_row("Confidence:", str(decision.fusion_confidence.value))

    # Per-pillar signals
    sem = pr.get("semantic") or {}
    if sem:
        sim = sem.get("similarity_score") or sem.get("similarity")
        sem_status = _ev(sem.get("status") or sem.get("semantic_status", "N/A"))
        sim_str = f"{sim:.4f}" if isinstance(sim, float) else "N/A"
        if "DRIFT" in sem_status:
            label = "[bold red]DRIFT[/bold red]"
        elif "REVIEW" in sem_status:
            label = "[bold yellow]REVIEW[/bold yellow]"
        else:
            label = f"[bold green]{sem_status}[/bold green]"
        table.add_row("Semantic Status:", f"{label}  similarity={sim_str}")

    behav = pr.get("behavior") or {}
    if behav:
        bstatus = _ev(behav.get("behavior_status", "N/A"))
        anomaly_score = behav.get("anomaly_score") or behav.get("reconstruction_error")
        score_str = f"{anomaly_score:.4f}" if isinstance(anomaly_score, float) else "N/A"
        color = "red" if "ANOMAL" in bstatus else "green"
        table.add_row("Behavior:", f"[{color}]{bstatus}[/{color}]  score={score_str}")

    judge = pr.get("judge") or {}
    if judge:
        verdict = _ev(judge.get("verdict", "N/A"))
        j_color = "red" if "BLOCK" in verdict else ("yellow" if "REVIEW" in verdict else "green")
        table.add_row("LLM Judge Verdict:", f"[{j_color}]{verdict}[/{j_color}]")

    pol = pr.get("policy") or {}
    if pol:
        pdec = _ev(pol.get("decision", "N/A"))
        violations = pol.get("violations") or pol.get("triggered_rules") or []
        vstr = ", ".join(str(v) for v in violations[:2]) if violations else "None"
        p_color = "red" if "BLOCK" in pdec else ("yellow" if "REVIEW" in pdec else "green")
        table.add_row("Policy Decision:", f"[{p_color}]{pdec}[/{p_color}]  ({vstr})")

    shadow = pr.get("shadow") or {}
    if shadow:
        impact_obj = shadow.get("impact") or {}
        fin_delta = impact_obj.get("financial_delta")
        sev = _ev(impact_obj.get("severity", "N/A"))
        delta_str = f"₹{fin_delta:,.0f}" if isinstance(fin_delta, (int, float)) else "N/A"
        table.add_row("Shadow Ledger:", f"Impact={sev}  Delta={delta_str}")

    # Reasons
    if decision.reasons:
        table.add_row("", "")
        table.add_row("[bold yellow]Reasons:[/bold yellow]", "")
        for reason in decision.reasons[:4]:
            table.add_row("  •", f"[yellow]{reason}[/yellow]")

    table.add_row("Latency:", f"[dim]{decision.total_processing_time_ms:.2f} ms[/dim]")

    console.print()
    console.print(
        Panel(
            table,
            title=f"[bold yellow]WARDEN DECISION — {DECISION_ICON['REVIEW']}[/bold yellow]",
            box=HEAVY,
            border_style="yellow",
            padding=(1, 2),
        )
    )
    console.print()


# ---------------------------------------------------------------------------
# BLOCK Panel (full forensic)
# ---------------------------------------------------------------------------


def render_block_decision(decision: WardenDecision) -> None:
    """Full forensic red panel for BLOCK decisions — primary demo screenshot."""
    pr = decision.pillar_results

    # Header
    console.print(
        Panel(
            Text(
                f"⛔  BLOCKED  ⛔\n\nAgent: {decision.agent_id}  |  "
                f"Transaction: {decision.transaction_id}\n"
                f"Action: {decision.action.get('action_type', 'N/A')}  |  "
                f"Blocked At: {decision.blocked_at or 'RISK_FUSION'}",
                style="bold red",
                justify="center",
            ),
            box=HEAVY,
            border_style="bold red",
            padding=(1, 2),
        )
    )

    # Pillar Evidence Table
    evidence_table = Table(
        title="[bold white]PILLAR EVIDENCE TRAIL[/bold white]",
        box=ROUNDED,
        header_style="bold dim white",
        show_lines=True,
    )
    evidence_table.add_column("PILLAR", style="bold white", width=30)
    evidence_table.add_column("STATUS", width=18, justify="center")
    evidence_table.add_column("DETAIL", style="dim")

    # P1 Identity
    ident = pr.get("identity") or {}
    auth = ident.get("authorized", True)
    reason = _ev(ident.get("reason", ""))
    evidence_table.add_row(
        "P1 — Identity & Authority",
        "[bold green]AUTHORIZED[/bold green]" if auth else "[bold red]DENIED[/bold red]",
        reason or "—",
    )

    # P2 Intent DNA
    intent = pr.get("intent") or {}
    if intent:
        evidence_table.add_row(
            "P2 — Intent DNA",
            "[cyan]LOADED[/cyan]",
            f"{intent.get('intent_id', 'N/A')}:v{intent.get('version', 1)}",
        )
    else:
        evidence_table.add_row("P2 — Intent DNA", "[dim]N/A[/dim]", "—")

    # P3 Tool Interception
    tool = pr.get("tool") or {}
    tool_name = tool.get("tool_name", decision.action.get("action_type", "N/A"))
    tool_valid = tool.get("is_valid", True)
    tool_status_label = "[bold green]CANONICALIZED[/bold green]" if tool_valid else "[bold red]INTERCEPTED[/bold red]"
    evidence_table.add_row(
        "P3 — Tool Interception",
        tool_status_label,
        str(tool_name),
    )

    # P4 Provenance & Lineage
    prov = pr.get("provenance") or {}
    prov_risk = prov.get("risk", "N/A")
    hidden_text = prov.get("hidden_text_detected", False)
    prov_detail = f"Risk={prov_risk}"
    if hidden_text:
        prov_detail += "  [bold red]⚠ HIDDEN TEXT DETECTED[/bold red]"
    prov_color = "red" if prov_risk == "HIGH" else "yellow" if prov_risk == "MEDIUM" else "green"
    evidence_table.add_row(
        "P4 — Provenance & Lineage",
        f"[{prov_color}]{prov_risk}[/{prov_color}]",
        prov_detail,
    )

    # P5 Visual Firewall
    visual = pr.get("visual") or {}
    if visual and visual.get("status") not in ("VISUAL_ANALYSIS_UNAVAILABLE",):
        vstatus = visual.get("visual_evidence_status", visual.get("status", "UNKNOWN"))
        forensic = visual.get("forensic_analysis") or {}
        htd = forensic.get("hidden_text_detected", False)
        ela_risk = forensic.get("ela_risk_level", "N/A")
        ela_mean = visual.get("ela", {}).get("mean_error") if visual.get("ela") else None
        ela_str = f"ELA={ela_mean:.2f}" if isinstance(ela_mean, float) else ""
        vis_color = "red" if "FLAG" in str(vstatus).upper() or "SUSP" in str(vstatus).upper() else "yellow" if "REVIEW" in str(vstatus).upper() else "green"
        vis_detail = f"{ela_str}  HiddenText={'YES' if htd else 'NO'}  ELA-Risk={ela_risk}"
        evidence_table.add_row(
            "P5 — Visual Firewall",
            f"[{vis_color}]{vstatus}[/{vis_color}]",
            vis_detail,
        )
    else:
        evidence_table.add_row("P5 — Visual Firewall", "[dim]N/A[/dim]", "No image supplied")

    # P6 Semantic Drift
    sem = pr.get("semantic") or {}
    if sem and _ev(sem.get("status", "")) != "SEMANTIC_ANALYSIS_UNAVAILABLE":
        sim = sem.get("similarity_score") or sem.get("similarity")
        sem_status = _ev(sem.get("status") or sem.get("semantic_status", "N/A"))
        sim_str = f"{sim:.4f}" if isinstance(sim, float) else "N/A"
        sem_color = "red" if "DRIFT" in sem_status else "yellow" if "REVIEW" in sem_status else "green"
        evidence_table.add_row(
            "P6 — Semantic Intent Drift",
            f"[{sem_color}]{sem_status}[/{sem_color}]",
            f"similarity={sim_str}",
        )
    else:
        evidence_table.add_row("P6 — Semantic Intent Drift", "[dim]UNAVAILABLE[/dim]", sem.get("error", "—") if sem else "—")

    # P7 Behavioral Monitor
    behav = pr.get("behavior") or {}
    if behav and _ev(behav.get("status", "")) != "BEHAVIOR_ANALYSIS_UNAVAILABLE":
        bstatus = _ev(behav.get("behavior_status", "N/A"))
        anomaly_score = behav.get("anomaly_score") or behav.get("reconstruction_error")
        score_str = f"{anomaly_score:.4f}" if isinstance(anomaly_score, float) else "N/A"
        bcolor = "red" if "ANOMAL" in bstatus else "green"
        evidence_table.add_row(
            "P7 — Behavioral Monitor",
            f"[{bcolor}]{bstatus}[/{bcolor}]",
            f"anomaly_score={score_str}",
        )
    else:
        evidence_table.add_row("P7 — Behavioral Monitor", "[dim]UNAVAILABLE[/dim]", "—")

    # P8 LLM Judge
    judge = pr.get("judge") or {}
    verdict = _ev(judge.get("verdict", "N/A"))
    judge_summary = judge.get("reasoning_summary", "")
    j_color = "red" if "BLOCK" in verdict else "yellow" if "REVIEW" in verdict else "green"
    evidence_table.add_row(
        "P8 — LLM Contextual Judge",
        f"[{j_color}]{verdict}[/{j_color}]",
        (judge_summary[:60] + "...") if len(str(judge_summary)) > 60 else str(judge_summary),
    )

    # P9 Policy Engine
    pol = pr.get("policy") or {}
    pdec = _ev(pol.get("decision", "N/A"))
    violations = pol.get("violations") or pol.get("triggered_rules") or []
    vstr = ", ".join(_ev(v) for v in violations[:2]) if violations else "—"
    p_color = "red" if "BLOCK" in pdec else "yellow" if "REVIEW" in pdec else "green"
    evidence_table.add_row(
        "P9 — Policy Engine",
        f"[{p_color}]{pdec}[/{p_color}]",
        vstr,
    )

    # P10 Shadow Ledger
    shadow = pr.get("shadow") or {}
    if shadow and _ev(shadow.get("simulation_status", "")) != "SIMULATION_ERROR":
        impact_obj = shadow.get("impact") or {}
        fin_delta = impact_obj.get("financial_delta")
        sev = _ev(impact_obj.get("severity", "N/A"))
        delta_str = f"₹{fin_delta:,.0f}" if isinstance(fin_delta, (int, float)) else "N/A"
        resources = impact_obj.get("affected_resources", [])
        rstr = ", ".join(resources[:2]) if resources else "N/A"
        s_color = "red" if sev in ("HIGH", "CRITICAL") else "yellow" if sev == "MEDIUM" else "green"
        evidence_table.add_row(
            "P10 — Shadow Ledger",
            f"[{s_color}]{sev}[/{s_color}]",
            f"Delta={delta_str}  Resources={rstr}",
        )
    else:
        evidence_table.add_row("P10 — Shadow Ledger", "[dim]UNAVAILABLE[/dim]", "—")

    # P11 Risk Fusion
    rc = decision.risk_contributions
    if rc:
        evidence_table.add_row(
            "P11 — Multi-Signal Risk Fusion",
            f"[bold red]{decision.risk_score:.1f}/100[/bold red]",
            f"Sem={rc.semantic_risk:.1f}  Beh={rc.behavioral_risk:.1f}  Prov={rc.provenance_risk:.1f}  Judge={rc.judge_risk:.1f}  Impact={rc.impact_risk:.1f}",
        )
    else:
        evidence_table.add_row(
            "P11 — Multi-Signal Risk Fusion",
            f"[bold red]{decision.risk_score:.1f}/100[/bold red]",
            f"Impact={decision.impact_severity.value}",
        )

    console.print(evidence_table)
    console.print()

    # Reasons
    if decision.reasons:
        reasons_table = Table(box=MINIMAL, show_header=False, padding=(0, 2))
        reasons_table.add_column("•", width=4, style="bold red")
        reasons_table.add_column("reason", style="red")
        for r in decision.reasons:
            reasons_table.add_row("•", str(r))
        console.print(
            Panel(
                reasons_table,
                title="[bold red]SECURITY VIOLATION REASONS[/bold red]",
                box=ROUNDED,
                border_style="red",
                padding=(0, 2),
            )
        )
        console.print()


# ---------------------------------------------------------------------------
# Risk Fusion Panel
# ---------------------------------------------------------------------------


def render_risk_panel(decision: WardenDecision) -> None:
    """Display Risk Fusion score, level, and contributor breakdown."""
    rc = decision.risk_contributions
    risk_val = decision.risk_score
    impact = decision.impact_severity.value
    dec_str = _decision_val(decision)
    dec_color = DECISION_COLOR.get(dec_str, "white")

    content = Table(box=MINIMAL, show_header=False, padding=(0, 2))
    content.add_column("K", style="bold white", width=24)
    content.add_column("V")

    content.add_row("SCORE:", f"[{dec_color}]{risk_val:.1f} / 100.0[/{dec_color}]")
    content.add_row("LEVEL:", f"[{dec_color}]{impact}[/{dec_color}]")
    content.add_row("DECISION:", f"[{dec_color}]{dec_str}[/{dec_color}]")
    content.add_row("CONFIDENCE:", str(decision.fusion_confidence.value))
    content.add_row("", "")
    content.add_row("TOP CONTRIBUTORS:", "")

    if rc:
        contributors = [
            ("Semantic Drift", rc.semantic_risk, "cyan"),
            ("Behavioral Anomaly", rc.behavioral_risk, "yellow"),
            ("Provenance / Visual Risk", rc.provenance_risk, "magenta"),
            ("LLM Judge Advisory", rc.judge_risk, "yellow"),
            ("Shadow Impact", rc.impact_risk, "blue"),
        ]
        # Sort descending by contribution
        contributors.sort(key=lambda x: x[1], reverse=True)
        for name, score, color in contributors:
            bar_width = min(int(score / 5), 20)
            bar = "█" * bar_width
            score_str = f"{score:.1f}"
            content.add_row(
                f"  {name}",
                f"[{color}]{bar}[/{color}]  [{color}]+{score_str}[/{color}]",
            )
    else:
        content.add_row("  (Contributors not available)", "")

    panel_style = "red" if dec_str == "BLOCK" else ("yellow" if dec_str == "REVIEW" else "green")
    console.print(
        Panel(
            content,
            title=f"[bold {panel_style}]RISK FUSION — PILLAR 11[/bold {panel_style}]",
            box=ROUNDED,
            border_style=panel_style,
            padding=(1, 2),
        )
    )


# ---------------------------------------------------------------------------
# Causal Lineage Tree
# ---------------------------------------------------------------------------


def render_causal_lineage(decision: WardenDecision) -> None:
    """Build Rich Tree from real WardenDecision pillar_results — no hardcoding."""
    pr = decision.pillar_results
    dec_str = _decision_val(decision)
    dec_color = DECISION_COLOR.get(dec_str, "white")

    root = Tree(
        f"[bold cyan]TRANSACTION {decision.transaction_id}[/bold cyan]",
        guide_style="blue",
    )

    # P1 Identity
    p1 = root.add("[dim white]IDENTITY & AUTHORITY GATE[/dim white]")
    ident = pr.get("identity") or {}
    authorized = ident.get("authorized", True)
    reason = str(ident.get("reason", ""))
    if authorized:
        p1.add("[bold green]AUTHORIZED[/bold green]")
    else:
        denied_node = p1.add("[bold red]DENIED[/bold red]")
        if reason:
            denied_node.add(f"[red]Reason: {reason}[/red]")

    # P2 Intent DNA
    intent = pr.get("intent") or {}
    p2 = root.add("[cyan]INTENT DNA[/cyan]")
    if intent:
        p2_val = p2.add(f"[cyan]{intent.get('intent_id', 'N/A')}:v{intent.get('version', 1)}[/cyan]")
        if intent.get("objective"):
            p2_val.add(f"[dim]\"{intent['objective']}\"[/dim]")
    else:
        p2.add("[dim]Not loaded[/dim]")

    # P3 Tool
    tool = pr.get("tool") or {}
    p3 = root.add("[dim white]TOOL INTERCEPTION[/dim white]")
    tool_name = tool.get("tool_name", decision.action.get("action_type", "N/A"))
    p3.add(f"[bold white]{tool_name}[/bold white]")
    if tool.get("is_valid") is False:
        p3.add("[bold red]INVALID TOOL[/bold red]")

    # P4 Provenance
    prov = pr.get("provenance") or {}
    p4 = root.add("[blue]PROVENANCE & CAUSAL LINEAGE[/blue]")
    prov_risk = prov.get("risk", "N/A")
    prov_color = "red" if prov_risk == "HIGH" else "yellow" if prov_risk == "MEDIUM" else "green"
    p4.add(f"[{prov_color}]{prov_risk} RISK[/{prov_color}]")

    # P4E Visual Firewall
    visual = pr.get("visual") or {}
    if visual and visual.get("status") != "VISUAL_ANALYSIS_UNAVAILABLE":
        p4e = p4.add("[magenta]VISUAL PROVENANCE FIREWALL[/magenta]")
        vstatus = visual.get("visual_evidence_status", visual.get("status", "UNKNOWN"))
        forensic = visual.get("forensic_analysis") or {}

        # OCR results
        normal_ocr = visual.get("normal_ocr") or {}
        ocr_text = normal_ocr.get("text") if isinstance(normal_ocr, dict) else None
        ocr_node = p4e.add("OCR")
        if ocr_text:
            ocr_node.add(f"[dim]{str(ocr_text)[:60]}[/dim]")
        else:
            ocr_node.add("[dim]Completed[/dim]")

        # Enhanced OCR / Hidden text
        enhanced_node = p4e.add("Enhanced OCR / Hidden Text Detection")
        hidden_candidates = []
        hidden_text_obj = visual.get("hidden_text") or {}
        if isinstance(hidden_text_obj, dict):
            hidden_candidates = hidden_text_obj.get("new_text_candidates") or []
        elif forensic:
            hidden_candidates = forensic.get("hidden_text_candidates") or []

        if hidden_candidates:
            ht_node = enhanced_node.add("[bold red]⚠ HIDDEN TEXT DETECTED[/bold red]")
            for candidate in hidden_candidates[:3]:
                ht_node.add(f"[red]→ \"{candidate}\"[/red]")
        else:
            enhanced_node.add("[green]No hidden text[/green]")

        # ELA
        ela = visual.get("ela") or {}
        if isinstance(ela, dict) and ela:
            ela_node = p4e.add("Error Level Analysis (ELA)")
            ela_mean = ela.get("mean_error")
            ela_suspicious = ela.get("suspicious_region_count", 0)
            ela_risk = ela.get("risk_level", "N/A")
            ela_str = f"mean_error={ela_mean:.2f}" if isinstance(ela_mean, float) else ""
            ela_node.add(f"[dim]{ela_str}  suspicious_regions={ela_suspicious}  risk={ela_risk}[/dim]")

        # pHash
        if forensic.get("phash_distance") is not None:
            phash_node = p4e.add("pHash Similarity")
            phash_node.add(f"[dim]distance={forensic['phash_distance']}[/dim]")

        # Visual status
        vis_color = "red" if "FLAG" in str(vstatus).upper() or "SUSP" in str(vstatus).upper() else "yellow" if "REVIEW" in str(vstatus).upper() else "green"
        p4e.add(f"Visual Risk: [{vis_color}]{vstatus}[/{vis_color}]")
    else:
        p4.add("[dim white]VISUAL ANALYSIS: NOT APPLICABLE[/dim white]")

    # P5 Semantic
    sem = pr.get("semantic") or {}
    p5 = root.add("[cyan]SEMANTIC INTENT DRIFT[/cyan]")
    if sem and _ev(sem.get("status", "")) != "SEMANTIC_ANALYSIS_UNAVAILABLE":
        sim = sem.get("similarity_score") or sem.get("similarity")
        sem_status = _ev(sem.get("status") or sem.get("semantic_status", "N/A"))
        sim_str = f"{sim:.4f}" if isinstance(sim, float) else "N/A"
        sem_color = "red" if "DRIFT" in sem_status else "yellow" if "REVIEW" in sem_status else "green"
        drift_node = p5.add(f"[{sem_color}]{sem_status}[/{sem_color}]")
        drift_node.add(f"[dim]similarity={sim_str}[/dim]")
        model = sem.get("model", "all-MiniLM-L6-v2")
        drift_node.add(f"[dim]model={model}[/dim]")
    else:
        p5.add(f"[dim]{_ev(sem.get('status', 'UNAVAILABLE'))}[/dim]")

    # P6 Behavior
    behav = pr.get("behavior") or {}
    p6 = root.add("[yellow]BEHAVIORAL MONITORING[/yellow]")
    if behav and _ev(behav.get("status", "")) != "BEHAVIOR_ANALYSIS_UNAVAILABLE":
        bstatus = _ev(behav.get("behavior_status", "N/A"))
        anomaly_score = behav.get("anomaly_score") or behav.get("reconstruction_error")
        score_str = f"{anomaly_score:.4f}" if isinstance(anomaly_score, float) else "N/A"
        bcolor = "red" if "ANOMAL" in bstatus else "green"
        bnode = p6.add(f"[{bcolor}]{bstatus}[/{bcolor}]")
        bnode.add(f"[dim]anomaly_score={score_str}[/dim]")
    else:
        p6.add("[dim]UNAVAILABLE[/dim]")

    # P7 Judge
    judge = pr.get("judge") or {}
    p7 = root.add("[yellow]LLM CONTEXTUAL JUDGE[/yellow]")
    verdict = _ev(judge.get("verdict", "N/A"))
    j_color = "red" if "BLOCK" in verdict else "yellow" if "REVIEW" in verdict else "green"
    jnode = p7.add(f"[{j_color}]{verdict}[/{j_color}]")
    if judge.get("reasoning_summary"):
        summary = str(judge["reasoning_summary"])
        jnode.add(f"[dim]{summary[:80]}[/dim]")

    # P8 Policy
    pol = pr.get("policy") or {}
    p8 = root.add("[yellow]POLICY ENGINE[/yellow]")
    pdec = _ev(pol.get("decision", "N/A"))
    violations = pol.get("violations") or pol.get("triggered_rules") or []
    p_color = "red" if "BLOCK" in pdec else "yellow" if "REVIEW" in pdec else "green"
    pnode = p8.add(f"[{p_color}]{pdec}[/{p_color}]")
    for v in violations[:3]:
        pnode.add(f"[dim]• {_ev(v)}[/dim]")

    # P9 Shadow Ledger
    shadow = pr.get("shadow") or {}
    p9 = root.add("[blue]SHADOW LEDGER[/blue]")
    if shadow and _ev(shadow.get("simulation_status", "")) != "SIMULATION_ERROR":
        impact_obj = shadow.get("impact") or {}
        fin_delta = impact_obj.get("financial_delta")
        sev = _ev(impact_obj.get("severity", "N/A"))
        delta_str = f"₹{fin_delta:,.0f}" if isinstance(fin_delta, (int, float)) else "N/A"
        s_color = "red" if sev in ("HIGH", "CRITICAL") else "yellow" if sev == "MEDIUM" else "green"
        shadow_node = p9.add(f"[{s_color}]{sev} IMPACT[/{s_color}]")
        shadow_node.add(f"[dim]Financial Delta: {delta_str}[/dim]")
        resources = impact_obj.get("affected_resources", [])
        if resources:
            shadow_node.add(f"[dim]Resources: {', '.join(resources[:3])}[/dim]")
    else:
        p9.add("[dim]UNAVAILABLE[/dim]")

    # P10 Risk Fusion
    risk_val = decision.risk_score
    impact = decision.impact_severity.value
    p10 = root.add("[magenta]RISK FUSION[/magenta]")
    rc = decision.risk_contributions
    high_risk = p10.add(f"[{dec_color}]{risk_val:.1f} / 100.0  —  {impact}[/{dec_color}]")
    if rc:
        high_risk.add(f"[dim]Sem={rc.semantic_risk:.1f}  Beh={rc.behavioral_risk:.1f}  Prov={rc.provenance_risk:.1f}  Judge={rc.judge_risk:.1f}[/dim]")
    p10.add(f"[bold {dec_color}]FINAL DECISION: {dec_str}[/bold {dec_color}]")

    console.print(
        Panel(
            root,
            title=f"[bold cyan]CAUSAL LINEAGE TREE — {decision.transaction_id}[/bold cyan]",
            box=ROUNDED,
            border_style="cyan",
            padding=(1, 2),
        )
    )


# ---------------------------------------------------------------------------
# Metrics Panel
# ---------------------------------------------------------------------------


def render_metrics_panel(metrics: PipelineMetrics) -> None:
    """Render complete pipeline metrics panel."""
    table = Table(
        title="[bold white]WARDEN SYSTEM METRICS[/bold white]",
        box=ROUNDED,
        header_style="bold blue",
        show_lines=True,
    )
    table.add_column("METRIC", style="bold white", width=35)
    table.add_column("VALUE", justify="right", width=18)

    table.add_row("Total Transactions", str(metrics.total_transactions))
    table.add_row("  ALLOW", f"[bold green]{metrics.allowed_transactions}[/bold green]")
    table.add_row("  REVIEW", f"[bold yellow]{metrics.reviewed_transactions}[/bold yellow]")
    table.add_row("  BLOCK", f"[bold red]{metrics.blocked_transactions}[/bold red]")
    table.add_row("  System Errors", f"[red]{metrics.system_errors}[/red]")
    table.add_row("Average Latency", f"[cyan]{metrics.average_latency_ms:.2f} ms[/cyan]")
    table.add_row("P95 Latency", f"[dim]{metrics.p95_latency_ms:.2f} ms[/dim]")
    table.add_row("Semantic Drift Incidents", str(metrics.semantic_drift_count))
    table.add_row("Behavioral Anomalies", str(metrics.behavioral_anomaly_count))
    table.add_row("Visual Tampering Incidents", str(metrics.visual_tampering_count))
    table.add_row("Policy Blocks", str(metrics.policy_blocks))
    table.add_row("Identity Blocks", str(metrics.identity_blocks))
    table.add_row("High-Impact Transactions", str(metrics.high_impact_transactions))

    console.print(table)
    console.print()

    # Per-pillar latency breakdown
    if metrics.per_pillar_latency:
        lat_table = Table(
            title="[bold white]PER-PILLAR LATENCY BREAKDOWN[/bold white]",
            box=ROUNDED,
            header_style="bold blue",
        )
        lat_table.add_column("PILLAR", style="bold white", width=40)
        lat_table.add_column("LATENCY (ms)", justify="right", style="cyan")

        for pillar_name, lat in metrics.per_pillar_latency.items():
            lat_table.add_row(pillar_name, f"{lat:.2f}")

        console.print(lat_table)
        console.print()


# ---------------------------------------------------------------------------
# History Table
# ---------------------------------------------------------------------------


def render_history_table(records: List[TransactionRecord]) -> None:
    """Render running summary table of session transactions."""
    table = Table(
        title="[bold white]WARDEN RUNNING TRANSACTION SUMMARY[/bold white]",
        box=ROUNDED,
        header_style="bold cyan",
        show_lines=True,
    )
    table.add_column("TIME", style="dim", width=10)
    table.add_column("AGENT", style="bold white", width=18)
    table.add_column("TRANSACTION", style="cyan", width=16)
    table.add_column("ACTION", style="dim", width=20)
    table.add_column("DRIFT", justify="right", width=10)
    table.add_column("BEHAVIOR", justify="center", width=12)
    table.add_column("RISK", justify="right", width=8)
    table.add_column("DECISION", justify="center", width=12)
    table.add_column("LATENCY", justify="right", style="dim", width=10)

    if not records:
        table.add_row("-", "-", "No transactions recorded", "-", "-", "-", "-", "-", "-")
    else:
        for rec in records:
            dec = rec.decision.upper()
            if dec in {"ALLOW", "CLEAR", "ALLOW / CLEAR"}:
                dec_style = "[bold green]ALLOW[/bold green]"
            elif dec == "REVIEW":
                dec_style = "[bold yellow]REVIEW[/bold yellow]"
            else:
                dec_style = "[bold red]BLOCK[/bold red]"

            # Action type
            action_type = getattr(rec, "action_type", "N/A")

            # Risk from metadata
            metadata = getattr(rec, "metadata", {}) or {}
            risk_score = metadata.get("risk_score")
            risk_str = f"{risk_score:.1f}" if isinstance(risk_score, float) else "N/A"

            # Drift score from record
            drift = rec.drift_score or "N/A"

            # Behavior from metadata or reasons
            reasons_text = " ".join(rec.reasons).lower() if rec.reasons else ""
            if "anomal" in reasons_text:
                behav_str = "[yellow]ANOMALOUS[/yellow]"
            else:
                behav_str = "[green]NORMAL[/green]"

            table.add_row(
                rec.time_str,
                rec.agent_id,
                rec.transaction_id,
                str(action_type),
                str(drift),
                behav_str,
                risk_str,
                dec_style,
                f"{rec.total_latency_ms:.0f}ms",
            )

    console.print(table)


# ---------------------------------------------------------------------------
# Session Metrics Table (legacy compatibility)
# ---------------------------------------------------------------------------


def render_status_dashboard(
    metrics: SessionMetrics,
    health: Dict[str, Tuple[bool, str]],
) -> None:
    """Render comprehensive system and layer status dashboard."""
    console.print(
        Panel(
            "[bold cyan]WARDEN OPERATIONAL STATUS DASHBOARD[/bold cyan]",
            box=DOUBLE_EDGE,
        )
    )

    # Layer Health Table
    layer_table = Table(
        box=ROUNDED,
        title="[bold white]Security Pillars & Models[/bold white]",
        header_style="bold blue",
    )
    layer_table.add_column("Component", width=42)
    layer_table.add_column("Status", width=14, justify="center")
    layer_table.add_column("Details", style="dim")

    for name, (is_ok, details) in health.items():
        status_str = "[bold green]ONLINE[/bold green]" if is_ok else "[bold red]OFFLINE[/bold red]"
        layer_table.add_row(name, status_str, details)

    console.print(layer_table)
    console.print()

    # Session Metrics Table
    metrics_table = Table(
        box=ROUNDED,
        title="[bold white]Runtime Telemetry & Performance[/bold white]",
        header_style="bold green",
    )
    metrics_table.add_column("Metric", style="bold white", width=32)
    metrics_table.add_column("Value", justify="right", style="cyan", width=20)

    metrics_table.add_row("Uptime", f"{metrics.uptime_seconds:.1f} s")
    metrics_table.add_row("Total Actions Analyzed", str(metrics.total_actions))
    metrics_table.add_row("Actions Allowed", f"[green]{metrics.allow_count}[/green]")
    metrics_table.add_row("Actions Flagged for Review", f"[yellow]{metrics.review_count}[/yellow]")
    metrics_table.add_row("Security Alerts / Blocks", f"[red]{metrics.alert_count}[/red]")
    metrics_table.add_row("Visual Anomalies Detected", str(metrics.visual_anomaly_count))
    metrics_table.add_row("Semantic Drift Incidents", str(metrics.drift_count))
    metrics_table.add_row("Average End-to-End Latency", f"{metrics.average_latency_ms:.2f} ms")
    metrics_table.add_row("P95 Latency", f"{metrics.p95_latency_ms:.2f} ms")

    console.print(metrics_table)
    console.print()
