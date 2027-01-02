"""Tests for the error handling shared by every Voltalis coordinator."""

import logging
from datetime import timedelta
from types import SimpleNamespace
from typing import cast
from unittest.mock import Mock

import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import UpdateFailed, UpdateFailedUnreachable

from custom_components.voltalis.apps.home_assistant.coordinators.base import BaseVoltalisCoordinator
from custom_components.voltalis.apps.home_assistant.entities.config_entry_data import VoltalisConfigEntry
from custom_components.voltalis.lib.domain.shared.exceptions import (
    VoltalisAuthenticationException,
    VoltalisConnectionException,
    VoltalisException,
    VoltalisValidationException,
)

pytestmark = pytest.mark.unit

LOGGER = logging.getLogger("tests.voltalis.coordinator")


class FakeVoltalisCoordinator(BaseVoltalisCoordinator[str]):
    """Coordinator whose next fetch returns a value or raises an error."""

    def __init__(self, entry: VoltalisConfigEntry, *, retry_interval: timedelta | None = None) -> None:
        super().__init__("Fake", entry=entry, retry_interval=retry_interval)
        self.next_result: str | Exception = "data"

    async def _get_data(self) -> str:
        if isinstance(self.next_result, Exception):
            raise self.next_result
        return self.next_result


@pytest.fixture
def coordinator(hass: HomeAssistant) -> FakeVoltalisCoordinator:
    """Coordinator wired to a minimal config entry."""

    config_entry = SimpleNamespace(async_start_reauth=Mock(), state=ConfigEntryState.LOADED)
    module = SimpleNamespace(hass=hass, logger=LOGGER, entry=config_entry)
    entry = SimpleNamespace(runtime_data=SimpleNamespace(voltalis_home_assistant_module=module))
    return FakeVoltalisCoordinator(cast(VoltalisConfigEntry, entry))


@pytest.mark.parametrize(
    "error,message,log",
    [
        (VoltalisValidationException("bad"), "Voltalis data validation error", "Voltalis data validation error: bad"),
        (VoltalisException("boom"), "Voltalis API error", "Voltalis API error: boom"),
        (ValueError("oops"), "Unexpected error: oops", "Unexpected error while updating Voltalis data"),
    ],
)
async def test_an_error_is_logged_once_until_the_api_is_back(
    coordinator: FakeVoltalisCoordinator,
    caplog: pytest.LogCaptureFixture,
    error: Exception,
    message: str,
    log: str,
) -> None:
    """The first failure is logged with its cause, later ones are not, and the recovery is logged."""

    caplog.set_level(logging.INFO, logger=LOGGER.name)
    coordinator.next_result = error

    with pytest.raises(UpdateFailed, match=message):
        await coordinator._async_update_data()
    assert [r.getMessage() for r in caplog.records if r.levelno >= logging.ERROR] == [log]

    caplog.clear()
    with pytest.raises(UpdateFailed, match="Voltalis API unavailable"):
        await coordinator._async_update_data()
    assert not [r for r in caplog.records if r.levelno >= logging.ERROR]

    coordinator.next_result = "fresh"
    assert await coordinator._async_update_data() == "fresh"
    assert "Voltalis API back online for Fake" in caplog.text

    # After the recovery, a new outage is logged again
    caplog.clear()
    coordinator.next_result = error
    with pytest.raises(UpdateFailed, match=message):
        await coordinator._async_update_data()
    assert [r.getMessage() for r in caplog.records if r.levelno >= logging.ERROR] == [log]


async def test_a_connection_error_is_logged_at_info_level(
    coordinator: FakeVoltalisCoordinator,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """An unreachable Voltalis API is an expected outage: logged once at info level, as UpdateFailedUnreachable."""

    caplog.set_level(logging.INFO, logger=LOGGER.name)
    coordinator.next_result = VoltalisConnectionException("timeout")

    with pytest.raises(UpdateFailedUnreachable, match="Voltalis connection error"):
        await coordinator._async_update_data()
    assert not [r for r in caplog.records if r.levelno >= logging.WARNING]
    assert "Voltalis connection error: timeout" in caplog.text


async def test_an_authentication_error_starts_the_reauthentication(
    hass: HomeAssistant,
    coordinator: FakeVoltalisCoordinator,
) -> None:
    """Expired credentials ask the user to sign in again (Home Assistant ignores the calls after the first one)."""

    coordinator.next_result = VoltalisAuthenticationException("expired")

    with pytest.raises(UpdateFailed, match="Authentication failed"):
        await coordinator._async_update_data()
    with pytest.raises(UpdateFailed, match="Voltalis API unavailable"):
        await coordinator._async_update_data()

    cast(Mock, coordinator._voltalis_module.entry.async_start_reauth).assert_called_with(hass)


async def test_an_authentication_error_during_an_outage_starts_the_reauthentication(
    hass: HomeAssistant,
    coordinator: FakeVoltalisCoordinator,
) -> None:
    """Regression: the error was hidden when the outage had started with another one."""

    start_reauth = cast(Mock, coordinator._voltalis_module.entry.async_start_reauth)
    coordinator.next_result = VoltalisConnectionException("down")
    with pytest.raises(UpdateFailed):
        await coordinator._async_update_data()
    start_reauth.assert_not_called()

    coordinator.next_result = VoltalisAuthenticationException("expired")
    with pytest.raises(UpdateFailed):
        await coordinator._async_update_data()
    start_reauth.assert_called_once_with(hass)


async def test_the_retry_interval_only_applies_once_there_is_data(coordinator: FakeVoltalisCoordinator) -> None:
    """A failed setup keeps the delays of Home Assistant, which are shorter at first."""

    entry = cast(
        VoltalisConfigEntry,
        SimpleNamespace(runtime_data=SimpleNamespace(voltalis_home_assistant_module=coordinator._voltalis_module)),
    )
    retrying = FakeVoltalisCoordinator(entry, retry_interval=timedelta(minutes=5))
    retrying.next_result = VoltalisConnectionException("down")

    with pytest.raises(UpdateFailed) as error:
        await retrying._async_update_data()
    assert error.value.retry_after is None

    retrying.data = "data"
    with pytest.raises(UpdateFailed) as error:
        await retrying._async_update_data()
    assert error.value.retry_after == 300


async def test_another_error_during_an_outage_is_logged(
    coordinator: FakeVoltalisCoordinator, caplog: pytest.LogCaptureFixture
) -> None:
    """Regression: a bug that appeared during an outage was never in the logs. Each kind is logged once."""

    caplog.set_level(logging.INFO, logger=LOGGER.name)
    for error in (VoltalisConnectionException("down"), ValueError("bug"), VoltalisConnectionException("down")) * 2:
        coordinator.next_result = error
        with pytest.raises(UpdateFailed):
            await coordinator._async_update_data()

    assert [record.getMessage() for record in caplog.records] == [
        "Voltalis connection error: down",
        "Unexpected error while updating Voltalis data",
    ]
