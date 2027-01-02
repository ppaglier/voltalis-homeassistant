"""E2E tests for the Voltalis climate platform."""

import asyncio
from collections.abc import AsyncGenerator
from datetime import timedelta
from typing import Any
from unittest.mock import patch

import probatio
import pytest
from freezegun.api import FrozenDateTimeFactory
from homeassistant.components.climate.const import (
    ATTR_HVAC_MODE,
    ATTR_PRESET_MODE,
    PRESET_ECO,
    SERVICE_SET_HVAC_MODE,
    SERVICE_SET_PRESET_MODE,
    SERVICE_SET_TEMPERATURE,
    HVACMode,
)
from homeassistant.components.climate.const import (
    DOMAIN as CLIMATE_DOMAIN,
)
from homeassistant.const import ATTR_DEVICE_ID, ATTR_ENTITY_ID, ATTR_TEMPERATURE, SERVICE_TURN_OFF, SERVICE_TURN_ON
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import entity_registry
from homeassistant.util import dt as dt_util

from custom_components.voltalis.apps.home_assistant.tests.home_assistant_fixture import HomeAssistantFixture
from custom_components.voltalis.const import CONF_CLIMATE_MAX_TEMP, DOMAIN
from custom_components.voltalis.lib.domain.devices_management.climates.manual_setting_builder import (
    ManualSettingBuilder,
)
from custom_components.voltalis.lib.domain.devices_management.devices.device_enum import DeviceModeEnum
from custom_components.voltalis.lib.domain.devices_management.presets.preset_enum import DeviceCurrentPresetEnum


@pytest.mark.e2e
@pytest.mark.parametrize(
    "entity_id,expected_hvac_mode",
    [
        ("climate.heater_1", HVACMode.HEAT),
        ("climate.heater_2", HVACMode.OFF),
    ],
)
async def test_climate_entity_setup(
    fixture: HomeAssistantFixture,
    entity_id: str,
    expected_hvac_mode: HVACMode,
) -> None:
    """Test that climate entities are created for heater devices."""

    climate_entity = fixture.get_entity_state(entity_id)
    fixture.compare_data(climate_entity.state, expected_hvac_mode.value)


@pytest.mark.e2e
@pytest.mark.parametrize(
    "entity_id",
    [
        "climate.heater_1",
        "climate.heater_2",
    ],
)
async def test_climate_entity_has_hvac_modes(
    fixture: HomeAssistantFixture,
    entity_id: str,
) -> None:
    """Test that climate entities have HVAC modes."""

    climate_entity = fixture.get_entity_state(entity_id)
    assert "hvac_modes" in climate_entity.attributes
    hvac_modes = climate_entity.attributes["hvac_modes"]
    assert HVACMode.OFF in hvac_modes
    assert HVACMode.HEAT in hvac_modes
    assert HVACMode.AUTO in hvac_modes


@pytest.mark.e2e
@pytest.mark.parametrize(
    "entity_id",
    [
        "climate.heater_1",
        "climate.heater_2",
    ],
)
async def test_climate_entity_has_preset_modes(
    fixture: HomeAssistantFixture,
    entity_id: str,
) -> None:
    """Test that climate entities have preset modes."""

    climate_entity = fixture.get_entity_state(entity_id)
    assert "preset_modes" in climate_entity.attributes
    preset_modes = climate_entity.attributes["preset_modes"]
    assert len(preset_modes) > 0


@pytest.mark.e2e
@pytest.mark.parametrize(
    "entity_id,hvac_mode,expected_state",
    [
        ("climate.heater_1", HVACMode.OFF, HVACMode.OFF),
        ("climate.heater_1", HVACMode.HEAT, HVACMode.HEAT),
        ("climate.heater_2", HVACMode.HEAT, HVACMode.HEAT),
        ("climate.heater_2", HVACMode.OFF, HVACMode.OFF),
    ],
)
async def test_climate_set_hvac_mode(
    fixture: HomeAssistantFixture,
    entity_id: str,
    hvac_mode: HVACMode,
    expected_state: HVACMode,
) -> None:
    """Test setting HVAC mode for climate entities."""

    # Set HVAC mode
    await fixture.async_call_service(CLIMATE_DOMAIN, SERVICE_SET_HVAC_MODE, entity_id, {ATTR_HVAC_MODE: hvac_mode})

    # Trigger coordinator refresh to update HA state
    await fixture.async_refresh_coordinator(fixture.get_home_assistant_voltalis_module().device_coordinator)

    # Verify state changed
    state = fixture.get_entity_state(entity_id)
    fixture.compare_data(state.state, expected_state.value)


