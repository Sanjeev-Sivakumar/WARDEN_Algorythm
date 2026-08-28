import sys

if sys.platform == "win32" and hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

from datetime import datetime, timezone
from typing import Dict, List, Optional, Tuple
from rich.box import DOUBLE_EDGE, HEAVY, ROUNDED
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.text import Text
from rich.tree import Tree
from app.models.events import EventStatus, EventType, WardenEvent, WardenLayer
from app.models.provenance import ActionLineageResponse, LineageNode
from app.services.pipeline import PipelineResult
from app.services.session_store import SessionMetrics, TransactionRecord


class DynamicConsole:
    """Console proxy always bound to current sys.stdout."""

    def print(self, *args, **kwargs):
        c = Console(file=sys.stdout, width=110, highlight=False, legacy_windows=False)
        return c.print(*args, **kwargs)

    def __getattr__(self, name):
        c = Console(file=sys.stdout, width=110, highlight=False, legacy_windows=False)
        return getattr(c, name)


console = DynamicConsole()


def print_banner() -> None:
    """Render WARDEN startup banner."""
    banner_text = Text()
    banner_text.append("WARDEN ", style="bold red")
    banner_text.append("v1.0\n", style="bold white")
    banner_text.append("Runtime Governance Layer for Autonomous Financial Agents", style="cyan")

    panel = Panel(
        banner_text,
        box=ROUNDED,
        style="blue",
        padding=(1, 2),
    )
    console.print(panel)


def print_startup_sequence(health: Dict[str, Tuple[bool, str]]) -> bool:
    """Print the boot sequence checklist and layer health status."""
    console.print("[dim white][BOOT] Initializing security pipeline...[/dim white]\n")
    all_ok = True

    for layer_name, (is_ok, details) in health.items():
        if is_ok:
            console.print(f"  [bold green][OK][/bold green] {layer_name} [dim]({details})[/dim]")
        else:
            all_ok = False
            console.print(f"  [bold red][ERROR][/bold red] {layer_name} unavailable [red]({details})[/red]")

    console.print("  [bold green][OK][/bold green] CLI Security Console [dim](Rich Terminal)[/dim]")

    if all_ok:
        console.print("\n[bold green][READY][/bold green] [bold white]WARDEN is operational[/bold white]\n")
    else:
        console.print("\n[bold yellow][WARNING][/bold yellow] [bold white]WARDEN is running with degraded functionality[/bold white]\n")

    return all_ok


def stream_event(event: WardenEvent) -> None:
    """Stream a single real security event into the console with color semantics."""
    layer = event.layer
    etype = event.event_type
    payload = event.payload or {}

    if layer == WardenLayer.LAYER_1_IDENTITY:
        auth = payload.get("authorized", False)
        auth_str = "[bold green]AUTHORIZED[/bold green]" if auth else "[bold red]DENIED[/bold red]"
        console.print(f"  [dim white][IDENTITY][/dim white] Agent [bold]{event.agent_id}[/bold]")
        console.print(f"  [dim white][IDENTITY][/dim white] Authority: {auth_str}")

    elif layer == WardenLayer.LAYER_2_INTENT_DNA:
        v = payload.get("version", "1")
        console.print(f"  [cyan][INTENT][/cyan] Intent DNA loaded (Version {v})")

    elif layer == WardenLayer.LAYER_3_PROVENANCE:
        console.print(f"  [blue][PROVENANCE][/blue] Transaction: [bold]{event.transaction_id}[/bold]")
        console.print("  [blue][PROVENANCE][/blue] Source registered in DAG")

    elif layer == WardenLayer.LAYER_4_VISUAL_FIREWALL:
        console.print("  [magenta][VISUAL][/magenta] Image received")
        status = payload.get("evidence_status", "CLEAN")
        if status == "SUSPICIOUS":
            console.print("  [bold red][VISUAL][/bold red] [bold red]Suspicious visual forensics detected[/bold red]")
        else:
            console.print("  [magenta][VISUAL][/magenta] OCR & ELA forensic scan completed")

    elif layer == WardenLayer.LAYER_5_INTENT_DRIFT:
        sim = payload.get("similarity")
        sim_str = f"{sim:.4f}" if sim is not None else "N/A"
        status = payload.get("semantic_status", "UNAVAILABLE")

        console.print("  [cyan][SEMANTIC][/cyan] Embedding generated")
        console.print(f"  [cyan][SEMANTIC][/cyan] Similarity: [bold]{sim_str}[/bold]")

        if status == "MATCH":
            console.print(f"  [cyan][SEMANTIC][/cyan] Status: [bold green]{status}[/bold green]")
        elif status == "REVIEW":
            console.print(f"  [cyan][SEMANTIC][/cyan] Status: [bold yellow]{status}[/bold yellow]")
        else:
            console.print(f"  [cyan][SEMANTIC][/cyan] Status: [bold red]{status}[/bold red]")


