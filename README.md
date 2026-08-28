# WARDEN — Runtime Governance Layer for Autonomous Financial Agents

**WARDEN** is an enterprise-grade runtime security and governance platform specifically engineered to sit between autonomous AI financial agents and sensitive execution tools (e.g. trading APIs, treasury operations, smart contracts, wire transfer mechanisms, database modifications).

WARDEN inspects, audits, verifies, and arbitrates agent actions in real-time, preventing unauthorized financial transactions, prompt injection hijacking, tool-use hallucination, and adversarial manipulation.

---

## Current Status: Core 10-Pillar Runtime Pipeline (COMPLETE & VERIFIED)

All 10 Core Security Pillars and the Central Orchestration Pipeline are fully implemented, integrated, and verified with **255 / 255 tests passing (100%)**.

---

## Complete 10-Pillar Architecture

WARDEN executes an end-to-end multi-layer evaluation pipeline:

| Pillar | Component | Status | Key Technology / Method | Description |
| :--- | :--- | :--- | :--- | :--- |
| **Pillar 1** | **Identity & Authority Gate** | **COMPLETE** | Deterministic RBAC / Agent Registry | Deny-by-default agent authentication and tool permission enforcement. |
| **Pillar 2** | **Intent DNA** | **COMPLETE** | Versioned Immutable Declarations | Structured behavioral baseline and authorized operation boundaries. |
| **Pillar 3** | **Tool Interception** | **COMPLETE** | Canonical Parameter Sanitization | Intercepts agent function invocations and extracts execution context. |
| **Pillar 4** | **Provenance & Causal Lineage** | **COMPLETE** | W3C PROV-DM DAG / NetworkX | End-to-end causal lineage graph with strict cycle detection. |
| **Pillar 4 (Ext)** | **Visual Provenance Firewall** | **COMPLETE** | TrOCR, Differential OCR, ELA, pHash | Forensic image analysis detecting document tampering and hidden prompt injection. |
| **Pillar 5** | **Semantic Intent Drift** | **COMPLETE** | Sentence-Transformers Cosine Similarity | Dense embedding comparison between action semantics and active Intent DNA. |
| **Pillar 6** | **Behavioral Monitoring** | **COMPLETE** | PyTorch Deep Autoencoder (MSE Loss) | Temporal behavior modeling detecting anomalous action patterns. |
| **Pillar 7** | **Contextual LLM Judge** | **COMPLETE** | LLM Multi-Signal Reasoning | Contextual reasoning with strict anti-prompt-injection boundaries. |
| **Pillar 8** | **Policy Engine** | **COMPLETE** | Deterministic Rego Engine | Deterministic policy enforcement with hard deny precedence. |
| **Pillar 9** | **Shadow Ledger** | **COMPLETE** | Isolated In-Memory Simulation Engine | Pre-execution state simulation with zero real-world side effects. |
| **Pillar 10** | **Risk Fusion Engine** | **COMPLETE** | Multi-Signal Mathematical Fusion | Weighted evidence scoring, impact severity classification, and final verdict. |

---

## Pipeline Execution Flow

```
                                  PROPOSED AGENT ACTION
                                            │
                                            ▼
                       ┌────────────────────────────────────────┐
                       │  Pillar 1: Identity & Authority Gate   │ ──► Authorized / Denied
                       └────────────────────┬───────────────────┘
                                            │
                                            ▼
                       ┌────────────────────────────────────────┐
                       │  Pillar 2: Intent DNA                  │ ──► Active Baseline Intent
                       └────────────────────┬───────────────────┘
                                            │
                                            ▼
                       ┌────────────────────────────────────────┐
                       │  Pillar 3: Tool Interceptor            │ ──► Canonical Payload
                       └────────────────────┬───────────────────┘
                                            │
                                            ▼
                       ┌────────────────────────────────────────┐
                       │  Pillar 4: Provenance & Visual Firewall│ ──► DAG Node & Visual Forensics
                       └────────────────────┬───────────────────┘
                                            │
                                            ▼
                       ┌────────────────────────────────────────┐
                       │  Pillar 5: Semantic Intent Drift       │ ──► Cosine Similarity (MATCH/DRIFT)
                       └────────────────────┬───────────────────┘
                                            │
                                            ▼
                       ┌────────────────────────────────────────┐
                       │  Pillar 6: Behavioral Autoencoder      │ ──► Reconstruction MSE Loss
                       └────────────────────┬───────────────────┘
                                            │
                                            ▼
                       ┌────────────────────────────────────────┐
                       │  Pillar 7: Contextual LLM Judge        │ ──► Advisory Synthesis
                       └────────────────────┬───────────────────┘
                                            │
                                            ▼
                       ┌────────────────────────────────────────┐
                       │  Pillar 8: Deterministic Policy Engine │ ──► Hard Constraints & Rules
                       └────────────────────┬───────────────────┘
                                            │
                                            ▼
                       ┌────────────────────────────────────────┐
                       │  Pillar 9: Shadow Ledger Simulation    │ ──► State Delta & Privilege Check
                       └────────────────────┬───────────────────┘
                                            │
                                            ▼
                       ┌────────────────────────────────────────┐
                       │  Pillar 10: Risk Fusion Engine         │ ──► Mathematical Normalization,
                       │  (Final Analytical & Governance Layer) │     Impact Assessment, Final Verdict
                       └────────────────────┬───────────────────┘
                                            │
                                            ▼
                                  FINAL WARDEN DECISION
                                (ALLOW / REVIEW / BLOCK)
```

