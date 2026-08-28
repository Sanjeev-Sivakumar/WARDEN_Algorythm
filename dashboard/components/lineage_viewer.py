"""Causal Lineage DAG Explorer component for WARDEN SOC Dashboard (White & Black Theme)."""

from typing import Any, List, Optional
import streamlit as st
from app.models.provenance import LineageNode


def render_lineage_viewer(pipeline: Any, selected_tx_id: Optional[str] = None) -> None:
    """Render the Pillar 4 causal DAG lineage explorer from InMemoryLineageGraph."""
    st.markdown("<div class='section-title'>PILLAR 4: CAUSAL LINEAGE DIRECTED ACYCLIC GRAPH (DAG)</div>", unsafe_allow_html=True)

    store = getattr(pipeline, "session_store", None)
    if store is None:
        from app.services.session_store import WardenSessionStore
        store = WardenSessionStore.get_instance()

    history = store.get_history()
    if not history:
        st.markdown(
            """
            <div class="threat-card" style="text-align: center; padding: 32px 20px;">
                <div style="font-size: 14px; font-weight: 900; color: #000000;">LINEAGE DAG STANDBY</div>
                <div style="color: #475569; font-size: 12px; margin-top: 6px; font-weight: 600;">
                    No transaction lineage recorded in current session. Execute an attack scenario to reconstruct the causal execution DAG.
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        return

    tx_ids = [rec.transaction_id for rec in reversed(history)]
    default_idx = tx_ids.index(selected_tx_id) if selected_tx_id in tx_ids else 0

    chosen_tx = st.selectbox(
        "Select Transaction for Causal Graph Reconstruction:",
        options=tx_ids,
        index=default_idx,
    )

    if not chosen_tx:
        return

    lineage_graph = getattr(pipeline, "lineage_graph", None)
    if lineage_graph is not None:
        nodes = lineage_graph.get_transaction_lineage(chosen_tx)
    else:
        prov_service = getattr(pipeline, "provenance_service", None)
        if prov_service:
            graph_res = prov_service.get_transaction_lineage(chosen_tx)
            nodes = getattr(graph_res, "nodes", [])
        else:
            nodes = []

    if not nodes:
        st.warning(f"No DAG lineage nodes found for transaction {chosen_tx}.")
        return

    st.markdown(
        f"<div style='font-size: 12px; color: #000000; margin-bottom: 10px; font-weight: bold;'>Causal Execution Chain for <span style='color:#000000; font-weight:900;'>{chosen_tx}</span> (<span style='color:#000000; font-weight:900;'>{len(nodes)}</span> DAG nodes tracked):</div>",
        unsafe_allow_html=True,
    )

    for idx, node in enumerate(nodes):
        ntype = node.node_type.value if hasattr(node.node_type, "value") else str(node.node_type)
        desc = node.metadata.get("description") or node.metadata.get("action_type") or "Lineage Step"
        parents = ", ".join(node.parent_node_ids) if node.parent_node_ids else "Root Node (Ingress)"

        badge_color = "#0284c7" if "ACTION" in ntype else ("#ca8a04" if "CHECK" in ntype else ("#16a34a" if "OBSERVATION" in ntype else "#7c3aed"))

        st.markdown(
            f"""
            <div style="background: #ffffff; border: 1.5px solid #000000; border-left: 6px solid {badge_color}; border-radius: 6px; padding: 12px 16px; margin-bottom: 8px; display: flex; justify-content: space-between; align-items: center;">
                <div>
                    <span style="font-size: 10px; font-weight: 900; color: {badge_color}; text-transform: uppercase; font-family: monospace;">[{ntype}]</span>
                    <span style="font-family: monospace; font-size: 12px; color: #000000; font-weight: 900; margin-left: 8px;">{node.node_id}</span>
                    <div style="font-size: 13px; color: #000000; font-weight: 700; margin-top: 3px;">{desc}</div>
                    <div style="font-size: 11px; color: #475569; margin-top: 2px;">Agent: <span style="color:#000000; font-weight:bold;">{node.agent_id}</span> | Intent: <span style="color:#000000; font-weight:bold;">{node.intent_id or 'Inherited'}</span></div>
                </div>
                <div style="text-align: right; font-size: 11px; color: #000000; font-family: monospace; font-weight: 700;">
                    Parent: <span style="color:#475569;">{parents}</span>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
