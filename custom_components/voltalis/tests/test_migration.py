"""E2E tests for the migration of entities created by version 0.6.x."""

from collections.abc import AsyncGenerator

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry
from pytest_homeassistant.common import MockConfigEntry

from custom_components.voltalis.apps.home_assistant.tests.home_assistant_fixture import HomeAssistantFixture
from custom_components.voltalis.const import DOMAIN
from custom_components.voltalis.lib.domain.energy_contracts.energy_contract_builder import EnergyContractBuilder
from custom_components.voltalis.lib.domain.energy_contracts.energy_contract_enum import EnergyContractTypeEnum

# Site ID returned by the mock server at login; the contract's subscriber ID is 1
SITE_ID = "1"
OLD_PRICE_ENTITY_ID = "sensor.contract_kwh_current_cost"


async def async_setup_with_old_price_sensor(
    fixture: HomeAssistantFixture, contract_type: EnergyContractTypeEnum
) -> entity_registry.RegistryEntry:
    """Set up the integration with the kWh price sensor of version 0.6.x already registered."""
    fixture.voltalis_server.given_energy_contracts(
        [EnergyContractBuilder().with_id(1).with_subscriber_id(1).with_type(contract_type).build()]
    )
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id="test@example.com",
        data={"username": "test@example.com", "password": "secret"},
    )
    entry.add_to_hass(fixture.hass)
    ent_reg = entity_registry.async_get(fixture.hass)
    ent_reg.async_get_or_create(
        "sensor",
        DOMAIN,
        "1_energy_contract_kwh_current_cost",
        config_entry=entry,
        suggested_object_id="contract_kwh_current_cost",
    )

    assert await fixture.hass.config_entries.async_setup(entry.entry_id)
    await fixture.hass.async_block_till_done()

    migrated = ent_reg.async_get(OLD_PRICE_ENTITY_ID)
    assert migrated is not None
    return migrated


@pytest.mark.e2e
async def test_base_contract_price_sensor_keeps_its_entity(fixture: HomeAssistantFixture) -> None:
    """Regression: a base contract's price sensor was migrated to an ID no entity provides."""

    migrated = await async_setup_with_old_price_sensor(fixture, EnergyContractTypeEnum.BASE)

    assert migrated.unique_id == f"{SITE_ID}_energy_contract_kwh_price"
    state = fixture.hass.states.get(OLD_PRICE_ENTITY_ID)
    assert state is not None
    assert state.state != "unavailable"


@pytest.mark.e2e
async def test_peak_off_peak_contract_price_sensor_becomes_the_current_price(fixture: HomeAssistantFixture) -> None:
    migrated = await async_setup_with_old_price_sensor(fixture, EnergyContractTypeEnum.PEAK_OFF_PEAK)

    assert migrated.unique_id == f"{SITE_ID}_energy_contract_kwh_current_price"
    state = fixture.hass.states.get(OLD_PRICE_ENTITY_ID)
    assert state is not None
    assert state.state != "unavailable"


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
    """Before each test, set up the mock server without configuring the entry."""
    await fixture_all.async_before_each()
    fixture_all.setup_before_test(hass=hass, monkeypatch=monkeypatch)
    fixture_all.init_provider_with_data()
    yield fixture_all
