"""Initialization of the Voltalis integration in Home Assistant."""

from homeassistant.core import HomeAssistant
from homeassistant.helpers.typing import ConfigType

from custom_components.voltalis.apps.home_assistant.entities.config_entry_data import (
    VoltalisConfigEntry,
)
from custom_components.voltalis.apps.home_assistant.home_assistant_module import VoltalisHomeAssistantModule
from custom_components.voltalis.const import CONFIG_SCHEMA

PLATFORMS = VoltalisHomeAssistantModule.PLATFORMS

__all__ = ["CONFIG_SCHEMA"]


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Set up the Voltalis component."""

    return True


async def async_setup_entry(hass: HomeAssistant, entry: VoltalisConfigEntry) -> bool:
    """Set up Voltalis from a config entry."""

    # No update listener: the options flow (OptionsFlowWithReload) and the reconfigure and reauth steps
    # (async_update_reload_and_abort) reload the entry themselves
    home_assistant_module = VoltalisHomeAssistantModule()
    return await home_assistant_module.async_setup_entry(hass=hass, entry=entry)


async def async_unload_entry(hass: HomeAssistant, entry: VoltalisConfigEntry) -> bool:
    """Unload a config entry."""

    return await entry.runtime_data.voltalis_home_assistant_module.async_unload_entry()
