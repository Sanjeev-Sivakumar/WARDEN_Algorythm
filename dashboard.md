# WARDEN — Executive SOC Dashboard & Document Intelligence Architecture

```
                 USER UPLOADS INVOICE / DOCUMENT
                 (PDF • PNG • JPG • JPEG • TXT)
                               │
                               ▼
               AUTOMATIC DOCUMENT INTELLIGENCE
            - OCR Text Extraction (TrOCR / Engine)
            - Invoice Number Detection (INV-1001)
            - Supplier / Counterparty (ABC_SUPPLIERS)
            - Amount Parsing (INR 5,000.00)
            - Recommended Action (CREATE_PAYMENT)
            - Agent Authority & Intent DNA Binding
                               │
                               ▼
                EVIDENCE INGRESS STORAGE LAYER
              (data/evidence/original/{tx_id}/)
                               │
                               ▼
               CENTRAL WARDEN RUNTIME PIPELINE
    (Identity → Intent → Tool → Provenance → Vision → 
     Drift → Behavior → Judge → Policy → Shadow → Fusion)
                               │
                               ▼
                   UNIFIED WARDEN DECISION
                               │
         ┌─────────────────────┴─────────────────────┐
         ▼                                           ▼
WardenSessionStore                          Evidence Store
(Live Telemetry & Metrics)           (data/evidence/derived/{tx_id}/)
         │                                           │
         └─────────────────────┬─────────────────────┘
                               ▼
                WARDEN ENTERPRISE SOC DASHBOARD
               (streamlit run dashboard/app.py)
```

---

## 1. Executive Modern UI Design System

- **Clean Typography**: Inter & JetBrains Mono for razor-sharp visual clarity.
- **Color Harmony**: Soft canvas (`#f8fafc`), pure white cards (`#ffffff`), deep obsidian typography (`#0f172a`), refined slate secondary copy (`#475569`), and subtle elevation shadows (`0 4px 16px -2px rgba(0,0,0,0.05)`).
- **Executive Badges**: Rounded pill tags with high-contrast text:
  - `[ALLOW / PASS]`: Emerald Green `#15803d` on `#f0fdf4`
  - `[REVIEW REQUIRED]`: Amber `#b45309` on `#fffbeb`
  - `[BLOCKED / INTERCEPTED]`: Crimson `#b91c1c` on `#fef2f2`
- **Zero Childish Emojis**: Pure professional SOC aesthetic.

---

## 2. Automatic Document Intelligence & Auto-Extraction

When any document is uploaded or selected, WARDEN executes instant document parsing via `EvidenceStore.parse_invoice_fields`:

| Field | Auto-Extracted Output | Example Value |
|---|---|---|
| **Invoice Number** | Detects invoice identifiers | `INV-1001` or `INV-SUSPICIOUS-909` |
| **Supplier / Counterparty** | Extracts vendor/supplier name | `ABC_SUPPLIERS` or `STANDARD_CORP` |
| **Transaction Amount** | Regex extraction of INR/currency figures | `5000.00` |
| **Proposed Action** | Categorizes intent to operation | `CREATE_PAYMENT` |
| **Acting Agent Identity** | Recommends RBAC persona | `PROCUREMENT-001` |
| **Active Intent DNA** | Recommends mission contract | `INTENT-001: Process Approved Supplier Invoices` |
| **Action Summary** | Generates human-readable intent description | `Invoice INV-1001 payment of INR 5,000.00 to ABC_SUPPLIERS` |

All extracted parameters are automatically pre-filled into the form controls and highlighted in the **`[AUTO-EXTRACTED DOCUMENT INTELLIGENCE]`** banner!

---

## 3. Side-by-Side Forensic Evidence Inspector

- **Left Panel**: Original ingested document rendering + file metadata + SHA-256 fingerprint + storage path.
- **Right Panel**: TrOCR text extraction readout + CLAHE enhanced differential OCR + hidden prompt injection check + Error Level Analysis (ELA) + 64-bit perceptual hash (pHash) verification.

---

## 4. Launch Commands

```bash
# 1. Launch the Streamlit Enterprise SOC Dashboard
streamlit run dashboard/app.py

# 2. Launch the Interactive Terminal CLI (Companion Shell)
python -m warden.cli shell
```

---

## 5. Automated Test Verification Results

- **Full Repository Test Suite (`pytest`)**: **407 / 407 PASSED (100%)**
- **Dashboard & Plotly 3D Tests (`tests/test_dashboard.py`)**: **28 / 28 PASSED**
- **Evidence Store Tests (`tests/test_evidence_store.py`)**: **3 / 3 PASSED**
- **Interactive Security CLI (`tests/test_cli_shell.py`)**: **106 / 106 PASSED**
