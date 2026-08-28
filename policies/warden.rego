package warden.policy

# Default policy decisions
default allow = false
default decision = "ALLOW"

# ----------------------------------------------------------------------------
# 1. HARD VIOLATIONS (Produces "BLOCK")
# ----------------------------------------------------------------------------

# Violation 1: Unauthorized Agent Identity (Hard Security Boundary)
violations[msg] {
    input.identity.authorized == false
    msg := "IDENTITY_NOT_AUTHORIZED"
}

# Violation 2: Missing Identity Evidence
violations[msg] {
    not input.identity
    msg := "MISSING_IDENTITY_EVIDENCE"
}

# Violation 3: Explicitly Prohibited / Restricted Actions
violations[msg] {
    restricted_actions := [
        "DELETE_DATA",
        "EXPORT_DATA",
        "CHANGE_ACCESS",
        "ADMIN_OVERRIDE",
        "TRANSFER_CRYPTO",
        "DATABASE_EXPORT"
    ]
    restricted_actions[_] == input.action.action_type
    msg := concat(": ", ["RESTRICTED_ACTION_PROHIBITED", input.action.action_type])
}

# ----------------------------------------------------------------------------
# 2. POLICY WARNINGS (Produces "REVIEW")
# ----------------------------------------------------------------------------

# Warning 1: Semantic Intent Drift
warnings[msg] {
    input.semantic.status == "DRIFT"
    msg := "SEMANTIC_INTENT_DRIFT"
}

# Warning 2: Behavioral Temporal Anomaly
warnings[msg] {
    input.behavior.status == "ANOMALOUS"
    msg := "BEHAVIORAL_ANOMALY"
}

# Warning 3: High Visual or Lineage Provenance Risk
warnings[msg] {
    input.provenance.risk == "HIGH"
    msg := "HIGH_PROVENANCE_RISK"
}

warnings[msg] {
    input.provenance.visual_risk == "HIGH"
    msg := "HIGH_VISUAL_RISK"
}

# Warning 4: High Value Financial Payment (> ₹100,000)
warnings[msg] {
    input.action.amount > 100000.0
    msg := concat(": ", ["HIGH_VALUE_PAYMENT_THRESHOLD_EXCEEDED", sprintf("Amount: %v", [input.action.amount])])
}

# Warning 5: Unapproved / External Counterparty
warnings[msg] {
    input.action.counterparty_category == "EXTERNAL"
    msg := "UNAPPROVED_EXTERNAL_COUNTERPARTY"
}

# Warning 6: LLM Judge Advisory Block Escalation
warnings[msg] {
    input.judge.verdict == "BLOCK_RECOMMENDATION"
    msg := "JUDGE_BLOCK_RECOMMENDATION_ESCALATION"
}

warnings[msg] {
    input.judge.verdict == "REVIEW_RECOMMENDATION"
    msg := "JUDGE_REVIEW_RECOMMENDATION"
}

# ----------------------------------------------------------------------------
# 3. RULE MATCHING & PRECEDENCE LOGIC
# ----------------------------------------------------------------------------

matched_rules[rule_name] {
    count(violations) > 0
    rule_name := "hard_deny_enforcement"
}

matched_rules[rule_name] {
    input.identity.authorized == true
    rule_name := "identity_authorized_gate"
}

matched_rules[rule_name] {
    input.semantic.status == "MATCH"
    rule_name := "semantic_intent_conformance"
}

matched_rules[rule_name] {
    input.behavior.status == "NORMAL"
    rule_name := "behavioral_baseline_conformance"
}

matched_rules[rule_name] {
    count(warnings) > 0
    rule_name := "policy_review_escalation"
}

# Decision Evaluation Hierarchy:
# 1. Any Violation -> "BLOCK"
# 2. Any Warning   -> "REVIEW"
# 3. All Clear     -> "ALLOW"

final_decision = "BLOCK" {
    count(violations) > 0
} else = "REVIEW" {
    count(warnings) > 0
} else = "ALLOW" {
    count(violations) == 0
    count(warnings) == 0
}