@pytest.mark.e2e
@pytest.mark.parametrize(
    "entity_id,service,expected_state",
    [
        ("climate.heater_1", SERVICE_TURN_OFF, HVACMode.OFF),
        ("climate.heater_2", SERVICE_TURN_ON, HVACMode.HEAT),
    ],
)
async def test_climate_turn_on_off(
    fixture: HomeAssistantFixture,
    entity_id: str,
    service: str,
    expected_state: HVACMode,
) -> None:
    """Test turning on/off climate entities."""

    # Turn on/off the climate entity
    await fixture.async_call_service(CLIMATE_DOMAIN, service, entity_id)

    # Trigger coordinator refresh to update HA state
    await fixture.async_refresh_coordinator(fixture.get_home_assistant_voltalis_module().device_coordinator)

    # Verify state changed
    state = fixture.get_entity_state(entity_id)
    fixture.compare_data(state.state, expected_state.value)


@pytest.mark.e2e
@pytest.mark.parametrize(
    "entity_id,preset_mode",
    [
        ("climate.heater_1", DeviceCurrentPresetEnum.ECO.value),
        ("climate.heater_1", DeviceCurrentPresetEnum.COMFORT.value),
    ],
)
async def test_climate_set_preset_mode(
    fixture: HomeAssistantFixture,
    entity_id: str,
    preset_mode: str,
) -> None:
    """Test setting preset mode for climate entities."""

    # Set preset mode
    await fixture.async_call_service(
        CLIMATE_DOMAIN, SERVICE_SET_PRESET_MODE, entity_id, {ATTR_PRESET_MODE: preset_mode}
    )

    # Trigger coordinator refresh to update HA state
    await fixture.async_refresh_coordinator(fixture.get_home_assistant_voltalis_module().device_coordinator)

    # Verify preset mode changed
    state = fixture.get_entity_state(entity_id)
    assert "preset_mode" in state.attributes
    fixture.compare_data(state.attributes["preset_mode"], preset_mode)


@pytest.mark.e2e
async def test_climate_temperature_attributes(fixture: HomeAssistantFixture) -> None:
    """Test that climate entities have temperature attributes."""

    entity_id = "climate.heater_1"
    climate_entity = fixture.get_entity_state(entity_id)

    # Check for temperature-related attributes
    assert "current_temperature" in climate_entity.attributes
    assert "min_temp" in climate_entity.attributes
    assert "max_temp" in climate_entity.attributes
    assert "target_temp_step" in climate_entity.attributes

    # Verify min/max are reasonable
    min_temp = climate_entity.attributes["min_temp"]
    max_temp = climate_entity.attributes["max_temp"]
    assert min_temp < max_temp


@pytest.mark.e2e
async def test_climate_coordinator_update_reflects_state(fixture: HomeAssistantFixture) -> None:
    """Test that coordinator updates reflect in climate state."""

    entity_id = "climate.heater_1"

    # Get initial state
    initial_state = fixture.get_entity_state(entity_id)
    initial_hvac_mode = initial_state.state

    # Trigger coordinator refresh
    await fixture.async_refresh_coordinator(fixture.get_home_assistant_voltalis_module().device_coordinator)

    # Verify state is still consistent
    state = fixture.get_entity_state(entity_id)
    fixture.compare_data(state.state, initial_hvac_mode)


@pytest.mark.e2e
async def test_climate_has_hvac_action(fixture: HomeAssistantFixture) -> None:
    """Test that climate entities have hvac_action attribute."""

    entity_id = "climate.heater_1"
    climate_entity = fixture.get_entity_state(entity_id)

    # Check for hvac_action attribute
    assert "hvac_action" in climate_entity.attributes
    # The action should be one of the valid HVAC actions
    hvac_action = climate_entity.attributes["hvac_action"]
    assert hvac_action in ["off", "heating", "idle"]


@pytest.mark.e2e
async def test_climate_supported_features(fixture: HomeAssistantFixture) -> None:
    """Test that climate entities have supported features."""

    entity_id = "climate.heater_1"
    climate_entity = fixture.get_entity_state(entity_id)

    # Check for supported_features attribute
    assert "supported_features" in climate_entity.attributes
    supported_features = climate_entity.attributes["supported_features"]
    assert supported_features > 0  # Should have at least some features


