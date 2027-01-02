from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from custom_components.voltalis.apps.home_assistant.entities.config_entry_data import VoltalisConfigEntry
from custom_components.voltalis.apps.home_assistant.entities.device_entities.add_device_entities import (
    async_add_device_entities,
)
from custom_components.voltalis.apps.home_assistant.entities.device_entities.voltalis_device_preset_select import (
    VoltalisDevicePresetSelect,
)
from custom_components.voltalis.apps.home_assistant.entities.system_entities.program_select import (
    VoltalisSystemProgramSelect,
)

# Limit parallel updates (the DataUpdateCoordinator already centralizes calls)
PARALLEL_UPDATES = 1


async def async_setup_entry(
    hass: HomeAssistant,
    entry: VoltalisConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Voltalis select entities from a config entry."""

    async_add_entities([VoltalisSystemProgramSelect(entry)])
    async_add_device_entities(
        entry=entry,
        async_add_entities=async_add_entities,
        create_entities=lambda device: [VoltalisDevicePresetSelect(entry, device)],
    )
