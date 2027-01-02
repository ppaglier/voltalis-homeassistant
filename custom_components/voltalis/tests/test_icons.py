"""E2E tests for the icons of the entities, described in icons.json."""

import json
from collections.abc import AsyncGenerator
from pathlib import Path

import pytest
from homeassistant.const import ATTR_DEVICE_CLASS, ATTR_ICON
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry

from custom_components.voltalis.apps.home_assistant.tests.home_assistant_fixture import HomeAssistantFixture
from custom_components.voltalis.const import CONF_LOG_LEVEL, LogLevelEnum
from custom_components.voltalis.lib.domain.energy_contracts.energy_contract_builder import EnergyContractBuilder
from custom_components.voltalis.lib.domain.energy_contracts.energy_contract_enum import EnergyContractTypeEnum

ICONS = json.loads((Path(__file__).parents[1] / "icons.json").read_text())["entity"]
# These entities use the icon of their platform or of their device class
WITHOUT_ICON = {"climate", "device_switch"}


@pytest.mark.e2e
@pytest.mark.parametrize("contract_type", EnergyContractTypeEnum)
async def test_every_entity_has_an_icon(fixture: HomeAssistantFixture, contract_type: EnergyContractTypeEnum) -> None:
    """The icons are not in the states: Home Assistant finds them with the translation key and the state."""

    hass = fixture.hass
    fixture.voltalis_server.given_energy_contracts(
        [EnergyContractBuilder().with_id(2).with_type(contract_type).build()]
    )
    # The button that captures the load shedding is only created with the debug level
    hass.config_entries.async_update_entry(fixture.get_config_entry(), options={CONF_LOG_LEVEL: LogLevelEnum.DEBUG})
    assert await hass.config_entries.async_reload(fixture.get_config_entry().entry_id)
    entries = entity_registry.async_entries_for_config_entry(
        entity_registry.async_get(hass), fixture.get_config_entry().entry_id
    )
    assert entries

    for entry in entries:
        assert entry.translation_key is not None
        state = hass.states.get(entry.entity_id)
        assert state is None or ATTR_ICON not in state.attributes, entry.entity_id
        if entry.translation_key in WITHOUT_ICON or entry.original_device_class in ("energy", "power"):
            continue

        icons = ICONS[entry.domain][entry.translation_key]
        capabilities = entry.capabilities or {}
        options = capabilities.get("options") or capabilities.get("operation_list") or []
        if state is not None and state.attributes.get(ATTR_DEVICE_CLASS) == "enum" or "state" in icons:
            assert set(options) <= set(icons["state"]), entry.entity_id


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
