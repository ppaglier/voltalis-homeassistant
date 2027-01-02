"""Platform for Voltalis climate integration."""

from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from custom_components.voltalis.apps.home_assistant.entities.config_entry_data import VoltalisConfigEntry
from custom_components.voltalis.apps.home_assistant.entities.device_entities.add_device_entities import (
    async_add_device_entities,
)
from custom_components.voltalis.apps.home_assistant.entities.device_entities.voltalis_climate import VoltalisClimate
from custom_components.voltalis.lib.domain.devices_management.devices.device_enum import DeviceTypeEnum

# Limit parallel updates (the DataUpdateCoordinator already centralizes calls)
PARALLEL_UPDATES = 1


async def async_setup_entry(
    hass: HomeAssistant,
    entry: VoltalisConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Voltalis climate entities from a config entry."""

    async_add_device_entities(
        entry=entry,
        async_add_entities=async_add_entities,
        # Only create climate entities for heater devices
        create_entities=lambda device: [VoltalisClimate(entry, device)] if device.type == DeviceTypeEnum.HEATER else [],
    )
