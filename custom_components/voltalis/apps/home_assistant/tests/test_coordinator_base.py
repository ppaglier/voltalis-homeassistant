"""Tests for the error handling shared by every Voltalis coordinator."""

import logging
from datetime import timedelta
from types import SimpleNamespace
from typing import cast
from unittest.mock import Mock

import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import UpdateFailed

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


def _get_logs(caplog: pytest.LogCaptureFixture) -> list[tuple[int, str]]:
    return [(r.levelno, r.getMessage()) for r in caplog.records if r.name == LOGGER.name and r.levelno >= logging.INFO]


@pytest.mark.parametrize(
    "error,level,log",
    [
        (VoltalisConnectionException("down"), logging.INFO, "Fake is unavailable: Voltalis error: down"),
        (VoltalisValidationException("bad"), logging.ERROR, "Error fetching Fake data: Voltalis error: bad"),
        (VoltalisAuthenticationException("no"), logging.ERROR, "Error fetching Fake data: Authentication failed: no"),
    ],
)
async def test_an_outage_is_logged_once_and_so_is_its_end(
    coordinator: FakeVoltalisCoordinator,
    caplog: pytest.LogCaptureFixture,
    error: Exception,
    level: int,
    log: str,
) -> None:
    """Home Assistant already logs both: the coordinator must not repeat them."""

    caplog.set_level(logging.INFO, logger=LOGGER.name)

    # Twice: after the recovery, a new outage is logged again
    for _ in range(2):
        caplog.clear()
        coordinator.next_result = error
        await coordinator.async_refresh()
        await coordinator.async_refresh()
        assert coordinator.last_update_success is False
        assert _get_logs(caplog) == [(level, log)]

        caplog.clear()
        coordinator.next_result = "fresh"
        await coordinator.async_refresh()
        await coordinator.async_refresh()
        assert coordinator.data == "fresh"
        assert _get_logs(caplog) == [(logging.INFO, "Fetching Fake data recovered")]


async def test_the_errors_have_a_translation(coordinator: FakeVoltalisCoordinator) -> None:
    """Home Assistant shows them when the setup fails."""

    for error, key in (
        (VoltalisAuthenticationException("no"), "invalid_credentials"),
        (VoltalisException("boom"), "update_failed"),
        (ValueError("bug"), "update_failed"),
    ):
        coordinator.next_result = error
        with pytest.raises(UpdateFailed) as raised:
            await coordinator._async_update_data()
        assert raised.value.translation_key == key


async def test_an_authentication_error_starts_the_reauthentication(
    hass: HomeAssistant,
    coordinator: FakeVoltalisCoordinator,
) -> None:
    """Expired credentials ask the user to sign in again (Home Assistant ignores the calls after the first one)."""

    coordinator.next_result = VoltalisAuthenticationException("expired")

    with pytest.raises(UpdateFailed, match="Authentication failed"):
        await coordinator._async_update_data()
    with pytest.raises(UpdateFailed, match="Authentication failed"):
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
    down, bug, invalid = VoltalisConnectionException("down"), ValueError("bug"), VoltalisValidationException("bad")
    for error in (down, bug, invalid, down) * 2:
        coordinator.next_result = error
        await coordinator.async_refresh()

    assert _get_logs(caplog) == [
        (logging.INFO, "Fake is unavailable: Voltalis error: down"),
        (logging.ERROR, "Unexpected error while updating Voltalis data"),
        (logging.ERROR, "Error fetching Fake data: Voltalis error: bad"),
    ]
