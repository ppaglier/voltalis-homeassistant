import pytest

from custom_components.voltalis.lib.application.load_shedding.handlers.capture_load_shedding_handler import (
    CaptureLoadSheddingHandler,
)
from custom_components.voltalis.lib.infrastructure.providers.voltalis_provider_stub import VoltalisProviderStub


@pytest.mark.unit
async def test_capture_does_not_stop_the_load_shedding() -> None:
    """The data is captured, and the load shedding goes on."""

    voltalis_provider = VoltalisProviderStub()

    await CaptureLoadSheddingHandler(voltalis_provider=voltalis_provider).handle()

    assert voltalis_provider._capture_load_shedding_count == 1
    assert voltalis_provider._stop_modulation_count == 0
