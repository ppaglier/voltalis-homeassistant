"""E2E tests for the Voltalis integration initialization."""

import asyncio
import logging
from collections import Counter
from collections.abc import AsyncGenerator, Iterable
from datetime import timedelta
from unittest.mock import AsyncMock, Mock, patch

import pytest
from freezegun.api import FrozenDateTimeFactory
from homeassistant.components.water_heater.const import DOMAIN as WATER_HEATER_DOMAIN
from homeassistant.config_entries import SOURCE_REAUTH, ConfigEntry, ConfigEntryState
from homeassistant.const import ATTR_ENTITY_ID, EVENT_HOMEASSISTANT_STOP, SERVICE_TURN_OFF, STATE_UNAVAILABLE, Platform
from homeassistant.core import HassJob, HomeAssistant
from homeassistant.helpers.recorder import DATA_INSTANCE
from homeassistant.helpers.update_coordinator import UpdateFailed
from homeassistant.util import dt as dt_util
from pytest_homeassistant.common import async_fire_time_changed

from custom_components.voltalis.apps.home_assistant.entities.config_entry_data import VoltalisConfigEntry
from custom_components.voltalis.apps.home_assistant.home_assistant_module import VoltalisHomeAssistantModule
from custom_components.voltalis.apps.home_assistant.tests.home_assistant_fixture import HomeAssistantFixture
from custom_components.voltalis.const import CONF_DEFAULT_TEMP, CONF_LOG_LEVEL, DOMAIN, LogLevelEnum
from custom_components.voltalis.lib.domain.energy_contracts.live_power import LivePower
from custom_components.voltalis.lib.domain.shared.exceptions import VoltalisAuthenticationException
from custom_components.voltalis.lib.infrastructure.providers.voltalis_client_aiohttp import VoltalisClientAiohttp


@pytest.mark.e2e
async def test_integration_setup(fixture: HomeAssistantFixture) -> None:
    """Test that the integration is set up correctly."""

    # Verify the config entry exists
    entries = fixture.hass.config_entries.async_entries(DOMAIN)
    assert len(entries) == 1

    # Verify the entry is loaded
    entry = entries[0]
    assert entry.state.name == "LOADED"


@pytest.mark.e2e
async def test_platforms_loaded(fixture: HomeAssistantFixture) -> None:
    """Test that all platforms are loaded."""

    # Check that entities from each platform are created
    all_states = fixture.hass.states.async_all()

    # Check for climate entities
    climate_entities = [state for state in all_states if state.entity_id.startswith("climate.")]
    assert len(climate_entities) > 0

    # Check for sensor entities
    sensor_entities = [state for state in all_states if state.entity_id.startswith("sensor.")]
    assert len(sensor_entities) > 0

    # Check for switch entities
    switch_entities = [state for state in all_states if state.entity_id.startswith("switch.")]
    assert len(switch_entities) > 0

    # Check for select entities
    select_entities = [state for state in all_states if state.entity_id.startswith("select.")]
    assert len(select_entities) > 0

    # Check for water_heater entities
    water_heater_entities = [state for state in all_states if state.entity_id.startswith("water_heater.")]
    assert len(water_heater_entities) > 0


@pytest.mark.e2e
async def test_setup_retries_when_voltalis_is_unreachable(fixture: HomeAssistantFixture) -> None:
    """A connection error during setup must leave the entry in retry, not in error."""

    entry = fixture.get_config_entry()
    assert await fixture.hass.config_entries.async_unload(entry.entry_id)

    fixture.voltalis_server.given_login_failure("cannot_connect")
    await fixture.hass.config_entries.async_setup(entry.entry_id)
    await fixture.hass.async_block_till_done()

    assert entry.state is ConfigEntryState.SETUP_RETRY


