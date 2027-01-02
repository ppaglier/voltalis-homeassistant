"""E2E tests for the log level of each Voltalis entry."""

import logging
from collections.abc import AsyncGenerator, Generator

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component
from pytest_homeassistant.common import MockConfigEntry

from custom_components.voltalis.apps.home_assistant.home_assistant_module import VoltalisHomeAssistantModule
from custom_components.voltalis.apps.home_assistant.tests.home_assistant_fixture import HomeAssistantFixture
from custom_components.voltalis.const import DOMAIN

INTEGRATION_LOGGER_NAME = VoltalisHomeAssistantModule.LOGGER.name


async def async_setup_entries(fixture: HomeAssistantFixture, *log_levels: str) -> list[MockConfigEntry]:
    """Set up one entry per log level, on the sites 1, 2..."""

    site_ids = [str(index + 1) for index in range(len(log_levels))]
    fixture.voltalis_server.given_login_ok(other_site_ids=site_ids[1:])
    entries = [
        MockConfigEntry(
            domain=DOMAIN,
            unique_id=f"test@example.com_{site_id}",
            data={"username": "test@example.com", "password": "secret", "site_id": site_id},
            options={"log_level": log_level},
        )
        for site_id, log_level in zip(site_ids, log_levels, strict=True)
    ]
    for entry in entries:
        entry.add_to_hass(fixture.hass)
    # Setting up one entry sets up the integration, which sets up every entry of the domain
    await fixture.hass.config_entries.async_setup(entries[0].entry_id)
    await fixture.hass.async_block_till_done()
    return entries


def get_level(entry: MockConfigEntry) -> int:
    logger: logging.Logger = entry.runtime_data.voltalis_home_assistant_module.logger
    return logger.getEffectiveLevel()


@pytest.mark.e2e
@pytest.mark.parametrize("log_levels", [("debug", "warning"), ("warning", "debug")])
async def test_each_entry_has_its_own_level(
    fixture: HomeAssistantFixture, caplog: pytest.LogCaptureFixture, log_levels: tuple[str, str]
) -> None:
    """Whatever the order, an entry only writes the logs of its own level, HTTP client and provider included."""

    # Only the handler: the level of the loggers is what is tested
    caplog.handler.setLevel(logging.DEBUG)
    entries = await async_setup_entries(fixture, *log_levels)

    assert [get_level(entry) for entry in entries] == [getattr(logging, level.upper()) for level in log_levels]

    # The client logs its login at info level: only the debug entry writes it
    debug_entry = entries[log_levels.index("debug")]
    login_loggers = {record.name for record in caplog.records if record.getMessage() == "Voltalis login successful"}
    assert login_loggers == {f"{INTEGRATION_LOGGER_NAME}.{debug_entry.entry_id}"}

    # The provider too
    caplog.clear()
    for entry in entries:
        await entry.runtime_data.voltalis_home_assistant_module.stop_modulation_manager.async_stop_modulation()
    stop_loggers = {record.name for record in caplog.records if record.getMessage() == "Load shedding stopped"}
    assert stop_loggers == {f"{INTEGRATION_LOGGER_NAME}.{debug_entry.entry_id}"}


@pytest.mark.e2e
async def test_changing_an_entry_keeps_the_level_of_the_other(fixture: HomeAssistantFixture) -> None:
    """Changing the option of an entry applies at once, to this entry only."""

    entry_1, entry_2 = await async_setup_entries(fixture, "debug", "warning")

    options_result = await fixture.hass.config_entries.options.async_init(entry_2.entry_id)
    await fixture.hass.config_entries.options.async_configure(
        options_result["flow_id"], user_input={"log_level": "error"}
    )
    await fixture.hass.async_block_till_done()

    assert get_level(entry_1) == logging.DEBUG
    assert get_level(entry_2) == logging.ERROR


@pytest.mark.e2e
async def test_home_assistant_level_replaces_the_options(fixture: HomeAssistantFixture) -> None:
    """A level set in Home Assistant (YAML, action or debug button) applies to every entry, until it is removed."""

    assert await async_setup_component(fixture.hass, "logger", {"logger": {"logs": {INTEGRATION_LOGGER_NAME: "debug"}}})
    entries = await async_setup_entries(fixture, "error", "warning")
    assert [get_level(entry) for entry in entries] == [logging.DEBUG, logging.DEBUG]

    await fixture.hass.services.async_call("logger", "set_level", {INTEGRATION_LOGGER_NAME: "notset"}, blocking=True)
    await fixture.hass.async_block_till_done()
    assert [get_level(entry) for entry in entries] == [logging.ERROR, logging.WARNING]

    await fixture.hass.services.async_call("logger", "set_level", {INTEGRATION_LOGGER_NAME: "info"}, blocking=True)
    await fixture.hass.async_block_till_done()
    assert [get_level(entry) for entry in entries] == [logging.INFO, logging.INFO]


@pytest.fixture(autouse=True)
def restore_loggers() -> Generator[None]:
    """The loggers are global: do not leave the level set by a test to the next ones."""

    logger_class = logging.getLoggerClass()
    yield
    logging.setLoggerClass(logger_class)
    parent_logger = logging.getLogger(INTEGRATION_LOGGER_NAME)
    getattr(parent_logger, "orig_setLevel", parent_logger.setLevel)(logging.NOTSET)


# We can't use the module-level because of the hass fixture scope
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
    """Before each test, set up the mock server without configuring any entry."""
    await fixture_all.async_before_each()
    fixture_all.setup_before_test(hass=hass, monkeypatch=monkeypatch)
    fixture_all.init_provider_with_data()
    yield fixture_all
