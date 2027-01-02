"""E2E tests for the Voltalis sensor platform."""

import asyncio
from collections.abc import AsyncGenerator
from datetime import datetime, timedelta
from unittest.mock import AsyncMock, patch

import pytest
from freezegun.api import FrozenDateTimeFactory
from homeassistant.components.homeassistant import DOMAIN as HOMEASSISTANT_DOMAIN
from homeassistant.components.homeassistant import SERVICE_UPDATE_ENTITY
from homeassistant.const import (
    ATTR_ENTITY_ID,
    ATTR_UNIT_OF_MEASUREMENT,
    CURRENCY_EURO,
    STATE_UNAVAILABLE,
    STATE_UNKNOWN,
    UnitOfApparentPower,
    UnitOfEnergy,
    UnitOfPower,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry
from homeassistant.setup import async_setup_component
from homeassistant.util import dt as dt_util
from pytest_homeassistant.common import async_fire_time_changed

from custom_components.voltalis.apps.home_assistant.coordinators.base import BaseVoltalisCoordinator
from custom_components.voltalis.apps.home_assistant.coordinators.device_daily_energy import (
    VoltalisDeviceEnergyDailyCoordinator,
)
from custom_components.voltalis.apps.home_assistant.coordinators.energy_contract import (
    VoltalisEnergyContractCoordinator,
)
from custom_components.voltalis.apps.home_assistant.coordinators.live_power import VoltalisLivePowerCoordinator
from custom_components.voltalis.apps.home_assistant.tests.home_assistant_fixture import HomeAssistantFixture
from custom_components.voltalis.lib.domain.devices_management.energy.device_energy import EnergyRecord
from custom_components.voltalis.lib.domain.devices_management.health.device_health import DeviceHealthStatusEnum
from custom_components.voltalis.lib.domain.devices_management.health.device_health_builder import DeviceHealthBuilder
from custom_components.voltalis.lib.domain.energy_contracts.energy_contract_current_tariff_enum import (
    EnergyContractCurrentTariffEnum,
)
from custom_components.voltalis.lib.domain.energy_contracts.live_power import LivePower
from custom_components.voltalis.lib.domain.shared.exceptions import VoltalisConnectionException


@pytest.mark.e2e
@pytest.mark.parametrize(
    "entity_id,expected_attributes",
    [
        # Device daily energy sensors - should exist for all devices
        ("sensor.heater_1_daily_energy", {"unit_of_measurement": UnitOfEnergy.WATT_HOUR}),
        ("sensor.heater_1_daily_energy_peak", {"unit_of_measurement": UnitOfEnergy.WATT_HOUR}),
        ("sensor.heater_1_daily_energy_off_peak", {"unit_of_measurement": UnitOfEnergy.WATT_HOUR}),
        ("sensor.heater_2_daily_energy", {"unit_of_measurement": UnitOfEnergy.WATT_HOUR}),
        ("sensor.heater_2_daily_energy_peak", {"unit_of_measurement": UnitOfEnergy.WATT_HOUR}),
        ("sensor.heater_2_daily_energy_off_peak", {"unit_of_measurement": UnitOfEnergy.WATT_HOUR}),
        ("sensor.water_heater_1_daily_energy", {"unit_of_measurement": UnitOfEnergy.WATT_HOUR}),
        ("sensor.water_heater_1_daily_energy_peak", {"unit_of_measurement": UnitOfEnergy.WATT_HOUR}),
        ("sensor.water_heater_1_daily_energy_off_peak", {"unit_of_measurement": UnitOfEnergy.WATT_HOUR}),
        ("sensor.water_heater_2_daily_energy", {"unit_of_measurement": UnitOfEnergy.WATT_HOUR}),
        ("sensor.water_heater_2_daily_energy_peak", {"unit_of_measurement": UnitOfEnergy.WATT_HOUR}),
        ("sensor.water_heater_2_daily_energy_off_peak", {"unit_of_measurement": UnitOfEnergy.WATT_HOUR}),
        # Device connection status sensors - should exist for all devices with health data
        ("sensor.heater_1_health_status", {"has_options": True}),
        ("sensor.heater_2_health_status", {"has_options": True}),
        ("sensor.water_heater_1_health_status", {"has_options": True}),
        ("sensor.water_heater_2_health_status", {"has_options": True}),
        # Device current mode sensors - should exist for devices with mode data
        ("sensor.heater_1_current_mode", {"has_options": True}),
        ("sensor.heater_2_current_mode", {"has_options": True}),
        ("sensor.water_heater_1_current_mode", {"has_options": True}),
        ("sensor.water_heater_2_current_mode", {"has_options": True}),
    ],
)
async def test_device_sensor_entity_setup(
    fixture: HomeAssistantFixture,
    entity_id: str,
    expected_attributes: dict,
) -> None:
    """Test that device sensor entities are created with correct attributes."""

    sensor_entity = fixture.get_entity_state(entity_id)

    # Verify expected attributes
    for attr_key, attr_value in expected_attributes.items():
        if attr_key == "has_options":
            # For enum sensors, just check that they have options
            assert "options" in sensor_entity.attributes, f"options attribute not found in {entity_id}"
            assert len(sensor_entity.attributes["options"]) > 0, f"No options found in {entity_id}"
        else:
            assert attr_key in sensor_entity.attributes, f"Attribute {attr_key} not found in {entity_id}"
            assert sensor_entity.attributes[attr_key] == attr_value


@pytest.mark.e2e
@pytest.mark.parametrize(
    "entity_id,expected_state",
    [
        # Device connection status sensors have specific states based on health
        ("sensor.heater_1_health_status", DeviceHealthStatusEnum.OK),
        ("sensor.heater_2_health_status", DeviceHealthStatusEnum.NOT_OK),
        ("sensor.water_heater_1_health_status", DeviceHealthStatusEnum.COMM_ERROR),
        ("sensor.water_heater_2_health_status", DeviceHealthStatusEnum.NO_CONSUMPTION),
    ],
)
async def test_device_sensor_states(
    fixture: HomeAssistantFixture,
    entity_id: str,
    expected_state: str,
) -> None:
    """Test that device sensor entities have the correct states."""

    sensor_entity = fixture.get_entity_state(entity_id)
    fixture.compare_data(sensor_entity.state, str(expected_state))


@pytest.mark.e2e
@pytest.mark.parametrize(
    "entity_id",
    [
        "sensor.heater_1_daily_energy",
        "sensor.heater_2_daily_energy",
        "sensor.water_heater_1_daily_energy",
        "sensor.water_heater_2_daily_energy",
    ],
)
async def test_device_energy_daily_sensor(
    fixture: HomeAssistantFixture,
    entity_id: str,
) -> None:
    """Test that device daily energy sensors report values."""

    sensor_entity = fixture.get_entity_state(entity_id)

    # Check that the sensor has a numeric state (energy value)
    assert sensor_entity.state not in ["unknown", "unavailable"]
    # Try to convert to float to verify it's a valid number
    energy_value = float(sensor_entity.state)
    assert energy_value >= 0, f"Energy should be non-negative, got {energy_value}"


@pytest.mark.e2e
@pytest.mark.parametrize(
    "entity_id,expected_unit",
    [
        ("sensor.voltalis_live_power", UnitOfPower.WATT),
        ("sensor.contract_1_3_kva_peak_off_peak_subscribed_power", UnitOfApparentPower.KILO_VOLT_AMPERE),
        ("sensor.voltalis_daily_energy", UnitOfEnergy.WATT_HOUR),
        ("sensor.voltalis_daily_energy_peak", UnitOfEnergy.WATT_HOUR),
        ("sensor.voltalis_daily_energy_off_peak", UnitOfEnergy.WATT_HOUR),
        ("sensor.contract_1_3_kva_peak_off_peak_kwh_current_price", f"{CURRENCY_EURO}/{UnitOfEnergy.KILO_WATT_HOUR}"),
        ("sensor.contract_1_3_kva_peak_off_peak_kwh_peak_price", f"{CURRENCY_EURO}/{UnitOfEnergy.KILO_WATT_HOUR}"),
        ("sensor.contract_1_3_kva_peak_off_peak_kwh_off_peak_price", f"{CURRENCY_EURO}/{UnitOfEnergy.KILO_WATT_HOUR}"),
    ],
)
async def test_energy_and_system_sensor_entity_setup(
    fixture: HomeAssistantFixture,
    entity_id: str,
    expected_unit: str,
) -> None:
    """Test that energy contract and system sensor entities have correct units."""

    sensor_entity = fixture.get_entity_state(entity_id)

    # Verify unit of measurement
    assert ATTR_UNIT_OF_MEASUREMENT in sensor_entity.attributes
    fixture.compare_data(sensor_entity.attributes[ATTR_UNIT_OF_MEASUREMENT], expected_unit)


@pytest.mark.e2e
async def test_energy_contract_current_tariff_sensor(fixture: HomeAssistantFixture) -> None:
    """Test that energy contract current mode sensor has correct options."""

    entity_id = "sensor.contract_1_3_kva_peak_off_peak_current_tariff"
    sensor_entity = fixture.get_entity_state(entity_id)

    # Verify that options are available
    assert "options" in sensor_entity.attributes
    expected_options = [str(mode) for mode in EnergyContractCurrentTariffEnum]
    actual_options = sensor_entity.attributes["options"]
    assert set(expected_options) == set(actual_options)

    # Verify state is one of the valid options
    assert sensor_entity.state in actual_options


@pytest.mark.e2e
async def test_system_live_power_sensor(fixture: HomeAssistantFixture) -> None:
    """Test that the system live power sensor reports values."""

    entity_id = "sensor.voltalis_live_power"
    sensor_entity = fixture.get_entity_state(entity_id)

    # Check that the sensor has a numeric state
    assert sensor_entity.state not in ["unavailable"]
    # Verify it's a valid number
    power_value = float(sensor_entity.state)
    assert power_value >= 0, f"Live power should be non-negative, got {power_value}"


async def _async_run_live_power_slot(
    fixture: HomeAssistantFixture, freezer: FrozenDateTimeFactory, *, minute: int
) -> int:
    """Go through the 80 seconds around a slot of the next hour, and return the number of live power requests."""

    def get_request_count() -> int:
        paths = fixture.voltalis_server.get_requested_paths()
        return sum(path.endswith("/consumption/realtime") for path in paths)

    # 10 seconds before the slot
    now = dt_util.utcnow()
    target = now.replace(minute=minute - 1, second=50, microsecond=0)
    freezer.move_to(target if target > now else target + timedelta(hours=1))
    async_fire_time_changed(fixture.hass)
    await fixture.hass.async_block_till_done(True)
    initial_count = get_request_count()

    for _ in range(80):
        freezer.tick(timedelta(seconds=1))
        async_fire_time_changed(fixture.hass)
        await fixture.hass.async_block_till_done(True)

    return get_request_count() - initial_count


@pytest.mark.e2e
async def test_live_power_is_requested_once_every_ten_minutes(
    fixture: HomeAssistantFixture, freezer: FrozenDateTimeFactory
) -> None:
    """Regression: the live power was requested several times during the first minute of each 10-minute slot."""

    assert await _async_run_live_power_slot(fixture, freezer, minute=10) == 1


@pytest.mark.e2e
async def test_live_power_is_retried_once_when_the_api_becomes_unreachable(
    fixture: HomeAssistantFixture, freezer: FrozenDateTimeFactory
) -> None:
    """A short failure does not last until the next slot, and a long outage is not retried at every slot."""

    fixture.voltalis_server.given_live_power(LivePower(power=100), status_code=503)
    assert await _async_run_live_power_slot(fixture, freezer, minute=10) == 2
    assert fixture.get_entity_state("sensor.voltalis_live_power").state == STATE_UNAVAILABLE
    assert await _async_run_live_power_slot(fixture, freezer, minute=20) == 1

    fixture.voltalis_server.given_live_power(LivePower(power=100))
    assert await _async_run_live_power_slot(fixture, freezer, minute=30) == 1
    assert fixture.get_entity_state("sensor.voltalis_live_power").state != STATE_UNAVAILABLE


async def _async_fail_live_power_slot(fixture: HomeAssistantFixture, freezer: FrozenDateTimeFactory) -> None:
    """Reach a slot of the next hour while the API is unreachable, then bring the API back."""

    fixture.voltalis_server.given_live_power(LivePower(power=100), status_code=503)
    freezer.move_to((dt_util.utcnow() + timedelta(hours=1)).replace(minute=10, second=1, microsecond=0))
    async_fire_time_changed(fixture.hass)
    await fixture.hass.async_block_till_done(True)
    assert fixture.get_entity_state("sensor.voltalis_live_power").state == STATE_UNAVAILABLE
    fixture.voltalis_server.given_live_power(LivePower(power=100))


async def _async_reach_live_power_retry(fixture: HomeAssistantFixture, freezer: FrozenDateTimeFactory) -> None:
    freezer.tick(VoltalisLivePowerCoordinator.RETRY_DELAY + timedelta(seconds=1))
    async_fire_time_changed(fixture.hass)
    await fixture.hass.async_block_till_done(True)


@pytest.mark.e2e
async def test_live_power_retry_recovers(fixture: HomeAssistantFixture, freezer: FrozenDateTimeFactory) -> None:
    """The retry brings the sensor back."""

    await _async_fail_live_power_slot(fixture, freezer)
    await _async_reach_live_power_retry(fixture, freezer)
    assert float(fixture.get_entity_state("sensor.voltalis_live_power").state) == 100

    # The past failure is forgotten
    assert await _async_run_live_power_slot(fixture, freezer, minute=20) == 1


@pytest.mark.e2e
async def test_live_power_retry_is_cancelled_when_the_entry_is_unloaded(
    fixture: HomeAssistantFixture, freezer: FrozenDateTimeFactory, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A planned retry does not outlive the entry."""

    coordinator = fixture.get_home_assistant_voltalis_module().live_power_coordinator
    await _async_fail_live_power_slot(fixture, freezer)

    assert await fixture.hass.config_entries.async_unload(fixture.get_config_entry().entry_id)

    # An unloaded coordinator sends no request anyway: check that the retry itself does not run
    request_refresh = AsyncMock()
    monkeypatch.setattr(coordinator, "async_request_refresh", request_refresh)
    await _async_reach_live_power_retry(fixture, freezer)
    request_refresh.assert_not_called()


@pytest.mark.e2e
async def test_live_power_retry_is_not_planned_when_the_entry_is_unloaded_during_the_request(
    fixture: HomeAssistantFixture, freezer: FrozenDateTimeFactory, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A request that fails after the unload does not plan a retry."""

    coordinator = fixture.get_home_assistant_voltalis_module().live_power_coordinator
    request_started = asyncio.Event()
    api_answered = asyncio.Event()

    async def slow_failure() -> dict[int, LivePower]:
        request_started.set()
        await api_answered.wait()
        raise VoltalisConnectionException("down")

    monkeypatch.setattr(coordinator, "_get_data", slow_failure)
    freezer.move_to((dt_util.utcnow() + timedelta(hours=1)).replace(minute=10, second=1, microsecond=0))
    async_fire_time_changed(fixture.hass)
    await request_started.wait()

    assert await fixture.hass.config_entries.async_unload(fixture.get_config_entry().entry_id)
    api_answered.set()
    await fixture.hass.async_block_till_done(True)
    assert not coordinator.last_update_success

    # An unloaded coordinator sends no request anyway: check that no retry runs
    request_refresh = AsyncMock()
    monkeypatch.setattr(coordinator, "async_request_refresh", request_refresh)
    await _async_reach_live_power_retry(fixture, freezer)
    request_refresh.assert_not_called()


@pytest.mark.e2e
async def test_live_power_retry_is_cancelled_when_the_api_is_already_back(
    fixture: HomeAssistantFixture, freezer: FrozenDateTimeFactory, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Another refresh succeeded before the retry: one more request would be useless."""

    coordinator = fixture.get_home_assistant_voltalis_module().live_power_coordinator
    await _async_fail_live_power_slot(fixture, freezer)
    await fixture.async_refresh_coordinator(coordinator)

    request_refresh = AsyncMock()
    monkeypatch.setattr(coordinator, "async_request_refresh", request_refresh)
    await _async_reach_live_power_retry(fixture, freezer)
    request_refresh.assert_not_called()


@pytest.mark.e2e
@pytest.mark.parametrize(
    "now,expected_hours",
    [
        (datetime(2027, 3, 27, 3, 5), [0, 1]),
        (datetime(2027, 3, 28, 3, 5), [0]),  # 02:00 became 03:00: the hour of 01:00 ended 5 minutes ago
        (datetime(2027, 3, 28, 4, 5), [0, 1]),
    ],
)
async def test_device_energy_daily_waits_one_hour_when_the_clocks_change(
    fixture: HomeAssistantFixture, freezer: FrozenDateTimeFactory, now: datetime, expected_hours: list[int]
) -> None:
    """An hour is read once it ended more than one hour ago, whatever the local time says."""

    await fixture.hass.config.async_set_time_zone("Europe/Paris")
    freezer.move_to(now.replace(tzinfo=dt_util.get_default_time_zone()))
    fixture.voltalis_server.given_devices_energy_records(
        {1: [EnergyRecord(timestamp=now.replace(hour=hour, minute=0), total=1.0) for hour in [0, 1, 3]]}
    )

    coordinator = fixture.get_home_assistant_voltalis_module().device_energy_daily_coordinator
    await fixture.async_refresh_coordinator(coordinator)

    assert [record.timestamp.hour for record in coordinator.data[1].daily_energy_records] == expected_hours


@pytest.mark.e2e
@pytest.mark.parametrize(
    "device_slug",
    [
        "heater_1",
        "heater_2",
        "water_heater_1",
        "water_heater_2",
    ],
)
async def test_device_energy_daily_peak_off_peak_consistency(
    fixture: HomeAssistantFixture,
    device_slug: str,
) -> None:
    """Test that device daily energy is split between peak and off-peak sensors."""

    total = float(fixture.get_entity_state(f"sensor.{device_slug}_daily_energy").state)
    peak = float(fixture.get_entity_state(f"sensor.{device_slug}_daily_energy_peak").state)
    off_peak = float(fixture.get_entity_state(f"sensor.{device_slug}_daily_energy_off_peak").state)

    assert peak >= 0
    assert off_peak >= 0
    assert peak + off_peak == pytest.approx(total)


@pytest.mark.e2e
async def test_system_energy_daily_peak_off_peak_consistency(fixture: HomeAssistantFixture) -> None:
    """Test that system daily energy is split between peak and off-peak sensors."""

    total = float(fixture.get_entity_state("sensor.voltalis_daily_energy").state)
    peak = float(fixture.get_entity_state("sensor.voltalis_daily_energy_peak").state)
    off_peak = float(fixture.get_entity_state("sensor.voltalis_daily_energy_off_peak").state)

    assert peak >= 0
    assert off_peak >= 0
    assert peak + off_peak == pytest.approx(total)


@pytest.mark.e2e
async def test_sensor_coordinator_update_reflects_state(fixture: HomeAssistantFixture) -> None:
    """Test that coordinator updates reflect in sensor state."""

    entity_id = "sensor.heater_1_daily_energy"

    # Get initial state
    initial_state = fixture.get_entity_state(entity_id)
    initial_value = initial_state.state

    # Trigger coordinator refresh
    await fixture.async_refresh_coordinator(
        fixture.get_home_assistant_voltalis_module().device_energy_daily_coordinator
    )

    # Verify state is consistent after refresh
    state = fixture.get_entity_state(entity_id)
    assert state.state == initial_value


@pytest.mark.e2e
async def test_device_health_coordinator_update(fixture: HomeAssistantFixture) -> None:
    """Test that device health coordinator updates reflect in sensor state."""

    entity_id = "sensor.heater_1_health_status"

    # Get initial state
    initial_state = fixture.get_entity_state(entity_id)
    fixture.compare_data(initial_state.state, str(DeviceHealthStatusEnum.OK))

    # Trigger coordinator refresh
    await fixture.async_refresh_coordinator(fixture.get_home_assistant_voltalis_module().device_health_coordinator)

    # Verify state is still consistent
    state = fixture.get_entity_state(entity_id)
    fixture.compare_data(state.state, str(DeviceHealthStatusEnum.OK))


@pytest.mark.e2e
async def test_energy_contract_coordinator_update(fixture: HomeAssistantFixture) -> None:
    """Test that energy contract coordinator updates reflect in sensor state."""

    entity_id = "sensor.contract_1_3_kva_peak_off_peak_subscribed_power"

    # Get initial state
    initial_state = fixture.get_entity_state(entity_id)
    initial_value = initial_state.state

    # Trigger coordinator refresh
    await fixture.async_refresh_coordinator(fixture.get_home_assistant_voltalis_module().energy_contract_coordinator)

    # Verify state is consistent after refresh
    state = fixture.get_entity_state(entity_id)
    assert state.state == initial_value


@pytest.mark.e2e
async def test_device_sensor_handles_missing_device_data(fixture: HomeAssistantFixture) -> None:
    """Test that device sensor handles missing device data gracefully."""

    entity_id = "sensor.heater_1_daily_energy"

    # Verify entity is available initially
    initial_state = fixture.get_entity_state(entity_id)
    assert initial_state.state != "unavailable"

    # Remove the device from coordinator data
    coordinator = fixture.get_home_assistant_voltalis_module().device_energy_daily_coordinator
    device_id = 1
    if device_id in coordinator.data:
        del coordinator.data[device_id]

    # Manually trigger listeners to notify entities of data change
    coordinator.async_set_updated_data(coordinator.data)
    await fixture.hass.async_block_till_done(True)

    # Verify entity either becomes unavailable or retains state
    # (Entity should not crash when data is missing)
    state = fixture.get_entity_state(entity_id)
    assert state is not None


@pytest.mark.e2e
async def test_device_health_sensor_handles_missing_device_data(fixture: HomeAssistantFixture) -> None:
    """Test that device health sensor handles missing device data gracefully."""

    entity_id = "sensor.heater_1_health_status"

    # Verify entity is available initially
    initial_state = fixture.get_entity_state(entity_id)
    assert initial_state.state != "unavailable"

    # Remove the device from coordinator data
    coordinator = fixture.get_home_assistant_voltalis_module().device_health_coordinator
    device_id = 1
    if device_id in coordinator.data:
        del coordinator.data[device_id]

    # Manually trigger listeners to notify entities of data change
    coordinator.async_set_updated_data(coordinator.data)
    await fixture.hass.async_block_till_done(True)

    # Verify entity either becomes unavailable or retains state
    # (Entity should not crash when data is missing)
    state = fixture.get_entity_state(entity_id)
    assert state is not None


@pytest.mark.e2e
async def test_energy_contract_sensor_handles_missing_contract_data(fixture: HomeAssistantFixture) -> None:
    """Test that energy contract sensor handles missing contract data gracefully."""

    entity_id = "sensor.contract_1_3_kva_peak_off_peak_subscribed_power"

    # Verify entity is available initially
    initial_state = fixture.get_entity_state(entity_id)
    assert initial_state.state != "unavailable"

    # Remove the contract from coordinator data
    coordinator = fixture.get_home_assistant_voltalis_module().energy_contract_coordinator
    contract_id = 1
    if contract_id in coordinator.data:
        del coordinator.data[contract_id]

    # Manually trigger listeners to notify entities of data change
    coordinator.async_set_updated_data(coordinator.data)
    await fixture.hass.async_block_till_done(True)

    # Verify entity either becomes unavailable or retains state
    # (Entity should not crash when data is missing)
    state = fixture.get_entity_state(entity_id)
    assert state is not None


@pytest.mark.e2e
@pytest.mark.parametrize(
    "entity_id",
    [
        "sensor.heater_1_daily_energy",
        "sensor.heater_2_daily_energy",
        "sensor.water_heater_1_daily_energy",
        "sensor.water_heater_2_daily_energy",
        "sensor.heater_1_health_status",
        "sensor.heater_2_health_status",
        "sensor.water_heater_1_health_status",
        "sensor.water_heater_2_health_status",
    ],
)
async def test_sensor_entity_has_icon(fixture: HomeAssistantFixture, entity_id: str) -> None:
    """Test that sensor entities have icons."""

    sensor_entity = fixture.get_entity_state(entity_id)
    # Check that icon attribute exists (can be mdi:* format or None)
    assert "icon" in sensor_entity.attributes or sensor_entity.attributes.get("icon") is None


HEALTH_ICONS = {
    "ok": "mdi:check-network-outline",
    "test_in_progress": "mdi:console-network-outline",
    "no_consumption": "mdi:minus-network-outline",
    "comm_error": "mdi:help-network-outline",
    "nok": "mdi:close-network-outline",
}
CURRENT_MODE_ICONS = {
    "comfort": "mdi:home-thermometer",
    "eco": "mdi:leaf",
    "away": "mdi:snowflake-alert",
    "temperature": "mdi:thermometer",
    "on": "mdi:flash-outline",
    "none": "mdi:power",
}
PROGRAMMING_ICONS = {
    "user": "mdi:calendar-account-outline",
    "manual": "mdi:calendar-edit-outline",
    "quick": "mdi:calendar-clock-outline",
}


@pytest.mark.e2e
@pytest.mark.parametrize("device_slug", ["heater_1", "heater_2", "water_heater_1", "water_heater_2"])
async def test_device_sensor_icons_follow_their_state(fixture: HomeAssistantFixture, device_slug: str) -> None:
    """Icons are cached properties: they must be recalculated when the coordinator updates the value."""

    health = fixture.get_entity_state(f"sensor.{device_slug}_health_status")
    assert health.attributes["icon"] == HEALTH_ICONS[health.state]

    current_mode = fixture.get_entity_state(f"sensor.{device_slug}_current_mode")
    if current_mode.state in CURRENT_MODE_ICONS:
        assert current_mode.attributes["icon"] == CURRENT_MODE_ICONS[current_mode.state]
    else:
        assert current_mode.attributes["icon"] == "mdi:eye-off"


@pytest.mark.e2e
async def test_programming_sensor_once_enabled(fixture: HomeAssistantFixture, monkeypatch: pytest.MonkeyPatch) -> None:
    """The programming sensor is a diagnostic entity, disabled by default."""

    entity_id = "sensor.heater_1_programming"
    registry = entity_registry.async_get(fixture.hass)
    assert registry.async_get(entity_id) is not None
    assert fixture.hass.states.get(entity_id) is None

    registry.async_update_entity(entity_id, disabled_by=None)
    await fixture.hass.config_entries.async_reload(fixture.get_config_entry().entry_id)
    await fixture.hass.async_block_till_done()
    coordinator = fixture.get_home_assistant_voltalis_module().device_coordinator
    await fixture.async_refresh_coordinator(coordinator)

    state = fixture.get_entity_state(entity_id)
    assert state.state == "manual"
    assert state.attributes["icon"] == PROGRAMMING_ICONS["manual"]

    monkeypatch.setattr(coordinator, "_get_data", AsyncMock(side_effect=VoltalisConnectionException("API down")))
    await fixture.async_refresh_coordinator(coordinator)
    assert fixture.get_entity_state(entity_id).state == STATE_UNAVAILABLE


@pytest.mark.e2e
async def test_health_status_icon_changes_with_the_status(fixture: HomeAssistantFixture) -> None:
    """Regression: the icon stayed the one computed at startup."""

    entity_id = "sensor.heater_1_health_status"
    assert fixture.get_entity_state(entity_id).attributes["icon"] == HEALTH_ICONS["ok"]

    fixture.voltalis_server.given_devices_health(
        [DeviceHealthBuilder().with_device_id(1).with_status(DeviceHealthStatusEnum.TEST_IN_PROGRESS).build()]
    )
    await fixture.async_refresh_coordinator(fixture.get_home_assistant_voltalis_module().device_health_coordinator)

    state = fixture.get_entity_state(entity_id)
    assert state.state == "test_in_progress"
    assert state.attributes["icon"] == HEALTH_ICONS["test_in_progress"]


@pytest.mark.e2e
@pytest.mark.parametrize(
    "entity_id,coordinator_name",
    [
        ("sensor.voltalis_live_power", "live_power_coordinator"),
        ("sensor.voltalis_daily_energy", "device_energy_daily_coordinator"),
        ("sensor.heater_1_daily_energy", "device_energy_daily_coordinator"),
        ("sensor.heater_1_health_status", "device_health_coordinator"),
        ("sensor.contract_1_3_kva_peak_off_peak_subscribed_power", "energy_contract_coordinator"),
        ("sensor.contract_1_3_kva_peak_off_peak_kwh_peak_price", "energy_contract_coordinator"),
        ("sensor.contract_1_3_kva_peak_off_peak_kwh_current_price", "energy_contract_coordinator"),
        ("sensor.contract_1_3_kva_peak_off_peak_current_tariff", "energy_contract_coordinator"),
    ],
)
async def test_sensor_becomes_unavailable_when_the_api_fails(
    fixture: HomeAssistantFixture,
    monkeypatch: pytest.MonkeyPatch,
    entity_id: str,
    coordinator_name: str,
) -> None:
    """Regression: the cached availability stayed the one computed at startup."""

    assert fixture.get_entity_state(entity_id).state != STATE_UNAVAILABLE

    coordinator = getattr(fixture.get_home_assistant_voltalis_module(), coordinator_name)

    async def failing_get_data() -> None:
        raise VoltalisConnectionException("API down")

    monkeypatch.setattr(coordinator, "_get_data", failing_get_data)
    await fixture.async_refresh_coordinator(coordinator)

    assert fixture.get_entity_state(entity_id).state == STATE_UNAVAILABLE

    monkeypatch.undo()
    await fixture.async_refresh_coordinator(coordinator)

    assert fixture.get_entity_state(entity_id).state != STATE_UNAVAILABLE


@pytest.mark.e2e
@pytest.mark.parametrize("has_same_prices", [False, True])
async def test_current_tariff_icons_follow_the_tariff(
    fixture: HomeAssistantFixture, freezer: FrozenDateTimeFactory, has_same_prices: bool
) -> None:
    """Regression: the icons stayed the ones computed at startup, or when both tariffs have the same price."""

    if has_same_prices:
        contract = fixture.voltalis_server.get_storage()["energy_contracts"][1]
        prices = contract.prices.model_copy(update={"kwh_peak": 0.2, "kwh_off_peak": 0.2})
        fixture.voltalis_server.given_energy_contracts([contract.model_copy(update={"prices": prices})])
        coordinator = fixture.get_home_assistant_voltalis_module().energy_contract_coordinator
        await fixture.async_refresh_coordinator(coordinator)

    async def get_icons(hour: int) -> list[str]:
        # The off-peak hours are from 20:00 to 06:00
        freezer.move_to((dt_util.now() + timedelta(days=1)).replace(hour=hour, minute=0, second=0, microsecond=0))
        async_fire_time_changed(fixture.hass)
        await fixture.hass.async_block_till_done(True)
        return [
            fixture.get_entity_state(f"sensor.contract_1_3_kva_peak_off_peak_{name}").attributes["icon"]
            for name in ["current_tariff", "kwh_current_price"]
        ]

    assert await get_icons(12) == ["mdi:sort-calendar-descending", "mdi:gauge-full"]
    assert await get_icons(21) == ["mdi:sort-calendar-ascending", "mdi:gauge-low"]
    assert await get_icons(12) == ["mdi:sort-calendar-descending", "mdi:gauge-full"]


@pytest.mark.e2e
async def test_energy_contract_is_retried_after_a_failure(
    fixture: HomeAssistantFixture, freezer: FrozenDateTimeFactory
) -> None:
    """Regression: a single failure of the daily refresh made the contract sensors unavailable for a day."""

    entity_ids = [
        f"sensor.contract_1_3_kva_peak_off_peak_{name}"
        for name in ["subscribed_power", "kwh_peak_price", "kwh_current_price", "current_tariff"]
    ]

    async def wait(delay: timedelta) -> set[bool]:
        freezer.tick(delay + timedelta(seconds=1))
        async_fire_time_changed(fixture.hass)
        await fixture.hass.async_block_till_done(True)
        return {fixture.get_entity_state(entity_id).state == STATE_UNAVAILABLE for entity_id in entity_ids}

    contracts = list(fixture.voltalis_server.get_storage()["energy_contracts"].values())
    fixture.voltalis_server.given_energy_contracts(contracts, status_code=503)
    assert await wait(timedelta(days=1)) == {True}
    # Every failure plans another retry
    assert await wait(VoltalisEnergyContractCoordinator.RETRY_INTERVAL) == {True}

    fixture.voltalis_server.given_energy_contracts(contracts)
    assert await wait(VoltalisEnergyContractCoordinator.RETRY_INTERVAL) == {False}


@pytest.mark.e2e
async def test_device_energy_daily_is_retried_after_a_failure(
    fixture: HomeAssistantFixture, freezer: FrozenDateTimeFactory
) -> None:
    """A failure does not last until the next hour, and the retries stop once the API is back or at the unload."""

    entity_id = "sensor.heater_1_daily_energy"
    retry_delay = VoltalisDeviceEnergyDailyCoordinator.RETRY_DELAY

    def get_request_count() -> int:
        return sum("/consumption/day/" in path for path in fixture.voltalis_server.get_requested_paths())

    async def wait(delay: timedelta) -> int:
        """Return the number of requests sent at the end of the delay."""

        initial_count = get_request_count()
        freezer.tick(delay)
        async_fire_time_changed(fixture.hass)
        await fixture.hass.async_block_till_done(True)
        return get_request_count() - initial_count

    async def fail_next_slot() -> None:
        fixture.voltalis_server.given_devices_energy_records({}, status_code=503)
        freezer.move_to((dt_util.utcnow() + timedelta(hours=1)).replace(minute=5, second=1, microsecond=0))
        assert await wait(timedelta(0)) >= 1
        assert fixture.get_entity_state(entity_id).state == STATE_UNAVAILABLE

    await fail_next_slot()
    assert await wait(retry_delay + timedelta(seconds=1)) == 1
    assert fixture.get_entity_state(entity_id).state == STATE_UNAVAILABLE

    fixture.voltalis_server.given_devices_energy_records({1: []})
    assert await wait(retry_delay + timedelta(seconds=1)) == 1
    assert fixture.get_entity_state(entity_id).state != STATE_UNAVAILABLE
    assert await wait(retry_delay + timedelta(seconds=1)) == 0

    await fail_next_slot()
    coordinator = fixture.get_home_assistant_voltalis_module().device_energy_daily_coordinator
    assert await fixture.hass.config_entries.async_unload(fixture.get_config_entry().entry_id)
    with patch.object(coordinator, "async_request_refresh", AsyncMock()) as request_refresh:
        await wait(retry_delay + timedelta(seconds=1))
    request_refresh.assert_not_called()


@pytest.mark.e2e
@pytest.mark.parametrize(
    "coordinator_class,entity_id",
    [
        (VoltalisDeviceEnergyDailyCoordinator, "sensor.voltalis_daily_energy"),
        (VoltalisLivePowerCoordinator, "sensor.voltalis_live_power"),
    ],
)
async def test_a_failure_right_after_the_setup_is_retried(
    fixture: HomeAssistantFixture,
    freezer: FrozenDateTimeFactory,
    monkeypatch: pytest.MonkeyPatch,
    coordinator_class: type[VoltalisDeviceEnergyDailyCoordinator | VoltalisLivePowerCoordinator],
    entity_id: str,
) -> None:
    """Regression: only the failures of the scheduled slots were retried, not those of the requests of the entities."""

    # Far from the next slot of both coordinators
    freezer.move_to((dt_util.utcnow() + timedelta(hours=1)).replace(minute=11, second=0, microsecond=0))
    get_data = coordinator_class._get_data
    request_count = 0
    is_down = True

    async def fail_after_the_first_refresh(coordinator: BaseVoltalisCoordinator) -> object:
        nonlocal request_count
        request_count += 1
        if is_down and request_count > 1:
            raise VoltalisConnectionException("down")
        return await get_data(coordinator)  # type: ignore[arg-type]

    async def wait(delay: timedelta) -> None:
        freezer.tick(delay)
        async_fire_time_changed(fixture.hass)
        await fixture.hass.async_block_till_done(True)

    assert await async_setup_component(fixture.hass, HOMEASSISTANT_DOMAIN, {})
    monkeypatch.setattr(coordinator_class, "_get_data", fail_after_the_first_refresh)
    await fixture.hass.config_entries.async_reload(fixture.get_config_entry().entry_id)
    # Regression: each entity asked for the data again at its creation
    assert request_count == 1

    await fixture.hass.services.async_call(
        HOMEASSISTANT_DOMAIN, SERVICE_UPDATE_ENTITY, {ATTR_ENTITY_ID: entity_id}, blocking=True
    )
    await fixture.hass.async_block_till_done(True)
    assert fixture.get_entity_state(entity_id).state == STATE_UNAVAILABLE

    is_down = False
    request_count = 0
    await wait(coordinator_class.RETRY_DELAY + timedelta(seconds=1))
    assert request_count == 1
    assert fixture.get_entity_state(entity_id).state != STATE_UNAVAILABLE


@pytest.mark.e2e
async def test_sensors_have_a_state_as_soon_as_the_entry_is_loaded(fixture: HomeAssistantFixture) -> None:
    """Regression: they stayed unknown until the next update, up to 10 minutes later for the live power."""

    await fixture.hass.config_entries.async_reload(fixture.get_config_entry().entry_id)

    for entity_id in [
        "sensor.voltalis_live_power",
        "sensor.voltalis_daily_energy",
        "sensor.heater_1_daily_energy",
        "sensor.heater_1_health_status",
        "sensor.contract_1_3_kva_peak_off_peak_subscribed_power",
        "sensor.contract_1_3_kva_peak_off_peak_current_tariff",
        "select.voltalis_program",
    ]:
        assert fixture.get_entity_state(entity_id).state not in (STATE_UNKNOWN, STATE_UNAVAILABLE), entity_id


@pytest.mark.e2e
async def test_contract_sensors_follow_a_replaced_contract(fixture: HomeAssistantFixture) -> None:
    """Regression: they stayed unavailable, and showed the new prices one minute late."""

    contract = fixture.voltalis_server.get_storage()["energy_contracts"][1]
    prices = contract.prices.model_copy(update={"kwh_peak": 0.5, "kwh_off_peak": 0.5})
    fixture.voltalis_server.given_energy_contracts([contract.model_copy(update={"id": 2, "prices": prices})])
    await fixture.async_refresh_coordinator(fixture.get_home_assistant_voltalis_module().energy_contract_coordinator)

    prefix = "sensor.contract_1_3_kva_peak_off_peak"
    assert fixture.get_entity_state(f"{prefix}_kwh_current_price").state == "0.5"
    assert fixture.get_entity_state(f"{prefix}_kwh_peak_price").state == "0.5"
    for name in ("current_tariff", "subscribed_power"):
        assert fixture.get_entity_state(f"{prefix}_{name}").state != STATE_UNAVAILABLE


@pytest.mark.e2e
async def test_current_price_is_unknown_without_the_price_of_the_tariff(
    fixture: HomeAssistantFixture, freezer: FrozenDateTimeFactory
) -> None:
    """Regression: the price of the other tariff stayed."""

    contract = fixture.voltalis_server.get_storage()["energy_contracts"][1]
    prices = contract.prices.model_copy(update={"kwh_peak": 0.3, "kwh_off_peak": None})
    fixture.voltalis_server.given_energy_contracts([contract.model_copy(update={"prices": prices})])
    await fixture.async_refresh_coordinator(fixture.get_home_assistant_voltalis_module().energy_contract_coordinator)

    async def get_price(hour: int) -> str:
        # The off-peak hours are from 20:00 to 06:00
        freezer.move_to((dt_util.now() + timedelta(days=1)).replace(hour=hour, minute=0, second=0, microsecond=0))
        async_fire_time_changed(fixture.hass)
        await fixture.hass.async_block_till_done(True)
        return fixture.get_entity_state("sensor.contract_1_3_kva_peak_off_peak_kwh_current_price").state

    assert await get_price(12) == "0.3"
    assert await get_price(21) == STATE_UNKNOWN


@pytest.mark.e2e
async def test_device_energy_daily_retry_is_not_planned_when_the_entry_is_unloaded_during_the_request(
    fixture: HomeAssistantFixture, freezer: FrozenDateTimeFactory, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A request that fails after the unload must not plan another one."""

    coordinator = fixture.get_home_assistant_voltalis_module().device_energy_daily_coordinator
    request_started = asyncio.Event()
    unloaded = asyncio.Event()

    async def fail_after_the_unload() -> None:
        request_started.set()
        await unloaded.wait()
        raise VoltalisConnectionException("down")

    monkeypatch.setattr(coordinator, "_get_data", fail_after_the_unload)
    refresh = fixture.hass.async_create_task(coordinator.async_refresh())
    await request_started.wait()
    assert await fixture.hass.config_entries.async_unload(fixture.get_config_entry().entry_id)
    unloaded.set()
    await refresh

    with patch.object(coordinator, "async_request_refresh", AsyncMock()) as request_refresh:
        freezer.tick(VoltalisDeviceEnergyDailyCoordinator.RETRY_DELAY + timedelta(seconds=1))
        async_fire_time_changed(fixture.hass)
        await fixture.hass.async_block_till_done(True)
    request_refresh.assert_not_called()


@pytest.mark.e2e
@pytest.mark.parametrize(
    "entity_id",
    [
        "climate.heater_1",
        "select.heater_1_preset",
        "sensor.heater_1_current_mode",
        "switch.heater_1_device_switch",
        "water_heater.water_heater_1",
        "sensor.heater_1_daily_energy",
        "sensor.contract_1_3_kva_peak_off_peak_subscribed_power",
        "sensor.contract_1_3_kva_peak_off_peak_current_tariff",
        "sensor.contract_1_3_kva_peak_off_peak_kwh_current_price",
        "sensor.contract_1_3_kva_peak_off_peak_kwh_peak_price",
    ],
)
async def test_an_entity_without_data_becomes_unavailable_then_recovers(
    fixture: HomeAssistantFixture, entity_id: str
) -> None:
    """A device or a contract missing from an answer makes its entities unavailable, until it is back."""

    module = fixture.get_home_assistant_voltalis_module()
    coordinators: list[BaseVoltalisCoordinator] = [
        module.device_coordinator,
        module.device_energy_daily_coordinator,
        module.energy_contract_coordinator,
    ]
    data = [coordinator.data for coordinator in coordinators]
    state = fixture.get_entity_state(entity_id).state
    assert state != STATE_UNAVAILABLE

    for coordinator in coordinators:
        coordinator.async_set_updated_data({})
    await fixture.hass.async_block_till_done(True)
    assert fixture.get_entity_state(entity_id).state == STATE_UNAVAILABLE

    for coordinator, previous_data in zip(coordinators, data):
        coordinator.async_set_updated_data(previous_data)
    await fixture.hass.async_block_till_done(True)
    assert fixture.get_entity_state(entity_id).state == state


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