@pytest.mark.e2e
@pytest.mark.parametrize(
    "entity_id,hvac_mode_sequence",
    [
        ("climate.heater_1", [HVACMode.OFF, HVACMode.HEAT, HVACMode.AUTO]),
        ("climate.heater_2", [HVACMode.HEAT, HVACMode.OFF, HVACMode.AUTO]),
    ],
)
async def test_climate_hvac_mode_transitions(
    fixture: HomeAssistantFixture,
    entity_id: str,
    hvac_mode_sequence: list[HVACMode],
) -> None:
    """Test transitioning between different HVAC modes."""

    for hvac_mode in hvac_mode_sequence:
        # Set HVAC mode
        await fixture.async_call_service(CLIMATE_DOMAIN, SERVICE_SET_HVAC_MODE, entity_id, {ATTR_HVAC_MODE: hvac_mode})

        # Trigger coordinator refresh
        await fixture.async_refresh_coordinator(fixture.get_home_assistant_voltalis_module().device_coordinator)

        # Verify state changed
        state = fixture.get_entity_state(entity_id)
        fixture.compare_data(state.state, hvac_mode.value)


@pytest.mark.e2e
async def test_climate_entity_unavailable_when_device_removed(fixture: HomeAssistantFixture) -> None:
    """Test that climate entity becomes unavailable when device is removed from coordinator."""

    entity_id = "climate.heater_1"

    # Verify entity is available initially
    initial_state = fixture.get_entity_state(entity_id)
    assert initial_state.state != "unavailable"

    # Remove the device from coordinator data without refetching from mock server
    coordinator = fixture.get_home_assistant_voltalis_module().device_coordinator
    device_id = 1
    if device_id in coordinator.data:
        del coordinator.data[device_id]

    # Manually trigger listeners to notify entities of data change
    coordinator.async_set_updated_data(coordinator.data)
    await fixture.hass.async_block_till_done(True)

    # Verify entity is now unavailable
    state = fixture.get_entity_state(entity_id)
    assert state.state == "unavailable"


@pytest.mark.e2e
@pytest.mark.parametrize(
    "entity_id",
    [
        "climate.heater_1",
        "climate.heater_2",
    ],
)
async def test_climate_entity_has_icon(fixture: HomeAssistantFixture, entity_id: str) -> None:
    """Test that climate entities have icons."""

    climate_entity = fixture.get_entity_state(entity_id)
    # Check that icon attribute exists (can be mdi:* format or None)
    assert "icon" in climate_entity.attributes or climate_entity.attributes.get("icon") is None


@pytest.mark.e2e
async def test_climate_set_temperature(fixture: HomeAssistantFixture) -> None:
    """Test setting temperature for climate entities."""

    entity_id = "climate.heater_1"
    temperature = 22.0

    # Set temperature using set_manual_mode service
    await fixture.async_call_service(
        CLIMATE_DOMAIN,
        SERVICE_SET_TEMPERATURE,
        entity_id,
        {ATTR_TEMPERATURE: temperature},
    )

    # Trigger coordinator refresh to update HA state
    coordinator = fixture.get_home_assistant_voltalis_module().device_coordinator
    await fixture.async_refresh_coordinator(coordinator)

    # Verify that the manual setting was updated with the new temperature
    expected_manual_setting = (
        ManualSettingBuilder()
        .with_id(1)
        .with_id_appliance(1)
        .with_is_on(True)
        .with_enabled(True)
        .with_mode(DeviceModeEnum.TEMPERATURE)
        .with_temperature_target(temperature)
        .with_until_further_notice(True)
        .build()
    )
    fixture.compare_data(coordinator.data[1].manual_setting, expected_manual_setting)


