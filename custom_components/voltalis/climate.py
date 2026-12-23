"""Platform for Voltalis climate integration."""

import probatio
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import entity_platform
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from custom_components.voltalis.apps.home_assistant.entities.base_entities.voltalis_base_entity import (
    VoltalisBaseEntity,
)
from custom_components.voltalis.apps.home_assistant.entities.base_entities.voltalis_device_entity import (
    VoltalisDeviceEntity,
)
from custom_components.voltalis.apps.home_assistant.entities.config_entry_data import VoltalisConfigEntry
from custom_components.voltalis.apps.home_assistant.entities.device_entities.voltalis_climate import VoltalisClimate
from custom_components.voltalis.const import CLIMATE_BOOST_DURATION, CLIMATE_MAX_DURATION
from custom_components.voltalis.lib.domain.devices_management.devices.device_enum import DeviceTypeEnum

# Limit parallel updates (the DataUpdateCoordinator already centralizes calls)
PARALLEL_UPDATES = 1

# The upper bound also rejects infinity, which can't be converted to an end date
DURATION_HOURS_VALIDATOR = probatio.All(
    probatio.Coerce(float),
    probatio.Range(min=0, min_included=False, max=CLIMATE_MAX_DURATION),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: VoltalisConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Voltalis climate entities from a config entry."""

    voltalis_home_assistant_module = entry.runtime_data.voltalis_home_assistant_module
    device_coordinator = voltalis_home_assistant_module.device_coordinator

    climate_entities: list[VoltalisDeviceEntity] = []

    for device in device_coordinator.data.values():
        # Only create climate entities for heater devices
        if device.type == DeviceTypeEnum.HEATER:
            climate_entities.append(VoltalisClimate(entry, device))

    all_entities: dict[str, VoltalisBaseEntity] = {sensor.unique_internal_name: sensor for sensor in climate_entities}
    async_add_entities(all_entities.values(), update_before_add=True)
    voltalis_home_assistant_module.logger.info(
        "Added %s Voltalis climate entities: %s",
        len(all_entities),
        list(all_entities.keys()),
    )

    # Register service actions
    platform = entity_platform.async_get_current_platform()

    platform.async_register_entity_service(
        "set_manual_mode",
        {
            probatio.Required("entity_id"): cv.entity_ids,
            probatio.Optional("preset_mode"): cv.string,
            probatio.Optional("temperature"): probatio.Coerce(float),
            probatio.Optional("duration_hours"): probatio.Any(None, DURATION_HOURS_VALIDATOR),
        },
        "async_service_set_manual_mode",
    )

    platform.async_register_entity_service(
        "disable_manual_mode",
        {
            probatio.Required("entity_id"): cv.entity_ids,
        },
        "async_service_disable_manual_mode",
    )

    platform.async_register_entity_service(
        "set_quick_boost",
        {
            probatio.Required("entity_id"): cv.entity_ids,
            probatio.Optional("duration_hours", default=CLIMATE_BOOST_DURATION): DURATION_HOURS_VALIDATOR,
            probatio.Optional("temperature"): probatio.Coerce(float),
        },
        "async_service_set_quick_boost",
    )
