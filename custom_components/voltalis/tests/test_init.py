"""E2E tests for the Voltalis integration initialization."""

import logging
from collections.abc import AsyncGenerator

import pytest
from homeassistant.config_entries import SOURCE_REAUTH, ConfigEntryState
from homeassistant.core import HomeAssistant

from custom_components.voltalis.apps.home_assistant.tests.home_assistant_fixture import HomeAssistantFixture
from custom_components.voltalis.const import CONF_DEFAULT_TEMP, DOMAIN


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
async def test_log_level_option_applies_to_api_loggers(fixture: HomeAssistantFixture) -> None:
    """The log_level option must also drive the HTTP client and provider loggers."""

    entry = fixture.get_config_entry()
    options_result = await fixture.hass.config_entries.options.async_init(entry.entry_id)
    await fixture.hass.config_entries.options.async_configure(
        options_result["flow_id"], user_input={**entry.options, "log_level": "debug"}
    )
    await fixture.hass.async_block_till_done()

    for logger_name in (
        "custom_components.voltalis.lib.infrastructure.providers.voltalis_client_aiohttp",
        "custom_components.voltalis.lib.infrastructure.providers.voltalis_provider_voltalis_api",
    ):
        assert logging.getLogger(logger_name).getEffectiveLevel() == logging.DEBUG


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