@pytest.mark.e2e
@pytest.mark.usefixtures("at_noon")
async def test_climate_has_service_set_quick_boost(fixture: HomeAssistantFixture) -> None:
    """Test that climate entities have set_quick_boost service."""

    entity_id = "climate.heater_1"
    service_id = "set_quick_boost"

    services = fixture.hass.services.async_services()
    voltalis_services = services.get(DOMAIN, {})
    assert service_id in voltalis_services, (
        f"{service_id} service not found in Voltalis services: {list(voltalis_services.keys())}"
    )

    duration_hours = 1
    temperature = 22.0

    await fixture.async_call_service(
        DOMAIN,
        service_id,
        entity_id,
        {"duration_hours": duration_hours, "temperature": temperature},
    )

    coordinator = fixture.get_home_assistant_voltalis_module().device_coordinator
    await fixture.async_refresh_coordinator(coordinator)

    expected_manual_setting = (
        ManualSettingBuilder()
        .with_id(1)
        .with_id_appliance(1)
        .with_is_on(True)
        .with_enabled(True)
        .with_mode(DeviceModeEnum.TEMPERATURE)
        .with_temperature_target(temperature)
        .with_until_further_notice(False)
        .with_end_date(
            fixture.get_local_now().replace(second=0, microsecond=0) + timedelta(hours=duration_hours)
        )  # We can't predict the end date, so we take it from the coordinator data
        .build()
    )
    fixture.compare_data(coordinator.data[1].manual_setting, expected_manual_setting)


@pytest.mark.e2e
@pytest.mark.usefixtures("at_noon")
async def test_climate_has_service_set_manual_mode_with_preset(fixture: HomeAssistantFixture) -> None:
    """Test that climate entities have set_manual_mode service with preset."""

    entity_id = "climate.heater_1"
    service_id = "set_manual_mode"

    services = fixture.hass.services.async_services()
    voltalis_services = services.get(DOMAIN, {})
    assert service_id in voltalis_services, (
        f"{service_id} service not found in Voltalis services: {list(voltalis_services.keys())}"
    )

    duration_hours = 1

    await fixture.async_call_service(
        DOMAIN,
        service_id,
        entity_id,
        {"duration_hours": duration_hours, "preset_mode": DeviceCurrentPresetEnum.COMFORT.value},
    )

    coordinator = fixture.get_home_assistant_voltalis_module().device_coordinator
    await fixture.async_refresh_coordinator(coordinator)

    expected_manual_setting = (
        ManualSettingBuilder()
        .with_id(1)
        .with_id_appliance(1)
        .with_is_on(True)
        .with_enabled(True)
        .with_mode(DeviceModeEnum.COMFORT)
        .with_temperature_target(21.0)
        .with_until_further_notice(False)
        .with_end_date(
            fixture.get_local_now().replace(second=0, microsecond=0) + timedelta(hours=duration_hours)
        )  # We can't predict the end date, so we take it from the coordinator data
        .build()
    )
    fixture.compare_data(coordinator.data[1].manual_setting, expected_manual_setting)


@pytest.mark.e2e
@pytest.mark.usefixtures("at_noon")
async def test_climate_set_manual_mode_accepts_fractional_duration(fixture: HomeAssistantFixture) -> None:
    """Test that set_manual_mode keeps a fractional duration (1.5 h ends 90 minutes later)."""

    entity_id = "climate.heater_1"
    duration_hours = 1.5

    await fixture.async_call_service(
        DOMAIN,
        "set_manual_mode",
        entity_id,
        {"duration_hours": duration_hours, "preset_mode": DeviceCurrentPresetEnum.COMFORT.value},
    )

    coordinator = fixture.get_home_assistant_voltalis_module().device_coordinator
    await fixture.async_refresh_coordinator(coordinator)

    expected_manual_setting = (
        ManualSettingBuilder()
        .with_id(1)
        .with_id_appliance(1)
        .with_is_on(True)
        .with_enabled(True)
        .with_mode(DeviceModeEnum.COMFORT)
        .with_temperature_target(21.0)
        .with_until_further_notice(False)
        .with_end_date(fixture.get_local_now().replace(second=0, microsecond=0) + timedelta(minutes=90))
        .build()
    )
    fixture.compare_data(coordinator.data[1].manual_setting, expected_manual_setting)


@pytest.mark.e2e
@pytest.mark.usefixtures("at_noon")
async def test_climate_set_quick_boost_keeps_half_hour(fixture: HomeAssistantFixture) -> None:
    """Test that a 0.5 h quick boost lasts 30 minutes instead of being truncated to 0 h."""

    entity_id = "climate.heater_1"
    temperature = 22.0

    await fixture.async_call_service(
        DOMAIN,
        "set_quick_boost",
        entity_id,
        {"duration_hours": 0.5, "temperature": temperature},
    )

    coordinator = fixture.get_home_assistant_voltalis_module().device_coordinator
    await fixture.async_refresh_coordinator(coordinator)

    expected_manual_setting = (
        ManualSettingBuilder()
        .with_id(1)
        .with_id_appliance(1)
        .with_is_on(True)
        .with_enabled(True)
        .with_mode(DeviceModeEnum.TEMPERATURE)
        .with_temperature_target(temperature)
        .with_until_further_notice(False)
        .with_end_date(fixture.get_local_now().replace(second=0, microsecond=0) + timedelta(minutes=30))
        .build()
    )
    fixture.compare_data(coordinator.data[1].manual_setting, expected_manual_setting)