---

## Quickstart & Commands

### 1. Prerequisites
- Python 3.11 or higher
- pip

### 2. Install Dependencies
```bash
pip install -r requirements.txt
```

### 3. Run the Complete Test Suite (255 tests)
```bash
pytest -v
```

### 4. Run Demonstration Scripts
```bash
# Shadow Ledger Pre-Execution Simulation (Pillar 9)
python scripts/demo_shadow_ledger.py

# Multi-Signal Risk Fusion (Pillar 10)
python scripts/demo_risk_fusion.py

# Complete 10-Pillar Master End-to-End Governance Demo
python scripts/demo_end_to_end.py
```

### 5. Launch Interfaces
```bash
# Start Judge Web Dashboard
streamlit run dashboard/app.py

# Launch CLI Security Console
python scripts/warden_cli.py demo --scenario all

# Start FastAPI Runtime Service
python -m app.main
```

---

## Key API Endpoints

| Endpoint | Method | Description |
|---|---|---|
| `/warden/evaluate` | POST | Complete 10-pillar pipeline evaluation |
| `/warden/metrics` | GET | Operational runtime metrics and latency breakdown |
| `/shadow-ledger/simulate` | POST | Pillar 9 dry-run simulation |
| `/shadow-ledger/state` | GET | Baseline ledger state inspection |
| `/risk-fusion/evaluate` | POST | Pillar 10 risk fusion scoring |
| `/risk-fusion/config` | GET | Active weights and decision thresholds |
| `/policy/evaluate` | POST | Pillar 8 deterministic Rego evaluation |
| `/judge/evaluate` | POST | Pillar 7 contextual LLM analysis |
| `/behavior/evaluate` | POST | Pillar 6 autoencoder reconstruction analysis |
| `/intent-drift/analyze` | POST | Pillar 5 dense semantic drift analysis |
| `/visual/analyze` | POST | Pillar 4 visual document forensics |
| `/provenance/lineage/{tx_id}` | GET | Pillar 4 causal DAG graph |
| `/intent/active/{agent_id}` | GET | Pillar 2 active Intent DNA |
| `/identity/authorize` | POST | Pillar 1 agent authorization |
| `/health` | GET | Overall system and layer health |

---

## Security Invariants

1. **Hard Security Precedence:** Hard constraint failures (`identity.authorized == false`, `policy.decision == "BLOCK"`, prohibited tools) immediately produce `BLOCK` with zero exceptions.
2. **Zero Real Side Effects in Simulation:** Pillar 9 strictly clones in-memory state; actual system balances and databases remain unchanged.
3. **No Synthetic Mocking:** All signals originate from real deterministic evaluators, neural encoders, and vision models.
4. **Advisory LLM Separation:** Contextual LLM reasoning (Pillar 7) is strictly advisory and cannot override deterministic policies (Pillar 8).
5. **Anti-Prompt-Injection Boundary:** All tool inputs and document OCR texts are treated as untrusted and encapsulated in strict delimiter boundaries.
6. **Immutable Provenance:** Causal DAG nodes and Intent DNA versions are strictly immutable and append-only.
