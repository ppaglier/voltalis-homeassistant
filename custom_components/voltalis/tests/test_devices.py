"""E2E tests for the devices added to, or removed from, the Voltalis account."""

from collections.abc import AsyncGenerator

import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import STATE_UNAVAILABLE
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry
from homeassistant.helpers.device_registry import DeviceEntry

from custom_components.voltalis import async_remove_config_entry_device
from custom_components.voltalis.apps.home_assistant.tests.home_assistant_fixture import HomeAssistantFixture
from custom_components.voltalis.const import DOMAIN
from custom_components.voltalis.lib.domain.devices_management.devices.device import Device
from custom_components.voltalis.lib.domain.devices_management.devices.device_builder import DeviceBuilder
from custom_components.voltalis.lib.domain.devices_management.devices.device_enum import DeviceModeEnum, DeviceTypeEnum
from custom_components.voltalis.lib.domain.devices_management.health.device_health import DeviceHealthStatusEnum
from custom_components.voltalis.lib.domain.devices_management.health.device_health_builder import DeviceHealthBuilder
from custom_components.voltalis.lib.domain.energy_contracts.energy_contract_builder import EnergyContractBuilder
from custom_components.voltalis.lib.domain.energy_contracts.energy_contract_enum import EnergyContractTypeEnum


def _get_devices(fixture: HomeAssistantFixture) -> list[Device]:
    return list(fixture.voltalis_server.get_storage()["devices"].values())


async def _given_devices(fixture: HomeAssistantFixture, devices: list[Device]) -> None:
    fixture.voltalis_server.given_devices(devices)
    await fixture.async_refresh_coordinator(fixture.get_home_assistant_voltalis_module().device_coordinator)


def _get_device_entry(fixture: HomeAssistantFixture, suffix: str) -> DeviceEntry | None:
    entry = fixture.get_config_entry()
    return device_registry.async_get(fixture.hass).async_get_device_by_identifier(
        (DOMAIN, f"{entry.runtime_data.site_id}_{suffix}"), entry.entry_id
    )


@pytest.mark.e2e
@pytest.mark.parametrize(
    "device_type,main_entity_id",
    [(DeviceTypeEnum.HEATER, "climate.office"), (DeviceTypeEnum.WATER_HEATER, "water_heater.office")],
)
async def test_a_new_device_gets_its_entities_without_a_reload(
    fixture: HomeAssistantFixture, device_type: DeviceTypeEnum, main_entity_id: str
) -> None:
    """A device added in the Voltalis application appears at the next refresh."""

    hass = fixture.hass
    module = fixture.get_home_assistant_voltalis_module()
    device = (
        DeviceBuilder()
        .with_id(5)
        .with_name("Office")
        .with_type(device_type)
        .with_available_modes([DeviceModeEnum.ECO, DeviceModeEnum.ON])
        .build()
    )

    await _given_devices(fixture, [*_get_devices(fixture), device])

    assert fixture.get_entity_state(main_entity_id).state != STATE_UNAVAILABLE
    for entity_id in (
        "select.office_preset",
        "switch.office_device_switch",
        "sensor.office_current_mode",
        "sensor.office_daily_energy",
        "sensor.office_daily_energy_peak",
    ):
        fixture.get_entity_state(entity_id)
    # Voltalis does not give its health yet
    assert hass.states.get("sensor.office_health_status") is None

    fixture.voltalis_server.given_devices_health(
        [DeviceHealthBuilder().with_device_id(5).with_status(DeviceHealthStatusEnum.OK).build()]
    )
    await fixture.async_refresh_coordinator(module.device_health_coordinator)

    assert fixture.get_entity_state("sensor.office_health_status").state == "ok"
    assert fixture.get_home_assistant_voltalis_module() is module


@pytest.mark.e2e
async def test_a_missing_device_comes_back(fixture: HomeAssistantFixture, caplog: pytest.LogCaptureFixture) -> None:
    """A device that Voltalis forgets for a while keeps its entities, which are not added twice."""

    devices = _get_devices(fixture)

    await _given_devices(fixture, devices[1:])
    assert fixture.get_entity_state("climate.heater_1").state == STATE_UNAVAILABLE

    await _given_devices(fixture, devices)
    assert fixture.get_entity_state("climate.heater_1").state != STATE_UNAVAILABLE
    assert "does not generate unique IDs" not in caplog.text