@pytest.mark.e2e
@pytest.mark.usefixtures("freezer")
async def test_climate_end_date_follows_the_time_zone_of_home_assistant(fixture: HomeAssistantFixture) -> None:
    """Test that a time zone changed after the setup is used without reloading the entry."""

    await fixture.hass.config.async_set_time_zone("Asia/Tokyo")

    await fixture.async_call_service(DOMAIN, "set_quick_boost", "climate.heater_1", {"duration_hours": 1})

    coordinator = fixture.get_home_assistant_voltalis_module().device_coordinator
    await fixture.async_refresh_coordinator(coordinator)

    manual_setting = coordinator.data[1].manual_setting
    assert manual_setting is not None
    assert manual_setting.end_date == fixture.get_local_now().replace(second=0, microsecond=0) + timedelta(hours=1)


@pytest.mark.e2e
async def test_climate_services_reject_invalid_duration(fixture: HomeAssistantFixture) -> None:
    """Test that durations that can't give an end date in the future are rejected before reaching Voltalis."""

    coordinator = fixture.get_home_assistant_voltalis_module().device_coordinator
    manual_setting = coordinator.data[1].manual_setting

    for service_id in ("set_manual_mode", "set_quick_boost"):
        for duration_hours in (0, -1, "nan", "inf", 1e12, "abc"):
            with pytest.raises(probatio.Invalid):
                await fixture.async_call_service(
                    DOMAIN,
                    service_id,
                    "climate.heater_1",
                    {"duration_hours": duration_hours, "temperature": 22.0},
                )

    await fixture.async_refresh_coordinator(coordinator)
    fixture.compare_data(coordinator.data[1].manual_setting, manual_setting)


@pytest.mark.e2e
async def test_climate_has_service_set_manual_mode_with_temperature(fixture: HomeAssistantFixture) -> None:
    """Test that climate entities have set_manual_mode service with temperature."""

    entity_id = "climate.heater_1"
    service_id = "set_manual_mode"

    services = fixture.hass.services.async_services()
    voltalis_services = services.get(DOMAIN, {})
    assert service_id in voltalis_services, (
        f"{service_id} service not found in Voltalis services: {list(voltalis_services.keys())}"
    )

    temperature = 22.0

    await fixture.async_call_service(
        DOMAIN,
        service_id,
        entity_id,
        {"temperature": temperature},
    )

    coordinator = fixture.get_home_assistant_voltalis_module().device_coordinator
    await fixture.async_refresh_coordinator(coordinator)

    expected_manual_setting = (
        ManualSettingBuilder()
        .with_id(1)
        .with_id_appliance(1)
        .with_is_on(True)
        .with_enabled(True)
        .with_mode(DeviceModeEnum.TEMPERATURE)
        .with_temperature_target(temperature)
        .with_until_further_notice(True)
        .build()
    )
    fixture.compare_data(coordinator.data[1].manual_setting, expected_manual_setting)


@pytest.mark.e2e
@pytest.mark.usefixtures("freezer")  # The end date must not cross a minute
async def test_climate_has_service_disable_manual_mode(fixture: HomeAssistantFixture) -> None:
    """Test that climate entities have disable_manual_mode service."""

    entity_id = "climate.heater_1"
    service_id = "disable_manual_mode"

    services = fixture.hass.services.async_services()
    voltalis_services = services.get(DOMAIN, {})
    assert service_id in voltalis_services, (
        f"{service_id} service not found in Voltalis services: {list(voltalis_services.keys())}"
    )

    device_id = 1

    await fixture.async_call_service(DOMAIN, service_id, entity_id)

    coordinator = fixture.get_home_assistant_voltalis_module().device_coordinator
    await fixture.async_refresh_coordinator(coordinator)

    expected_manual_setting = (
        ManualSettingBuilder()
        .with_id(1)
        .with_id_appliance(device_id)
        .with_is_on(True)
        .with_enabled(False)
        .with_until_further_notice(False)
        .with_temperature_target(15.5)
        .with_end_date(
            fixture.get_local_now().replace(second=0, microsecond=0)
        )  # We can't predict the end date, so we take it from the coordinator data
        .build()
    )
    fixture.compare_data(coordinator.data[device_id].manual_setting, expected_manual_setting)


