"""Platform for Voltalis water heater integration."""

from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from custom_components.voltalis.apps.home_assistant.entities.config_entry_data import VoltalisConfigEntry
from custom_components.voltalis.apps.home_assistant.entities.device_entities.add_device_entities import (
    async_add_device_entities,
)
from custom_components.voltalis.apps.home_assistant.entities.device_entities.voltalis_water_heater import (
    VoltalisWaterHeater,
)
from custom_components.voltalis.lib.domain.devices_management.devices.device_enum import DeviceTypeEnum

# Limit parallel updates (the DataUpdateCoordinator already centralizes calls)
PARALLEL_UPDATES = 1


async def async_setup_entry(
    hass: HomeAssistant,
    entry: VoltalisConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Voltalis water heater entities from a config entry."""

    async_add_device_entities(
        entry=entry,
        async_add_entities=async_add_entities,
        # Only create water heater entities for water heater devices
        create_entities=lambda device: (
            [VoltalisWaterHeater(entry, device)] if device.type == DeviceTypeEnum.WATER_HEATER else []
        ),
    )