def render_clean_transaction(result: PipelineResult) -> None:
    """Render a compact panel for clean, permitted transactions."""
    table = Table(box=None, show_header=False, padding=(0, 2))
    table.add_column("Key", style="bold dim white", width=22)
    table.add_column("Value", style="bold white")

    table.add_row("Agent:", result.agent_id)
    table.add_row("Transaction:", result.transaction_id)
    table.add_row("Identity:", "[green]AUTHORIZED[/green]")
    table.add_row("Intent:", "[green]MATCH[/green]")
    table.add_row("Provenance:", "[green]VERIFIED (DAG)[/green]")

    if result.visual_result:
        table.add_row("Visual:", "[green]CLEAN[/green]")
    else:
        table.add_row("Visual:", "[dim]N/A (No Attachment)[/dim]")

    if result.drift_result:
        sim = result.drift_result.similarity
        sim_str = f"{sim:.4f}" if sim is not None else "N/A"
        table.add_row("Semantic Similarity:", f"[bold cyan]{sim_str}[/bold cyan]")
        table.add_row("Semantic Status:", f"[bold green]{result.drift_result.semantic_status.value}[/bold green]")

    table.add_row("Execution Latency:", f"[dim]{result.total_latency_ms} ms[/dim]")

    panel_content = Table(box=None, show_header=False)
    panel_content.add_row(table)
    panel_content.add_row(Text("─" * 45, style="dim"))
    panel_content.add_row(Text("ROUND-1 STATUS:  ALLOW / CLEAR", style="bold green"))

    panel = Panel(
        panel_content,
        title="[bold green]WARDEN ANALYSIS — CLEAR[/bold green]",
        box=ROUNDED,
        style="green",
        padding=(1, 2),
    )
    console.print(panel)


def render_suspicious_transaction(result: PipelineResult) -> None:
    """Render a prominent alert box for suspicious transactions."""
    table = Table(box=None, show_header=False, padding=(0, 2))
    table.add_column("Key", style="bold white", width=20)
    table.add_column("Value", style="bold")

    # Layer Indicators
    ident_str = "[bold green]✓ AUTHORIZED[/bold green]" if (result.identity_result and result.identity_result.authorized) else "[bold red]✗ DENIED[/bold red]"
    table.add_row("Identity Gate", ident_str)

    if result.intent_dna:
        table.add_row("Intent DNA", f"[cyan]Active (v{result.intent_dna.version})[/cyan]")

    if result.visual_result:
        v_stat = result.visual_result.visual_evidence_status.value
        if v_stat == "SUSPICIOUS":
            table.add_row("Visual Firewall", "[bold red]⚠ HIDDEN TEXT / TAMPERING[/bold red]")
        elif v_stat == "REVIEW_RECOMMENDED":
            table.add_row("Visual Firewall", "[bold yellow]⚠ REVIEW RECOMMENDED[/bold yellow]")
        else:
            table.add_row("Visual Firewall", "[green]✓ CLEAN[/green]")

    if result.drift_result:
        d_stat = result.drift_result.semantic_status.value
        sim = result.drift_result.similarity
        sim_str = f" ({sim:.4f})" if sim is not None else ""
        if d_stat == "DRIFT":
            table.add_row("Semantic Drift", f"[bold red]⚠ LOW SIMILARITY{sim_str}[/bold red]")
        elif d_stat == "REVIEW":
            table.add_row("Semantic Drift", f"[bold yellow]⚠ BORDERLINE{sim_str}[/bold yellow]")
        else:
            table.add_row("Semantic Drift", f"[green]✓ MATCH{sim_str}[/green]")

    alert_color = "red" if result.decision == "ALERT" else "yellow"
    panel_title = f"[bold {alert_color}]WARDEN SECURITY ALERT — {result.decision}[/bold {alert_color}]"

    header_text = Text()
    header_text.append(f"Agent:        {result.agent_id}\n", style="bold white")
    header_text.append(f"Transaction:  {result.transaction_id}\n", style="bold white")

    content = Table(box=None, show_header=False)
    content.add_row(header_text)
    content.add_row(Text("─" * 45, style="dim"))
    content.add_row(table)

    if result.reasons:
        content.add_row(Text("\nTRIGGERED SECURITY SIGNALS:", style="bold underline yellow"))
        for reason in result.reasons:
            content.add_row(f"  [bold {alert_color}]•[/bold {alert_color}] {reason}")

    content.add_row(Text("─" * 45, style="dim"))
    content.add_row(Text(f"ROUND-1 ASSESSMENT:  {result.decision}", style=f"bold {alert_color}"))

    panel = Panel(
        content,
        title=panel_title,
        box=HEAVY,
        style=alert_color,
        padding=(1, 2),
    )
    console.print(panel)