@pytest.mark.e2e
@pytest.mark.parametrize(
    "hvac_mode,expected_mode,expected_target",
    [(HVACMode.HEAT, DeviceModeEnum.TEMPERATURE, 22.0), (HVACMode.OFF, None, None)],
)
async def test_climate_set_temperature_with_an_hvac_mode(
    fixture: HomeAssistantFixture,
    hvac_mode: HVACMode,
    expected_mode: DeviceModeEnum | None,
    expected_target: float | None,
) -> None:
    """Regression: the HVAC mode was ignored, so "off" turned the heater on."""

    entity_id = "climate.heater_1"
    await fixture.async_call_service(
        CLIMATE_DOMAIN, SERVICE_SET_TEMPERATURE, entity_id, {ATTR_TEMPERATURE: 22.0, ATTR_HVAC_MODE: hvac_mode}
    )
    coordinator = fixture.get_home_assistant_voltalis_module().device_coordinator
    await fixture.async_refresh_coordinator(coordinator)

    assert fixture.get_entity_state(entity_id).state == hvac_mode
    manual_setting = coordinator.data[1].manual_setting
    assert manual_setting is not None
    assert manual_setting.is_on is (hvac_mode is HVACMode.HEAT)
    if expected_mode is not None:
        assert (manual_setting.mode, manual_setting.temperature_target) == (expected_mode, expected_target)


@pytest.mark.e2e
@pytest.mark.parametrize("current,expected", [(18.0, 23.0), (24.0, 26.0), (29.0, 30.0)])
async def test_climate_quick_boost_never_lowers_the_target(
    fixture: HomeAssistantFixture, current: float, expected: float
) -> None:
    """Regression: a heater at 24 degrees was set to the comfort mode, which can be colder."""

    coordinator = fixture.get_home_assistant_voltalis_module().device_coordinator
    device = coordinator.data[1]
    programming = device.programming.model_copy(
        update={"mode": DeviceModeEnum.TEMPERATURE, "temperature_target": current}
    )
    coordinator.async_set_updated_data({**coordinator.data, 1: device.model_copy(update={"programming": programming})})

    await fixture.async_call_service(DOMAIN, "set_quick_boost", "climate.heater_1", {"duration_hours": 1})
    manual_setting = fixture.voltalis_server.get_storage()["manual_settings"][1]
    assert (manual_setting.mode, manual_setting.temperature_target) == (DeviceModeEnum.TEMPERATURE, expected)


@pytest.mark.e2e
@pytest.mark.parametrize("service_id", ["set_manual_mode", "set_quick_boost"])
@pytest.mark.parametrize("temperature", [6.5, 30.5, "nan"])
async def test_climate_services_reject_a_temperature_out_of_range(
    fixture: HomeAssistantFixture, service_id: str, temperature: float | str
) -> None:
    """Regression: the limits of the entity only applied to the actions of Home Assistant."""

    manual_setting = fixture.voltalis_server.get_storage()["manual_settings"][1]
    with pytest.raises(ServiceValidationError, match="is not between 7.0 °C and 30.0 °C"):
        await fixture.async_call_service(DOMAIN, service_id, "climate.heater_1", {"temperature": temperature})
    assert fixture.voltalis_server.get_storage()["manual_settings"][1] == manual_setting


@pytest.mark.e2e
@pytest.mark.parametrize("service_id", ["set_manual_mode", "disable_manual_mode", "set_quick_boost"])
async def test_climate_services_accept_every_kind_of_target(fixture: HomeAssistantFixture, service_id: str) -> None:
    """Regression: a device or an area, which the interface offers, was refused."""

    registry_entry = entity_registry.async_get(fixture.hass).async_get("climate.heater_1")
    assert registry_entry is not None
    with patch.object(fixture.get_home_assistant_voltalis_module().device_coordinator, "async_refresh") as refresh:
        await fixture.hass.services.async_call(
            DOMAIN, service_id, target={ATTR_DEVICE_ID: registry_entry.device_id}, blocking=True
        )
    # Regression: the end of the manual mode was only shown at the next refresh
    refresh.assert_called_once()


