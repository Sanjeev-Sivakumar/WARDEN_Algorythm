"""Executive Pure White & Black High-Contrast Theme for WARDEN Enterprise Security Console."""

SOC_CSS = """
<style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800;900&family=JetBrains+Mono:wght@400;500;600;700;800&display=swap');

    /* Global Root Variables for Pure White & Black Theme */
    :root {
        --text-color: #000000 !important;
        --background-color: #ffffff !important;
        --secondary-background-color: #f8fafc !important;
        --primary-color: #000000 !important;
        --border-color: #000000 !important;
    }

    /* Force all app surfaces to pure white background and pure black text */
    html, body, .stApp, .block-container, [data-testid="stAppViewContainer"], [data-testid="stHeader"] {
        background-color: #ffffff !important;
        color: #000000 !important;
        font-family: 'Inter', -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif !important;
    }

    p, span, div, label, h1, h2, h3, h4, h5, h6, input, textarea, select, li, a, td, th {
        color: #000000 !important;
    }

    /* Selection colors */
    ::selection {
        background: #000000 !important;
        color: #ffffff !important;
    }

    /* Container layout */
    .block-container {
        padding-top: 1.0rem !important;
        padding-bottom: 2.5rem !important;
        max-width: 1560px !important;
        background-color: #ffffff !important;
    }

    /* Sidebar Styling */
    section[data-testid="stSidebar"] {
        background-color: #f8fafc !important;
        border-right: 2px solid #000000 !important;
    }
    section[data-testid="stSidebar"] * {
        color: #000000 !important;
    }

    /* Section Titles */
    .section-title {
        font-size: 13px;
        font-weight: 900;
        color: #000000 !important;
        text-transform: uppercase;
        letter-spacing: 0.8px;
        margin-bottom: 12px;
        display: flex;
        align-items: center;
        gap: 8px;
    }
    .section-title::before {
        content: "";
        display: inline-block;
        width: 4px;
        height: 14px;
        background: #000000;
        border-radius: 2px;
    }

    /* Top Header Banner */
    .warden-header {
        background: #ffffff;
        border: 2px solid #000000;
        border-radius: 10px;
        padding: 18px 24px;
        margin-bottom: 12px;
        box-shadow: 0 2px 10px rgba(0, 0, 0, 0.08);
        position: relative;
    }
    .warden-title {
        font-size: 26px;
        font-weight: 900;
        letter-spacing: -0.5px;
        color: #000000 !important;
        margin: 0;
        display: flex;
        align-items: center;
        gap: 14px;
    }
    .warden-subtitle {
        font-size: 13px;
        color: #000000 !important;
        font-weight: 700;
        margin-top: 4px;
        letter-spacing: 0.2px;
    }

    /* Live Security Status Strip */
    .status-strip {
        background: #ffffff;
        border: 2px solid #000000;
        border-radius: 8px;
        padding: 10px 18px;
        margin-bottom: 14px;
        display: flex;
        justify-content: space-between;
        align-items: center;
        flex-wrap: wrap;
        gap: 14px;
        font-family: 'JetBrains Mono', monospace;
        font-size: 11px;
        box-shadow: 0 2px 6px rgba(0, 0, 0, 0.05);
    }
    .status-strip-item {
        display: flex;
        align-items: center;
        gap: 8px;
        color: #000000;
        font-weight: 700;
    }
    .status-strip-val {
        color: #000000;
        font-weight: 900;
    }
    .pulse-dot {
        width: 8px;
        height: 8px;
        border-radius: 50%;
        background-color: #16a34a;
        box-shadow: 0 0 6px #16a34a;
        display: inline-block;
    }

    /* Status Badges */
    .status-badge-ok {
        background: #f0fdf4 !important;
        color: #15803d !important;
        border: 1.5px solid #16a34a !important;
        padding: 4px 12px;
        border-radius: 9999px;
        font-size: 11px;
        font-weight: 800;
        letter-spacing: 0.3px;
        display: inline-block;
        font-family: 'JetBrains Mono', monospace;
    }
    .status-badge-review {
        background: #fefce8 !important;
        color: #854d0e !important;
        border: 1.5px solid #ca8a04 !important;
        padding: 4px 12px;
        border-radius: 9999px;
        font-size: 11px;
        font-weight: 800;
        letter-spacing: 0.3px;
        display: inline-block;
        font-family: 'JetBrains Mono', monospace;
    }
    .status-badge-alert {
        background: #fef2f2 !important;
        color: #991b1b !important;
        border: 1.5px solid #dc2626 !important;
        padding: 4px 12px;
        border-radius: 9999px;
        font-size: 11px;
        font-weight: 800;
        letter-spacing: 0.3px;
        display: inline-block;
        font-family: 'JetBrains Mono', monospace;
    }
    .status-badge-info {
        background: #f0f9ff !important;
        color: #0369a1 !important;
        border: 1.5px solid #0284c7 !important;
        padding: 4px 12px;
        border-radius: 9999px;
        font-size: 11px;
        font-weight: 800;
        letter-spacing: 0.3px;
        display: inline-block;
        font-family: 'JetBrains Mono', monospace;
    }

    /* KPI Metrics Cards */
    .kpi-card {
        background: #ffffff;
        border: 2px solid #000000;
        border-radius: 8px;
        padding: 16px 18px;
        min-height: 105px;
        position: relative;
        box-shadow: 0 2px 6px rgba(0, 0, 0, 0.04);
        transition: transform 0.15s ease;
    }
    .kpi-card:hover {
        transform: translateY(-2px);
    }
    .kpi-title {
        font-size: 11px;
        font-weight: 800;
        color: #000000 !important;
        text-transform: uppercase;
        letter-spacing: 0.6px;
    }
    .kpi-value {
        font-size: 26px;
        font-weight: 900;
        color: #000000 !important;
        margin: 4px 0 2px 0;
        font-family: 'JetBrains Mono', monospace;
        letter-spacing: -0.5px;
    }
    .kpi-sub {
        font-size: 11px;
        color: #475569 !important;
        font-weight: 700;
        display: flex;
        justify-content: space-between;
        align-items: center;
    }
    .kpi-trend {
        font-size: 10px;
        font-weight: 800;
        font-family: 'JetBrains Mono', monospace;
    }
    .trend-up-green { color: #15803d !important; }
    .trend-up-red { color: #b91c1c !important; }
    .trend-neutral { color: #475569 !important; }

    /* Threat Cards & Hero Containers */
    .threat-card {
        background: #ffffff;
        border: 2px solid #000000;
        border-radius: 8px;
        padding: 18px 20px;
        margin-bottom: 14px;
        box-shadow: 0 2px 8px rgba(0, 0, 0, 0.06);
    }
    .threat-card-allow {
        border-left: 6px solid #16a34a !important;
    }
    .threat-card-review {
        border-left: 6px solid #ca8a04 !important;
    }
    .threat-card-alert {
        border-left: 6px solid #dc2626 !important;
    }

    /* Scorecard Grid */
    .scorecard-item {
        background: #f8fafc;
        border: 1.5px solid #000000;
        border-radius: 6px;
        padding: 8px 10px;
        text-align: center;
    }
    .scorecard-label {
        font-size: 9px;
        font-weight: 800;
        color: #000000 !important;
        text-transform: uppercase;
        letter-spacing: 0.5px;
        margin-bottom: 2px;
    }
    .scorecard-val {
        font-size: 12px;
        font-weight: 900;
        font-family: 'JetBrains Mono', monospace;
    }

    /* Kill-Chain Pipeline Flow */
    .killchain-container {
        display: flex;
        align-items: center;
        justify-content: space-between;
        background: #f8fafc;
        border: 1.5px solid #000000;
        border-radius: 8px;
        padding: 12px 16px;
        margin-top: 10px;
        overflow-x: auto;
        gap: 6px;
    }
    .killchain-node {
        text-align: center;
        min-width: 68px;
    }
    .killchain-icon {
        font-size: 11px;
        font-weight: 900;
        font-family: 'JetBrains Mono', monospace;
        margin-bottom: 2px;
    }
    .killchain-text {
        font-size: 10px;
        color: #000000 !important;
        font-weight: 700;
    }
    .killchain-arrow {
        color: #000000;
        font-weight: 900;
        font-size: 14px;
        user-select: none;
    }

    /* Trading & Analytics Containers */
    .trading-card {
        background: #ffffff;
        border: 2px solid #000000;
        border-radius: 8px;
        padding: 16px 18px;
        margin-bottom: 14px;
    }

    /* Real-Time Event Log */
    .event-log-container {
        background: #ffffff;
        border: 1.5px solid #000000;
        border-radius: 6px;
        padding: 12px 14px;
        max-height: 260px;
        overflow-y: auto;
        font-family: 'JetBrains Mono', monospace;
    }
    .event-row {
        font-size: 11px;
        padding: 6px 0;
        border-bottom: 1px solid #e2e8f0;
        display: flex;
        justify-content: space-between;
        align-items: center;
    }
    .event-row:last-child {
        border-bottom: none;
    }

    /* Segmented Navigation Menu Styling */
    div[data-testid="stRadio"] > div {
        background: #f8fafc !important;
        border: 1.5px solid #000000 !important;
        border-radius: 8px !important;
        padding: 4px !important;
        gap: 6px !important;
    }
    div[data-testid="stRadio"] label {
        background: transparent !important;
        color: #000000 !important;
        border-radius: 6px !important;
        padding: 6px 14px !important;
        font-size: 12px !important;
        font-weight: 800 !important;
        transition: all 0.15s ease !important;
    }
    div[data-testid="stRadio"] label:hover {
        background: #e2e8f0 !important;
    }
    div[data-testid="stRadio"] label[data-checked="true"], div[data-testid="stRadio"] div[role="radiogroup"] > label:has(input:checked) {
        background: #000000 !important;
        color: #ffffff !important;
        border: 1px solid #000000 !important;
    }
    div[data-testid="stRadio"] label[data-checked="true"] *, div[data-testid="stRadio"] div[role="radiogroup"] > label:has(input:checked) * {
        color: #ffffff !important;
    }

    /* Button Styling */
    .stButton > button {
        background: #ffffff !important;
        color: #000000 !important;
        border: 2px solid #000000 !important;
        border-radius: 6px !important;
        font-weight: 800 !important;
        font-size: 12px !important;
        letter-spacing: 0.3px !important;
        padding: 8px 18px !important;
        transition: all 0.15s ease !important;
    }
    .stButton > button:hover {
        background: #000000 !important;
        color: #ffffff !important;
        border-color: #000000 !important;
    }
    .stButton > button:hover * {
        color: #ffffff !important;
    }

    /* Input and Selectbox Styling */
    .stTextInput > div > div > input, .stSelectbox > div > div, .stNumberInput > div > div > input {
        background-color: #ffffff !important;
        color: #000000 !important;
        border: 1.5px solid #000000 !important;
        border-radius: 6px !important;
        font-size: 12px !important;
        font-weight: 600 !important;
    }

    /* Table / DataFrame Styling */
    [data-testid="stDataFrame"] {
        border: 1.5px solid #000000 !important;
        border-radius: 6px !important;
        overflow: hidden !important;
        background: #ffffff !important;
    }

    /* Footer */
    .warden-footer {
        margin-top: 30px;
        border-top: 2px solid #000000;
        padding-top: 16px;
        display: flex;
        justify-content: space-between;
        align-items: center;
        color: #000000;
        font-size: 11px;
        font-weight: 700;
        font-family: 'JetBrains Mono', monospace;
    }
</style>
"""