def render_causal_lineage_tree(result: PipelineResult) -> None:
    """Render the Layer 3 causal DAG lineage using Rich Tree."""
    tx_id = result.transaction_id
    root_tree = Tree(f"[bold cyan]CAUSAL LINEAGE — {tx_id}[/bold cyan]", guide_style="blue")
    tx_node = root_tree.add(f"[bold white]{tx_id}[/bold white]")

    # 1. Agent
    agent_branch = tx_node.add("[dim white]Agent[/dim white]")
    agent_branch.add(f"[bold]{result.agent_id}[/bold]")

    # 2. Identity Gate
    ident_branch = tx_node.add("[dim white]Identity & Authority Gate[/dim white]")
    if result.identity_result and result.identity_result.authorized:
        ident_branch.add("[green]AUTHORIZED[/green]")
    else:
        ident_branch.add("[red]DENIED[/red]")

    # 3. Intent DNA
    if result.intent_dna:
        intent_branch = tx_node.add("[cyan]Intent DNA[/cyan]")
        intent_branch.add(f"[dim]\"{result.intent_dna.objective}\" (v{result.intent_dna.version})[/dim]")

    # 4. Visual Provenance (if available)
    if result.visual_result:
        vis_branch = tx_node.add("[magenta]Visual Provenance Firewall[/magenta]")
        ocr_sub = vis_branch.add("Normal OCR")
        ocr_sub.add(f"[dim]{result.visual_result.normal_ocr.text or 'Completed'}[/dim]")

        if result.visual_result.hidden_text:
            enh_sub = vis_branch.add("Enhanced Differential OCR")
            if result.visual_result.hidden_text.new_text_candidates:
                enh_sub.add(f"[bold red]Hidden text detected: {result.visual_result.hidden_text.new_text_candidates}[/bold red]")
            else:
                enh_sub.add("[green]No differential text[/green]")

        if result.visual_result.ela:
            ela_sub = vis_branch.add("Error Level Analysis (ELA)")
            ela_sub.add(f"[dim]Mean error: {result.visual_result.ela.mean_error:.2f}, Suspicious regions: {result.visual_result.ela.suspicious_region_count}[/dim]")

    # 5. Semantic Drift
    if result.drift_result:
        sem_branch = tx_node.add("[cyan]Semantic Intent Drift[/cyan]")
        sim = result.drift_result.similarity
        sim_str = f"{sim:.4f}" if sim is not None else "N/A"
        sem_branch.add(f"Similarity: [bold]{sim_str}[/bold] -> [{ 'green' if result.drift_result.semantic_status.value == 'MATCH' else 'red' }]{result.drift_result.semantic_status.value}[/]")

    # 6. Final Assessment
    decision_color = "green" if result.decision == "ALLOW" else ("yellow" if result.decision == "REVIEW" else "red")
    eval_branch = tx_node.add("[bold white]Round-1 Assessment[/bold white]")
    eval_branch.add(f"[bold {decision_color}]{result.decision}[/bold {decision_color}]")

    console.print(root_tree)
    console.print()