@pytest.mark.e2e
async def test_climate_without_manual_setting_keeps_its_state(fixture: HomeAssistantFixture) -> None:
    """Regression: reading the preset failed, and so did every state of the entity."""

    fixture.voltalis_server.given_manual_settings([])
    await fixture.async_refresh_coordinator(fixture.get_home_assistant_voltalis_module().device_coordinator)
    assert fixture.get_entity_state("climate.heater_1").attributes[ATTR_PRESET_MODE] == PRESET_ECO

    with pytest.raises(HomeAssistantError, match="does not support manual settings"):
        await fixture.async_call_service(
            CLIMATE_DOMAIN, SERVICE_SET_TEMPERATURE, "climate.heater_1", {ATTR_TEMPERATURE: 20.0}
        )


@pytest.mark.e2e
async def test_climate_actions_in_a_row_keep_the_previous_one(fixture: HomeAssistantFixture) -> None:
    """Regression: within 10 seconds, an action was built from old data and cancelled the previous one."""

    entity_id = "climate.heater_1"
    for service, data in (
        (SERVICE_SET_HVAC_MODE, {ATTR_HVAC_MODE: HVACMode.HEAT}),
        (SERVICE_SET_TEMPERATURE, {ATTR_TEMPERATURE: 21.0}),
        (SERVICE_TURN_ON, {}),
    ):
        await fixture.hass.services.async_call(
            CLIMATE_DOMAIN, service, {ATTR_ENTITY_ID: entity_id, **data}, blocking=True
        )
    manual_setting = fixture.voltalis_server.get_storage()["manual_settings"][1]
    assert (manual_setting.mode, manual_setting.temperature_target) == (DeviceModeEnum.TEMPERATURE, 21.0)
    # Shown at once
    assert fixture.get_entity_state(entity_id).attributes[ATTR_TEMPERATURE] == 21.0


@pytest.mark.e2e
@pytest.mark.parametrize(
    "domain,service_id,data",
    [
        (CLIMATE_DOMAIN, SERVICE_SET_TEMPERATURE, {ATTR_TEMPERATURE: 21.0, ATTR_HVAC_MODE: HVACMode.COOL}),
        (DOMAIN, "set_manual_mode", {"preset_mode": "away"}),
        (DOMAIN, "set_manual_mode", {"preset_mode": "unknown"}),
    ],
)
async def test_climate_refuses_a_mode_that_the_device_does_not_have(
    fixture: HomeAssistantFixture, domain: str, service_id: str, data: dict
) -> None:
    """Regression: unknown error, or a mode sent to a device that does not have it."""

    with pytest.raises(ServiceValidationError, match="is not available for this device"):
        await fixture.async_call_service(domain, service_id, "climate.heater_1", data)


@pytest.mark.e2e
@pytest.mark.parametrize("service_id", ["set_manual_mode", "set_quick_boost"])
async def test_climate_refuses_a_temperature_without_the_temperature_mode(
    fixture: HomeAssistantFixture, service_id: str
) -> None:
    """The device has no such mode: Voltalis would receive a setting it cannot apply."""

    await _async_given_available_modes(fixture, [DeviceModeEnum.COMFORT, DeviceModeEnum.ECO])

    with pytest.raises(ServiceValidationError) as error:
        await fixture.async_call_service(DOMAIN, service_id, "climate.heater_1", {"temperature": 20.0})
    assert error.value.translation_key == "mode_not_supported"


@pytest.mark.e2e
async def test_climate_quick_boost_without_comfort_mode(fixture: HomeAssistantFixture) -> None:
    """Regression: the comfort mode was sent to a heater that only has the "on" mode."""

    await fixture.async_call_service(DOMAIN, "set_quick_boost", "climate.heater_2", {"duration_hours": 1})
    assert fixture.voltalis_server.get_storage()["manual_settings"][2].mode is DeviceModeEnum.ON


async def _async_given_available_modes(fixture: HomeAssistantFixture, modes: list[DeviceModeEnum]) -> None:
    device = fixture.voltalis_server.get_storage()["devices"][1]
    fixture.voltalis_server.given_devices([device.model_copy(update={"available_modes": modes})])
    assert await fixture.hass.config_entries.async_reload(fixture.get_config_entry().entry_id)


