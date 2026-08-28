"""WARDEN CLI Security Console module — 10-Pillar edition."""

from app.cli.commands import app, get_pipeline, get_engine
from app.cli.console import (
    console as legacy_console,
    print_banner,
    print_startup_sequence,
    render_causal_lineage_tree,
    render_clean_transaction,
    render_history_table as legacy_render_history_table,
    render_status_dashboard as legacy_render_status_dashboard,
    render_suspicious_transaction,
    stream_event,
)
from app.cli.renderer import (
    console,
    render_banner,
    render_startup_sequence,
    render_pipeline_event,
    render_allow_decision,
    render_review_decision,
    render_block_decision,
    render_causal_lineage,
    render_risk_panel,
    render_metrics_panel,
    render_history_table,
    render_status_dashboard,
)

__all__ = [
    # Typer app
    "app",
    "get_pipeline",
    "get_engine",
    # 10-pillar renderer
    "console",
    "render_banner",
    "render_startup_sequence",
    "render_pipeline_event",
    "render_allow_decision",
    "render_review_decision",
    "render_block_decision",
    "render_causal_lineage",
    "render_risk_panel",
    "render_metrics_panel",
    "render_history_table",
    "render_status_dashboard",
    # Legacy Round-1 compatibility
    "legacy_console",
    "print_banner",
    "print_startup_sequence",
    "render_clean_transaction",
    "render_suspicious_transaction",
    "render_causal_lineage_tree",
    "legacy_render_history_table",
    "legacy_render_status_dashboard",
    "stream_event",
]
