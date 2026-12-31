from homeassistant.components.button import ButtonEntity
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from custom_components.voltalis.apps.home_assistant.entities.config_entry_data import VoltalisConfigEntry
from custom_components.voltalis.apps.home_assistant.entities.system_entities.capture_load_shedding_button import (
    VoltalisSystemCaptureLoadSheddingButton,
)
from custom_components.voltalis.apps.home_assistant.entities.system_entities.stop_load_shedding_button import (
    VoltalisSystemStopLoadSheddingButton,
)
from custom_components.voltalis.const import CONF_LOG_LEVEL, DEFAULT_LOG_LEVEL, DOMAIN, LogLevelEnum

# One action at a time: a stop pressed during a capture waits for its end, as the load shedding state is lost afterwards
PARALLEL_UPDATES = 1


async def async_setup_entry(
    hass: HomeAssistant,
    entry: VoltalisConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Voltalis buttons from a config entry."""

    buttons: list[ButtonEntity] = [VoltalisSystemStopLoadSheddingButton(entry)]

    # Changing the option reloads the entry, so the button appears and disappears with the debug level
    capture_button = VoltalisSystemCaptureLoadSheddingButton(entry)
    if entry.options.get(CONF_LOG_LEVEL, DEFAULT_LOG_LEVEL) == LogLevelEnum.DEBUG:
        buttons.append(capture_button)
    else:
        # Without this, Home Assistant would keep showing the button as no longer provided
        ent_reg = entity_registry.async_get(hass)
        entity_id = ent_reg.async_get_entity_id(Platform.BUTTON, DOMAIN, str(capture_button.unique_id))
        if entity_id is not None:
            ent_reg.async_remove(entity_id)

    async_add_entities(buttons)