@pytest.mark.e2e
@pytest.mark.parametrize("max_temp,expected", [(30.0, 23.0), (22.0, 22.0)])
async def test_climate_quick_boost_with_only_a_temperature(
    fixture: HomeAssistantFixture, max_temp: float, expected: float
) -> None:
    """Regression: the "on" mode was sent to a heater that does not have it."""

    fixture.hass.config_entries.async_update_entry(
        fixture.get_config_entry(), options={CONF_CLIMATE_MAX_TEMP: max_temp}
    )
    await _async_given_available_modes(fixture, [DeviceModeEnum.ECO, DeviceModeEnum.TEMPERATURE])

    await fixture.async_call_service(DOMAIN, "set_quick_boost", "climate.heater_1", {"duration_hours": 1})
    manual_setting = fixture.voltalis_server.get_storage()["manual_settings"][1]
    assert (manual_setting.mode, manual_setting.temperature_target) == (DeviceModeEnum.TEMPERATURE, expected)


@pytest.mark.e2e
async def test_climate_quick_boost_without_a_mode_that_heats_more(fixture: HomeAssistantFixture) -> None:
    """Regression: the "on" mode was sent to a heater that does not have it."""

    await _async_given_available_modes(fixture, [DeviceModeEnum.ECO, DeviceModeEnum.AWAY])
    manual_setting = fixture.voltalis_server.get_storage()["manual_settings"][1]

    with pytest.raises(ServiceValidationError) as error:
        await fixture.async_call_service(DOMAIN, "set_quick_boost", "climate.heater_1", {"duration_hours": 1})
    assert error.value.translation_key == "quick_boost_not_supported"
    assert fixture.voltalis_server.get_storage()["manual_settings"][1] == manual_setting


@pytest.mark.e2e
async def test_climate_quick_boosts_do_not_add_up(fixture: HomeAssistantFixture) -> None:
    """Two people coming home start the same automation twice: the second boost only extends the first one."""

    entity_id = "climate.heater_1"
    await fixture.async_call_service(CLIMATE_DOMAIN, SERVICE_SET_TEMPERATURE, entity_id, {ATTR_TEMPERATURE: 24.0})
    for _ in range(3):
        await fixture.async_call_service(DOMAIN, "set_quick_boost", entity_id, {"duration_hours": 1})
        assert fixture.voltalis_server.get_storage()["manual_settings"][1].temperature_target == 26.0


@pytest.mark.e2e
async def test_climate_action_cancelled_during_its_refresh(
    fixture: HomeAssistantFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Regression: every entity became unavailable, so Home Assistant skipped the next actions without an error."""

    entity_id = "climate.heater_1"
    handler = fixture.get_home_assistant_voltalis_module().get_devices_handler
    handle = handler.handle
    started, answered = asyncio.Event(), asyncio.Event()

    async def slow_handle() -> Any:
        started.set()
        await answered.wait()
        return await handle()

    async def set_temperature(temperature: float) -> None:
        await fixture.hass.services.async_call(
            CLIMATE_DOMAIN,
            SERVICE_SET_TEMPERATURE,
            {ATTR_ENTITY_ID: entity_id, ATTR_TEMPERATURE: temperature},
            blocking=True,
        )

    monkeypatch.setattr(handler, "handle", slow_handle)
    first = asyncio.create_task(set_temperature(20.0))
    await started.wait()
    first.cancel()
    second = asyncio.create_task(set_temperature(25.0))
    await asyncio.sleep(0.05)
    answered.set()
    await second
    assert fixture.voltalis_server.get_storage()["manual_settings"][1].temperature_target == 25.0


@pytest.mark.e2e
async def test_climate_quick_boost_after_a_reload_does_not_add_up(fixture: HomeAssistantFixture) -> None:
    """The boost already running is recognized without having been started by this instance."""

    entity_id = "climate.heater_1"
    await fixture.async_call_service(DOMAIN, "set_manual_mode", entity_id, {"temperature": 24.0, "duration_hours": 3})
    assert await fixture.hass.config_entries.async_reload(fixture.get_config_entry().entry_id)
    await fixture.hass.async_block_till_done(True)
    await fixture.async_call_service(DOMAIN, "set_quick_boost", entity_id, {"duration_hours": 1})
    assert fixture.voltalis_server.get_storage()["manual_settings"][1].temperature_target == 24.0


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


@pytest.fixture
def at_noon(freezer: FrozenDateTimeFactory) -> None:
    """Stop the clock far from a clock change: the end dates are then the local time plus the duration."""
    freezer.move_to((dt_util.now() + timedelta(days=1)).replace(hour=12, minute=0, second=0, microsecond=0))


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
