from datetime import UTC, datetime, timedelta

import pytest

from custom_components.voltalis.lib.application.load_shedding.handlers.stop_modulation_handler import (
    StopModulationHandler,
)
from custom_components.voltalis.lib.domain.shared.exceptions import (
    VoltalisConnectionException,
    VoltalisStopModulationCooldownException,
    VoltalisStopModulationException,
)
from custom_components.voltalis.lib.infrastructure.providers.date_provider_stub import DateProviderStub
from custom_components.voltalis.lib.infrastructure.providers.voltalis_provider_stub import VoltalisProviderStub

NOW = datetime(2026, 12, 23, 18, 0, tzinfo=UTC)


class StopModulationFixture:
    """Fixture for the stop modulation handler tests."""

    def __init__(self) -> None:
        self.voltalis_provider = VoltalisProviderStub()
        date_provider = DateProviderStub()
        date_provider.now = NOW
        self.handler = StopModulationHandler(date_provider=date_provider, voltalis_provider=self.voltalis_provider)


@pytest.mark.unit
@pytest.mark.parametrize("available_at", [None, NOW, NOW - timedelta(days=1)])
async def test_stop_modulation_is_blocked_for_12_hours(
    fixture: StopModulationFixture, available_at: datetime | None
) -> None:
    """The load shedding is stopped, and can be stopped again 12 hours later."""

    assert await fixture.handler.handle(available_at=available_at) == NOW + timedelta(hours=12)
    assert fixture.voltalis_provider._stop_modulation_count == 1


@pytest.mark.unit
async def test_stop_modulation_too_early(fixture: StopModulationFixture) -> None:
    """Nothing is sent to Voltalis before the end of the cooldown."""

    available_at = NOW + timedelta(seconds=1)
    with pytest.raises(VoltalisStopModulationCooldownException) as error:
        await fixture.handler.handle(available_at=available_at)

    assert error.value.available_at == available_at
    assert fixture.voltalis_provider._stop_modulation_count == 0


@pytest.mark.unit
async def test_stop_modulation_failure_can_be_retried_after_5_minutes(
    fixture: StopModulationFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A failure does not use the 12 hours, but it cannot be retried at once."""

    async def failing_stop_modulation() -> None:
        raise VoltalisConnectionException("boom")

    monkeypatch.setattr(fixture.voltalis_provider, "stop_modulation", failing_stop_modulation)

    with pytest.raises(VoltalisStopModulationException) as error:
        await fixture.handler.handle(available_at=None)

    assert not isinstance(error.value, VoltalisStopModulationCooldownException)
    assert error.value.available_at == NOW + timedelta(minutes=5)


@pytest.fixture
def fixture() -> StopModulationFixture:
    return StopModulationFixture()
