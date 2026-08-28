"""Tests for layer interface and contract."""

import pytest
from app.core.exceptions import LayerDisabledError, WardenValidationError
from app.interfaces.layer import BaseLayer, LayerInput
from app.models.events import EventStatus, EventType, WardenEvent, WardenLayer


class SampleTestLayer(BaseLayer):
    """Concrete implementation of BaseLayer for contract testing."""

    def __init__(self, is_enabled: bool = True) -> None:
        super().__init__(
            layer_id="test_mock_layer",
            layer_name="Test Mock Layer",
            layer_level=WardenLayer.LAYER_0_FOUNDATION,
            is_enabled=is_enabled,
        )

    def process(self, input_data: LayerInput) -> WardenEvent:
        self.validate_input(input_data)
        return self.create_event(
            input_data=input_data,
            event_type=EventType.FOUNDATION_HEALTH_CHECK,
            status=EventStatus.SUCCESS,
            payload={"checked": True, "input_keys": list(input_data.data.keys())},
        )


def test_layer_contract_execution():
    """Verify standard synchronous layer execution."""
    layer = SampleTestLayer()
    layer_input = LayerInput(
        transaction_id="tx-contract-1",
        agent_id="agent-007",
        data={"amount": 1000, "recipient": "acc-123"},
        metadata={"source": "api"},
    )

    event = layer.process(layer_input)

    assert isinstance(event, WardenEvent)
    assert event.transaction_id == "tx-contract-1"
    assert event.agent_id == "agent-007"
    assert event.layer == WardenLayer.LAYER_0_FOUNDATION
    assert event.event_type == EventType.FOUNDATION_HEALTH_CHECK
    assert event.status == EventStatus.SUCCESS
    assert event.payload["checked"] is True
    assert event.payload["input_keys"] == ["amount", "recipient"]
    assert event.metadata["layer_id"] == "test_mock_layer"
    assert event.metadata["source"] == "api"


@pytest.mark.asyncio
async def test_layer_async_execution():
    """Verify asynchronous layer execution."""
    layer = SampleTestLayer()
    layer_input = LayerInput(
        transaction_id="tx-async-1",
        agent_id="agent-008",
        data={"action": "TRANSFER"},
    )

    event = await layer.process_async(layer_input)

    assert isinstance(event, WardenEvent)
    assert event.transaction_id == "tx-async-1"
    assert event.status == EventStatus.SUCCESS


def test_disabled_layer_raises_error():
    """Verify attempting to process with a disabled layer raises LayerDisabledError."""
    layer = SampleTestLayer(is_enabled=False)
    layer_input = LayerInput(
        transaction_id="tx-disabled",
        agent_id="agent-009",
    )

    with pytest.raises(LayerDisabledError) as exc_info:
        layer.process(layer_input)

    assert "is currently disabled" in str(exc_info.value)
    assert exc_info.value.layer_name == "Test Mock Layer"


def test_invalid_input_validation():
    """Verify invalid input data raises WardenValidationError."""
    layer = SampleTestLayer()

    # Empty transaction ID in LayerInput
    with pytest.raises(Exception):
        LayerInput(transaction_id="", agent_id="agent-1")

    # Empty agent ID in LayerInput
    with pytest.raises(Exception):
        LayerInput(transaction_id="tx-1", agent_id="")


def test_abstract_base_class_enforcement():
    """Verify that BaseLayer cannot be instantiated directly without implementing process()."""
    class IncompleteLayer(BaseLayer):
        pass

    with pytest.raises(TypeError):
        IncompleteLayer(
            layer_id="incomplete",
            layer_name="Incomplete Layer",
            layer_level=WardenLayer.LAYER_0_FOUNDATION,
        )
