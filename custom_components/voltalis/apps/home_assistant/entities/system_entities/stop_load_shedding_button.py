from homeassistant.components.button import ButtonEntity
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.util import dt as dt_util

from custom_components.voltalis.apps.home_assistant.entities.base_entities.voltalis_system_entity import (
    VoltalisSystemEntity,
)
from custom_components.voltalis.apps.home_assistant.entities.config_entry_data import VoltalisConfigEntry
from custom_components.voltalis.const import DOMAIN
from custom_components.voltalis.lib.domain.shared.exceptions import (
    VoltalisStopModulationCooldownException,
    VoltalisStopModulationException,
)


class VoltalisSystemStopLoadSheddingButton(VoltalisSystemEntity, ButtonEntity):  # pyright: ignore[reportIncompatibleVariableOverride]
    """Button that stops the load shedding, like "Annuler une modulation en cours" in MyVoltalis."""

    _attr_translation_key = "system_stop_load_shedding"
    _attr_icon = "mdi:transmission-tower-off"

    def __init__(self, entry: VoltalisConfigEntry) -> None:
        """Initialize the button entity."""

        # The button reads no data: the coordinator only tells whether Voltalis is reachable
        super().__init__(entry, entry.runtime_data.voltalis_home_assistant_module.programs_coordinator)

    async def async_press(self) -> None:
        """Stop the load shedding."""

        try:
            await self._voltalis_module.stop_modulation_manager.async_stop_modulation()
        except VoltalisStopModulationException as err:
            is_too_early = isinstance(err, VoltalisStopModulationCooldownException)
            error_type = ServiceValidationError if is_too_early else HomeAssistantError
            raise error_type(
                translation_domain=DOMAIN,
                translation_key="stop_load_shedding_too_early" if is_too_early else "stop_load_shedding_failed",
                translation_placeholders={
                    "available_at": dt_util.as_local(err.available_at).strftime("%Y-%m-%d %H:%M"),
                },
            ) from err