def render_history_table(history: List[TransactionRecord]) -> None:
    """Render running summary table of session transactions."""
    table = Table(
        title="[bold white]WARDEN RUNNING TRANSACTION SUMMARY[/bold white]",
        box=ROUNDED,
        header_style="bold cyan",
        show_lines=True,
    )

    table.add_column("TIME", style="dim", width=10)
    table.add_column("AGENT", style="bold white", width=18)
    table.add_column("TRANSACTION", style="cyan", width=14)
    table.add_column("DRIFT", justify="right", width=10)
    table.add_column("VISUAL", justify="center", width=10)
    table.add_column("BLAST RADIUS", justify="center", style="dim", width=14)
    table.add_column("DECISION", justify="center", width=12)

    if not history:
        table.add_row("-", "-", "No transactions recorded", "-", "-", "N/A", "-")
    else:
        for rec in history:
            dec = rec.decision.upper()
            if dec in {"ALLOW", "CLEAR"}:
                dec_style = "[bold green]ALLOW[/bold green]"
            elif dec == "REVIEW":
                dec_style = "[bold yellow]REVIEW[/bold yellow]"
            else:
                dec_style = "[bold red]ALERT[/bold red]"

            v_stat = rec.visual_status
            if v_stat == "ALERT":
                v_styled = "[bold red]ALERT[/bold red]"
            elif v_stat == "REVIEW":
                v_styled = "[bold yellow]REVIEW[/bold yellow]"
            elif v_stat == "CLEAN":
                v_styled = "[green]CLEAN[/green]"
            else:
                v_styled = "[dim]N/A[/dim]"

            table.add_row(
                rec.time_str,
                rec.agent_id,
                rec.transaction_id,
                rec.drift_score,
                v_styled,
                rec.blast_radius,
                dec_style,
            )

    console.print(table)


def render_status_dashboard(
    metrics: SessionMetrics,
    health: Dict[str, Tuple[bool, str]],
) -> None:
    """Render comprehensive system and layer status dashboard."""
    console.print(Panel("[bold cyan]WARDEN OPERATIONAL STATUS DASHBOARD[/bold cyan]", box=DOUBLE_EDGE))

    # Layer Health Table
    layer_table = Table(box=ROUNDED, title="[bold white]Governance Layers & Models[/bold white]", header_style="bold blue")
    layer_table.add_column("Component", width=38)
    layer_table.add_column("Status", width=14, justify="center")
    layer_table.add_column("Details", style="dim")

    for name, (is_ok, details) in health.items():
        status_str = "[bold green]ONLINE[/bold green]" if is_ok else "[bold red]OFFLINE[/bold red]"
        layer_table.add_column
        layer_table.add_row(name, status_str, details)

    console.print(layer_table)
    console.print()

    # Session Metrics Table
    metrics_table = Table(box=ROUNDED, title="[bold white]Runtime Telemetry & Performance[/bold white]", header_style="bold green")
    metrics_table.add_column("Metric", style="bold white", width=30)
    metrics_table.add_column("Value", justify="right", style="cyan", width=20)

    metrics_table.add_row("Uptime", f"{metrics.uptime_seconds:.1f} s")
    metrics_table.add_row("Total Actions Analyzed", str(metrics.total_actions))
    metrics_table.add_row("Actions Allowed (Clear)", f"[green]{metrics.allow_count}[/green]")
    metrics_table.add_row("Actions Flagged for Review", f"[yellow]{metrics.review_count}[/yellow]")
    metrics_table.add_row("Security Alerts / Denials", f"[red]{metrics.alert_count}[/red]")
    metrics_table.add_row("Visual Anomalies Detected", str(metrics.visual_anomaly_count))
    metrics_table.add_row("Semantic Drift Incidents", str(metrics.drift_count))
    metrics_table.add_row("Average End-to-End Latency", f"{metrics.average_latency_ms:.2f} ms")
    metrics_table.add_row("P95 Latency", f"{metrics.p95_latency_ms:.2f} ms")

    console.print(metrics_table)
    console.print()