@pytest.mark.e2e
async def test_setup_starts_reauth_on_invalid_credentials(fixture: HomeAssistantFixture) -> None:
    """Invalid credentials during setup must start the reauth flow."""

    entry = fixture.get_config_entry()
    assert await fixture.hass.config_entries.async_unload(entry.entry_id)

    fixture.voltalis_server.given_login_failure("invalid_auth")
    await fixture.hass.config_entries.async_setup(entry.entry_id)
    await fixture.hass.async_block_till_done()

    assert entry.state is ConfigEntryState.SETUP_ERROR
    flows = fixture.hass.config_entries.flow.async_progress_by_handler(DOMAIN)
    assert any(flow["context"].get("source") == SOURCE_REAUTH for flow in flows)


@pytest.mark.e2e
async def test_integration_unload(fixture: HomeAssistantFixture) -> None:
    """Test that the integration can be unloaded."""

    # Get the config entry
    entries = fixture.hass.config_entries.async_entries(DOMAIN)
    assert len(entries) == 1
    entry = entries[0]

    # Unload the integration
    result = await fixture.hass.config_entries.async_unload(entry.entry_id)
    assert result is True

    # Verify entry is now unloaded
    assert entry.state.name == "NOT_LOADED"


@pytest.mark.e2e
async def test_service_actions_stay_registered_without_any_loaded_entry(fixture: HomeAssistantFixture) -> None:
    """Otherwise Home Assistant reports the automations that use them as invalid."""

    assert await fixture.hass.config_entries.async_unload(fixture.get_config_entry().entry_id)

    assert set(fixture.hass.services.async_services_for_domain(DOMAIN)) == {
        "set_manual_mode",
        "disable_manual_mode",
        "set_quick_boost",
    }


@pytest.mark.e2e
async def test_the_statistics_are_published_until_the_unload(fixture: HomeAssistantFixture) -> None:
    """The publisher needs the Recorder, which is not loaded in the other tests."""

    entry = fixture.get_config_entry()
    fixture.hass.data[str(DATA_INSTANCE)] = Mock()
    with patch(
        "custom_components.voltalis.apps.home_assistant.home_assistant_module.VoltalisEnergyStatisticsPublisher"
    ) as publisher_class:
        publisher = publisher_class.return_value
        publisher.async_stop = AsyncMock()
        assert await fixture.hass.config_entries.async_reload(entry.entry_id)
        publisher.start.assert_called_once_with()
        publisher.async_stop.assert_not_called()

        assert await fixture.hass.config_entries.async_unload(entry.entry_id)
        publisher.async_stop.assert_awaited_once_with()
    fixture.hass.data.pop(str(DATA_INSTANCE))


@pytest.mark.e2e
async def test_options_flow_reloads_the_entry(fixture: HomeAssistantFixture) -> None:
    """Saving the options reloads the entry (OptionsFlowWithReload, there is no update listener)."""

    entry = fixture.get_config_entry()
    module_before = entry.runtime_data.voltalis_home_assistant_module

    options_result = await fixture.hass.config_entries.options.async_init(entry.entry_id)
    await fixture.hass.config_entries.options.async_configure(
        options_result["flow_id"], user_input={CONF_DEFAULT_TEMP: 19.5}
    )
    await fixture.hass.async_block_till_done()

    assert entry.state is ConfigEntryState.LOADED
    assert entry.options[CONF_DEFAULT_TEMP] == 19.5
    # A new module is built at each setup
    assert entry.runtime_data.voltalis_home_assistant_module is not module_before


@pytest.mark.e2e
async def test_integration_unload_when_the_logout_fails(fixture: HomeAssistantFixture) -> None:
    """Regression: a failed logout left the entry unusable until Home Assistant restarted."""

    entry = fixture.get_config_entry()
    fixture.voltalis_server.given_logout_failure()

    assert await fixture.hass.config_entries.async_unload(entry.entry_id)
    assert entry.state.name == "NOT_LOADED"

    assert await fixture.hass.config_entries.async_setup(entry.entry_id)
    assert entry.state.name == "LOADED"


