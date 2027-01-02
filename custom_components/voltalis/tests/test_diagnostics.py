"""E2E tests for the diagnostics of the Voltalis integration."""

import json
from collections.abc import AsyncGenerator
from unittest.mock import AsyncMock, patch

import pytest
from homeassistant.core import HomeAssistant

from custom_components.voltalis.apps.home_assistant.coordinators.device import VoltalisDeviceCoordinator
from custom_components.voltalis.apps.home_assistant.tests.home_assistant_fixture import HomeAssistantFixture
from custom_components.voltalis.diagnostics import async_get_config_entry_diagnostics
from custom_components.voltalis.lib.domain.shared.exceptions import VoltalisConnectionException
from custom_components.voltalis.lib.domain.shared.providers.http_client import HttpClientException
from custom_components.voltalis.lib.infrastructure.providers.voltalis_client_aiohttp import VoltalisClientAiohttp


@pytest.mark.e2e
async def test_diagnostics_hold_the_data_without_personal_ones(fixture: HomeAssistantFixture) -> None:
    """The file is made to be shared: it must not tell who the user is."""

    entry = fixture.get_config_entry()

    diagnostics = await async_get_config_entry_diagnostics(fixture.hass, entry)

    # Home Assistant writes it as JSON
    content = json.dumps(diagnostics)
    for personal_data in ("test@example.com", "secret", "Heater 1", "Morning Program", "ACME"):
        assert personal_data not in content
    assert diagnostics["entry"]["state"] == "loaded"
    assert diagnostics["entry"]["data"]["site_id"] == "**REDACTED**"
    assert diagnostics["has_several_sites"] is False
    coordinators = diagnostics["coordinators"]
    assert len(coordinators) == 6
    assert all(coordinator["last_update_success"] for coordinator in coordinators.values())
    assert coordinators["Voltalis Device"]["data"]["1"]["type"] == "heater"
    assert coordinators["Voltalis Energy Contract"]["data"]["1"]["subscriber_id"] == "**REDACTED**"


@pytest.mark.e2e
@pytest.mark.parametrize(
    "error,expected_error",
    [
        (VoltalisConnectionException("down"), "VoltalisConnectionException: down"),
        # The message of an unknown error could hold personal data
        (ValueError("test@example.com"), "ValueError"),
    ],
)
async def test_diagnostics_tell_why_an_update_failed(
    fixture: HomeAssistantFixture, monkeypatch: pytest.MonkeyPatch, error: Exception, expected_error: str
) -> None:
    """The data of the last successful update are kept."""

    coordinator = fixture.get_home_assistant_voltalis_module().device_coordinator
    monkeypatch.setattr(coordinator, "_get_data", AsyncMock(side_effect=error))
    await fixture.async_refresh_coordinator(coordinator)

    diagnostics = await async_get_config_entry_diagnostics(fixture.hass, fixture.get_config_entry())

    device_diagnostics = diagnostics["coordinators"]["Voltalis Device"]
    assert device_diagnostics["last_update_success"] is False
    assert device_diagnostics["last_error"] == expected_error
    assert set(device_diagnostics["data"]) == {"1", "2", "3", "4"}


@pytest.mark.e2e
async def test_diagnostics_of_an_unloaded_entry(fixture: HomeAssistantFixture) -> None:
    """The data of the last run are gone."""

    entry = fixture.get_config_entry()
    assert await fixture.hass.config_entries.async_unload(entry.entry_id)

    diagnostics = await async_get_config_entry_diagnostics(fixture.hass, entry)

    assert diagnostics["entry"]["state"] == "not_loaded"
    assert "coordinators" not in diagnostics


@pytest.mark.e2e
async def test_diagnostics_of_a_failed_setup(fixture: HomeAssistantFixture) -> None:
    """They show the failed update, then nothing once the login fails too."""

    entry = fixture.get_config_entry()
    with patch.object(VoltalisDeviceCoordinator, "_get_data", side_effect=VoltalisConnectionException("down")):
        await fixture.hass.config_entries.async_reload(entry.entry_id)
    diagnostics = await async_get_config_entry_diagnostics(fixture.hass, entry)
    assert diagnostics["entry"]["state"] == "setup_retry"
    assert diagnostics["coordinators"]["Voltalis Device"]["last_error"] == "VoltalisConnectionException: down"
    json.dumps(diagnostics)

    with patch.object(VoltalisClientAiohttp, "login", side_effect=HttpClientException("down")):
        await fixture.hass.config_entries.async_reload(entry.entry_id)
    diagnostics = await async_get_config_entry_diagnostics(fixture.hass, entry)
    assert diagnostics["entry"]["state"] == "setup_retry"
    assert "coordinators" not in diagnostics


pytestmark = [pytest.mark.asyncio(loop_scope="function"), pytest.mark.enable_socket]


@pytest.fixture(scope="function")
async def fixture_all() -> AsyncGenerator[HomeAssistantFixture, None]:
    """
    Before all tests, start the server.
    Then after all tests, stop the server.
    """
    fixture = HomeAssistantFixture()
    await fixture.async_before_all()
    yield fixture
    await fixture.async_after_all()


@pytest.fixture(scope="function")
async def fixture(
    fixture_all: HomeAssistantFixture,
    hass: HomeAssistant,
    monkeypatch: pytest.MonkeyPatch,
) -> AsyncGenerator[HomeAssistantFixture, None]:
    """Before each test, initialize the collection."""
    await fixture_all.async_before_each()
    fixture_all.setup_before_test(hass=hass, monkeypatch=monkeypatch)
    fixture_all.init_provider_with_data()
    await fixture_all.configure_entry()
    yield fixture_all