@pytest.mark.e2e
@pytest.mark.parametrize("missing_refreshes", [0, 2])
async def test_only_a_device_removed_from_voltalis_can_be_deleted(
    fixture: HomeAssistantFixture, missing_refreshes: int
) -> None:
    """Once deleted, it is added again if it comes back."""

    hass = fixture.hass
    entry = fixture.get_config_entry()
    devices = _get_devices(fixture)
    heater = _get_device_entry(fixture, "1")
    assert heater is not None
    for suffix in ("1", "2", "system", "energy_contract"):
        device_entry = _get_device_entry(fixture, suffix)
        assert device_entry is not None, suffix
        assert not await async_remove_config_entry_device(hass, entry, device_entry), suffix

    await _given_devices(fixture, devices[1:])
    assert await async_remove_config_entry_device(hass, entry, heater)
    device_registry.async_get(hass).async_remove_device(heater.id)
    await hass.async_block_till_done()
    assert hass.states.get("climate.heater_1") is None
    assert hass.states.get("sensor.heater_1_health_status") is None

    for _ in range(missing_refreshes):
        await _given_devices(fixture, devices[1:])
    await _given_devices(fixture, devices)
    # Every platform adds its entities again
    for entity_id in (
        "climate.heater_1",
        "select.heater_1_preset",
        "switch.heater_1_device_switch",
        "sensor.heater_1_daily_energy",
        "sensor.heater_1_health_status",
    ):
        assert fixture.get_entity_state(entity_id).state != STATE_UNAVAILABLE, entity_id


@pytest.mark.e2e
async def test_the_contract_device_can_be_deleted_without_contract(fixture: HomeAssistantFixture) -> None:
    """The contract was closed. A new contract of the same type gets its sensors."""

    module = fixture.get_home_assistant_voltalis_module()
    contracts = list(fixture.voltalis_server.get_storage()["energy_contracts"].values())
    fixture.voltalis_server.given_energy_contracts([])
    await fixture.async_refresh_coordinator(module.energy_contract_coordinator)
    assert fixture.get_home_assistant_voltalis_module() is module

    device_entry = _get_device_entry(fixture, "energy_contract")
    assert device_entry is not None
    assert await async_remove_config_entry_device(fixture.hass, fixture.get_config_entry(), device_entry)
    device_registry.async_get(fixture.hass).async_remove_device(device_entry.id)
    await fixture.hass.async_block_till_done()

    fixture.voltalis_server.given_energy_contracts(contracts)
    await fixture.async_refresh_coordinator(module.energy_contract_coordinator)

    assert _get_device_entry(fixture, "energy_contract") is not None


@pytest.mark.e2e
async def test_the_first_contract_gets_its_sensors(fixture: HomeAssistantFixture) -> None:
    """The site had no contract when Home Assistant started."""

    contracts = list(fixture.voltalis_server.get_storage()["energy_contracts"].values())
    fixture.voltalis_server.given_energy_contracts([])
    assert await fixture.hass.config_entries.async_reload(fixture.get_config_entry().entry_id)
    module = fixture.get_home_assistant_voltalis_module()

    fixture.voltalis_server.given_energy_contracts(contracts)
    await fixture.async_refresh_coordinator(module.energy_contract_coordinator)

    assert fixture.get_home_assistant_voltalis_module() is not module
    assert fixture.get_entity_state("sensor.contract_1_3_kva_peak_off_peak_current_tariff").state != STATE_UNAVAILABLE


@pytest.mark.e2e
async def test_no_device_can_be_deleted_when_the_entry_is_not_loaded(fixture: HomeAssistantFixture) -> None:
    """The devices of the account are unknown."""

    entry = fixture.get_config_entry()
    device_entry = _get_device_entry(fixture, "1")
    assert device_entry is not None
    assert await fixture.hass.config_entries.async_unload(entry.entry_id)

    assert not await async_remove_config_entry_device(fixture.hass, entry, device_entry)


@pytest.mark.e2e
@pytest.mark.parametrize(
    "contract_type,has_reloaded", [(EnergyContractTypeEnum.BASE, True), (EnergyContractTypeEnum.PEAK_OFF_PEAK, False)]
)
async def test_a_contract_of_another_type_reloads_the_entry(
    fixture: HomeAssistantFixture, contract_type: EnergyContractTypeEnum, has_reloaded: bool
) -> None:
    """The sensors of a base contract and of a peak/off-peak one are not the same."""

    module = fixture.get_home_assistant_voltalis_module()
    fixture.voltalis_server.given_energy_contracts(
        [EnergyContractBuilder().with_id(2).with_type(contract_type).build()]
    )

    await fixture.async_refresh_coordinator(module.energy_contract_coordinator)

    assert fixture.get_config_entry().state is ConfigEntryState.LOADED
    assert (fixture.get_home_assistant_voltalis_module() is not module) == has_reloaded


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