@pytest.mark.e2e
async def test_a_refresh_still_running_after_the_unload_does_not_start_reauth(fixture: HomeAssistantFixture) -> None:
    """Regression: its next request logged in with empty credentials, which looked like a wrong password."""

    entry = fixture.get_config_entry()
    coordinator = entry.runtime_data.voltalis_home_assistant_module.device_coordinator
    assert await fixture.hass.config_entries.async_unload(entry.entry_id)

    fixture.voltalis_server.given_login_failure("invalid_auth")
    paths = list(fixture.voltalis_server.get_requested_paths())
    with pytest.raises(UpdateFailed):
        await coordinator._async_update_data()
    await fixture.hass.async_block_till_done()

    assert fixture.voltalis_server.get_requested_paths() == paths
    assert not fixture.hass.config_entries.flow.async_progress_by_handler(DOMAIN)


@pytest.mark.e2e
async def test_no_refresh_starts_during_the_logout(
    fixture: HomeAssistantFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The coordinators are stopped before the logout (Home Assistant only stops them at the end of the unload)."""

    entry = fixture.get_config_entry()
    coordinator = entry.runtime_data.voltalis_home_assistant_module.device_coordinator
    get_data = AsyncMock(return_value={})
    monkeypatch.setattr(coordinator, "_get_data", get_data)

    async def logout_with_a_refresh(_: VoltalisClientAiohttp) -> None:
        await coordinator.async_refresh()

    monkeypatch.setattr(VoltalisClientAiohttp, "logout", logout_with_a_refresh)
    assert await fixture.hass.config_entries.async_unload(entry.entry_id)

    get_data.assert_not_called()


@pytest.mark.e2e
async def test_a_password_changed_on_voltalis_starts_reauth(fixture: HomeAssistantFixture) -> None:
    """Regression: an expired session with a wrong password was taken for a connection error."""

    module = fixture.get_home_assistant_voltalis_module()
    fixture.voltalis_server.given_live_power(LivePower(power=100), status_code=401)
    fixture.voltalis_server.given_login_failure("invalid_auth")

    await fixture.async_refresh_coordinator(module.live_power_coordinator)
    await fixture.async_refresh_coordinator(module.live_power_coordinator)

    flows = fixture.hass.config_entries.flow.async_progress_by_handler(DOMAIN)
    assert [flow["context"].get("source") for flow in flows] == [SOURCE_REAUTH]


@pytest.mark.e2e
async def test_a_password_changed_during_an_outage_starts_reauth(fixture: HomeAssistantFixture) -> None:
    """Regression: no flow started when the API was unreachable before it refused the password."""

    module = fixture.get_home_assistant_voltalis_module()
    fixture.voltalis_server.given_live_power(LivePower(power=100), status_code=503)
    await fixture.async_refresh_coordinator(module.live_power_coordinator)

    fixture.voltalis_server.given_live_power(LivePower(power=100), status_code=401)
    fixture.voltalis_server.given_login_failure("invalid_auth")
    await fixture.async_refresh_coordinator(module.live_power_coordinator)
    await fixture.async_refresh_coordinator(module.live_power_coordinator)

    flows = fixture.hass.config_entries.flow.async_progress_by_handler(DOMAIN)
    assert [flow["context"].get("source") for flow in flows] == [SOURCE_REAUTH]


@pytest.mark.e2e
@pytest.mark.parametrize("is_reload", [True, False])
@pytest.mark.parametrize("is_refused_during_unload", [True, False])
async def test_a_login_refused_after_the_unload_started_does_not_start_reauth(
    fixture: HomeAssistantFixture,
    monkeypatch: pytest.MonkeyPatch,
    is_reload: bool,
    is_refused_during_unload: bool,
) -> None:
    """Regression: the flow logged in with the stored credentials, then loaded the entry once more."""

    hass = fixture.hass
    entry = fixture.get_config_entry()
    module = fixture.get_home_assistant_voltalis_module()
    login_started = asyncio.Event()
    login_refused = asyncio.Event()

    async def refuse_login(**_: object) -> None:
        login_started.set()
        await login_refused.wait()
        raise VoltalisAuthenticationException("Invalid username or password")

    # Arrange: a refresh waits for the answer to its login with the old password
    monkeypatch.setattr(module._voltalis_client, "get_access_token", refuse_login)
    module._voltalis_client.storage["auth_token"] = None
    refresh = hass.async_create_task(module.live_power_coordinator.async_refresh())
    await login_started.wait()

    async def finish_refresh() -> None:
        login_refused.set()
        await refresh

    unload_platforms = hass.config_entries.async_unload_platforms

    async def unload_platforms_after_the_refresh(config_entry: ConfigEntry, platforms: Iterable[Platform]) -> bool:
        if is_refused_during_unload:
            await finish_refresh()
        return await unload_platforms(config_entry, platforms)

    monkeypatch.setattr(hass.config_entries, "async_unload_platforms", unload_platforms_after_the_refresh)
    setup_count = 0
    setup_entry = VoltalisHomeAssistantModule.async_setup_entry

    async def count_setup(
        self: VoltalisHomeAssistantModule, *, hass: HomeAssistant, entry: VoltalisConfigEntry
    ) -> bool:
        nonlocal setup_count
        setup_count += 1
        return await setup_entry(self, hass=hass, entry=entry)

    monkeypatch.setattr(VoltalisHomeAssistantModule, "async_setup_entry", count_setup)

    # Act
    if is_reload:
        assert await hass.config_entries.async_reload(entry.entry_id)
    else:
        assert await hass.config_entries.async_unload(entry.entry_id)
    await finish_refresh()
    await hass.async_block_till_done(True)

    # Assert
    assert setup_count == (1 if is_reload else 0)
    assert entry.state is (ConfigEntryState.LOADED if is_reload else ConfigEntryState.NOT_LOADED)
    assert not hass.config_entries.flow.async_progress_by_handler(DOMAIN)


@pytest.mark.e2e
async def test_a_failed_setup_leaves_nothing_behind(
    fixture: HomeAssistantFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Regression: each retry of the setup left an open session, and requests could still be running."""

    entry = fixture.get_config_entry()
    assert await fixture.hass.config_entries.async_unload(entry.entry_id)
    logout = AsyncMock()
    monkeypatch.setattr(VoltalisClientAiohttp, "logout", logout)
    fixture.voltalis_server.given_live_power(LivePower(power=100), status_code=503)

    await fixture.hass.config_entries.async_setup(entry.entry_id)
    await fixture.hass.async_block_till_done()

    assert entry.state is ConfigEntryState.SETUP_RETRY
    logout.assert_awaited_once()


@pytest.mark.e2e
async def test_no_scheduled_request_when_polling_is_disabled(
    fixture: HomeAssistantFixture, freezer: FrozenDateTimeFactory
) -> None:
    """Regression: the energy and the live power ignored the option of Home Assistant."""

    hass = fixture.hass
    entry = fixture.get_config_entry()
    hass.config_entries.async_update_entry(entry, pref_disable_polling=True)
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done(True)
    paths = fixture.voltalis_server.get_requested_paths()

    next_hour = dt_util.utcnow().replace(second=0, microsecond=0) + timedelta(hours=1)
    for minute in (0, 5, 10):
        freezer.move_to(next_hour.replace(minute=minute))
        async_fire_time_changed(hass)
        await hass.async_block_till_done(True)
    assert fixture.voltalis_server.get_requested_paths() == paths


@pytest.mark.e2e
async def test_the_setup_requests_each_data_once(fixture: HomeAssistantFixture) -> None:
    """Regression: every platform asked for the data again when it added its entities."""

    entry = fixture.get_config_entry()
    assert await fixture.hass.config_entries.async_unload(entry.entry_id)
    count_before = Counter(fixture.voltalis_server.get_requested_paths())
    assert await fixture.hass.config_entries.async_setup(entry.entry_id)
    await fixture.hass.async_block_till_done(True)

    count = Counter(fixture.voltalis_server.get_requested_paths()) - count_before
    for route in ("managed-appliance", "autodiag", "manualsetting", "subscriber-contract", "quicksettings"):
        assert count[f"/api/site/1/{route}"] == 1, route


@pytest.mark.e2e
async def test_a_setup_that_fails_after_the_platforms_can_be_retried(
    fixture: HomeAssistantFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Regression: the platforms stayed loaded, so the next setup could not add them."""

    entry = fixture.get_config_entry()
    assert await fixture.hass.config_entries.async_unload(entry.entry_id)
    with monkeypatch.context() as context:
        context.setattr(VoltalisHomeAssistantModule, "cleanup_empty_devices", Mock(side_effect=ValueError("bug")))
        assert not await fixture.hass.config_entries.async_setup(entry.entry_id)
        await fixture.hass.async_block_till_done(True)
        assert fixture.get_entity_state("climate.heater_1").state == STATE_UNAVAILABLE

    assert await fixture.hass.config_entries.async_reload(entry.entry_id)
    await fixture.hass.async_block_till_done(True)
    assert fixture.get_entity_state("climate.heater_1").state != STATE_UNAVAILABLE


@pytest.mark.e2e
async def test_the_reason_of_a_failed_setup_is_shown_and_logged_once(
    fixture: HomeAssistantFixture, caplog: pytest.LogCaptureFixture
) -> None:
    """Regression: no reason in the interface, and the same error in the logs at each retry."""

    entry = fixture.get_config_entry()
    assert await fixture.hass.config_entries.async_unload(entry.entry_id)
    # A connection error is logged at info level
    caplog.handler.setLevel(logging.INFO)
    fixture.hass.config_entries.async_update_entry(entry, options={CONF_LOG_LEVEL: LogLevelEnum.DEBUG})
    fixture.voltalis_server.given_live_power(LivePower(power=100), status_code=503)
    caplog.clear()
    for _ in range(3):
        await fixture.hass.config_entries.async_reload(entry.entry_id)

    assert entry.state is ConfigEntryState.SETUP_RETRY
    assert entry.reason is not None and "live power" in entry.reason.lower()
    assert not [
        record
        for record in caplog.records
        if record.name.startswith("custom_components.voltalis.0")
        and record.levelno >= logging.INFO
        and "live power" in record.getMessage().lower()
    ]


@pytest.mark.e2e
async def test_the_shutdown_waits_for_the_running_actions(fixture: HomeAssistantFixture) -> None:
    """Regression: an action running when Home Assistant stops lost its result (away mode, date of the next stop)."""

    running_actions = fixture.get_home_assistant_voltalis_module().running_actions
    answered = asyncio.Event()
    stored: list[bool] = []

    async def action() -> None:
        await answered.wait()
        stored.append(True)

    fixture.hass.bus.async_listen_once(EVENT_HOMEASSISTANT_STOP, lambda _: stored.append(False))
    caller = asyncio.create_task(running_actions.async_run(action()))
    await asyncio.sleep(0)
    stop = asyncio.create_task(fixture.hass.async_stop(force=True))
    await asyncio.sleep(0.05)
    answered.set()
    await caller
    await stop
    assert stored == [True, False]


@pytest.mark.e2e
async def test_an_action_triggered_by_the_shutdown_is_sent(fixture: HomeAssistantFixture) -> None:
    """Regression: an automation triggered by the shutdown could not turn off the water heater."""

    async def turn_off() -> None:
        await fixture.hass.services.async_call(
            WATER_HEATER_DOMAIN, SERVICE_TURN_OFF, {ATTR_ENTITY_ID: "water_heater.water_heater_1"}, blocking=True
        )

    # Like the trigger of Home Assistant
    fixture.hass.async_add_shutdown_job(HassJob(turn_off))
    await fixture.hass.async_stop(force=True)
    assert fixture.voltalis_server.get_storage()["manual_settings"][3].is_on is False


# We can't use the module-level because of the hass fixture scope
pytestmark = [pytest.mark.asyncio(loop_scope="function"), pytest.mark.enable_socket]


# We can't use the module-level because of the hass fixture scope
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
