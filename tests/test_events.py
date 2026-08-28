"""Tests for common WARDEN security event model."""

from datetime import datetime, timezone
import json
import uuid
import pytest
from pydantic import ValidationError
from app.models.events import (
    EventStatus,
    EventType,
    WardenEvent,
    WardenLayer,
)


def test_valid_event_creation():
    """Verify standard creation of a WardenEvent with automatic fields."""
    event = WardenEvent(
        transaction_id="tx-1001",
        agent_id="agent-alpha",
        layer=WardenLayer.LAYER_0_FOUNDATION,
        event_type=EventType.FOUNDATION_STARTUP,
        status=EventStatus.SUCCESS,
        payload={"message": "System online"},
        metadata={"host": "worker-1"},
    )

    assert event.transaction_id == "tx-1001"
    assert event.agent_id == "agent-alpha"
    assert event.layer == WardenLayer.LAYER_0_FOUNDATION
    assert event.event_type == EventType.FOUNDATION_STARTUP
    assert event.status == EventStatus.SUCCESS
    assert event.payload == {"message": "System online"}
    assert event.metadata == {"host": "worker-1"}
    assert isinstance(event.timestamp, datetime)
    # Check valid UUID
    uuid_obj = uuid.UUID(event.event_id)
    assert str(uuid_obj) == event.event_id


def test_event_factory_helper():
    """Verify WardenEvent.create factory constructor."""
    event = WardenEvent.create(
        transaction_id="tx-2002",
        agent_id="agent-beta",
        layer=WardenLayer.LAYER_1_IDENTITY,
        event_type=EventType.IDENTITY_CHECK,
        status=EventStatus.SUCCESS,
        payload={"authorized": True},
        metadata={"caller": "api_gateway"},
    )

    assert event.transaction_id == "tx-2002"
    assert event.agent_id == "agent-beta"
    assert event.layer == WardenLayer.LAYER_1_IDENTITY
    assert event.event_type == EventType.IDENTITY_CHECK
    assert event.status == EventStatus.SUCCESS
    assert event.payload == {"authorized": True}
    assert event.metadata == {"caller": "api_gateway"}


def test_event_serialization():
    """Verify model serialization to dictionary and JSON."""
    event = WardenEvent.create(
        transaction_id="tx-3003",
        agent_id="agent-gamma",
        layer=WardenLayer.LAYER_8_POLICY_ENGINE,
        event_type=EventType.POLICY_EVALUATION,
        status=EventStatus.FLAGGED,
        payload={"policy_id": "POL-99", "violation": "Amount exceeds threshold"},
    )

    data_dict = event.model_dump()
    assert data_dict["transaction_id"] == "tx-3003"
    assert data_dict["agent_id"] == "agent-gamma"
    assert data_dict["layer"] == "layer_8_policy_engine"
    assert data_dict["event_type"] == "POLICY_EVALUATION"
    assert data_dict["status"] == "FLAGGED"

    json_str = event.model_dump_json()
    parsed_json = json.loads(json_str)
    assert parsed_json["transaction_id"] == "tx-3003"
    assert "timestamp" in parsed_json


def test_missing_required_fields():
    """Verify validation error when required fields are missing."""
    with pytest.raises(ValidationError):
        # Missing transaction_id and agent_id
        WardenEvent(
            layer=WardenLayer.LAYER_0_FOUNDATION,
            event_type=EventType.FOUNDATION_STARTUP,
        )


def test_empty_string_validation():
    """Verify validation error on empty transaction_id or agent_id."""
    with pytest.raises(ValidationError):
        WardenEvent(
            transaction_id="",
            agent_id="agent-1",
            layer=WardenLayer.LAYER_0_FOUNDATION,
            event_type=EventType.FOUNDATION_STARTUP,
        )

    with pytest.raises(ValidationError):
        WardenEvent(
            transaction_id="tx-1",
            agent_id="",
            layer=WardenLayer.LAYER_0_FOUNDATION,
            event_type=EventType.FOUNDATION_STARTUP,
        )


def test_all_layer_enum_values():
    """Verify that all layer enum representations are defined."""
    expected_layers = [
        "layer_0_foundation",
        "layer_1_identity",
        "layer_2_intent_dna",
        "layer_3_provenance",
        "layer_4_visual_firewall",
        "layer_5_intent_drift",
        "layer_6_behavior_anomaly",
        "layer_7_llm_judge",
        "layer_8_policy_engine",
        "layer_9_shadow_ledger",
        "layer_10_risk_fusion",
        "layer_11_flight_recorder",
        "layer_12_rich_cli",
        "layer_13_aws_deployment",
        "layer_14_integration",
    ]
    actual_layers = [layer.value for layer in WardenLayer]
    assert sorted(actual_layers) == sorted(expected_layers)


def test_all_event_types():
    """Verify standard event types exist in EventType enum."""
    required_types = [
        "IDENTITY_CHECK",
        "INTENT_PARSED",
        "PROVENANCE_RECORDED",
        "VISUAL_ANALYSIS",
        "BEHAVIOR_ANALYSIS",
        "INTENT_DRIFT",
        "LLM_JUDGEMENT",
        "POLICY_EVALUATION",
        "RISK_DECISION",
        "FLIGHT_RECORD",
    ]
    for event_type_name in required_types:
        assert hasattr(EventType, event_type_name)


def test_custom_layer_and_event_type_string_support():
    """Verify that custom layer string names and custom event types are supported for extensibility."""
    event = WardenEvent.create(
        transaction_id="tx-custom",
        agent_id="agent-custom",
        layer="custom_layer_x",
        event_type="CUSTOM_INSPECTION",
        status=EventStatus.SUCCESS,
    )
    assert event.layer == "custom_layer_x"
    assert event.event_type == "CUSTOM_INSPECTION"
