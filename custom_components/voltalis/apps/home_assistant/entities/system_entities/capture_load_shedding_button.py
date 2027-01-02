from homeassistant.components.button import ButtonEntity
from homeassistant.const import EntityCategory

from custom_components.voltalis.apps.home_assistant.entities.base_entities.voltalis_system_entity import (
    VoltalisSystemEntity,
)
from custom_components.voltalis.apps.home_assistant.entities.config_entry_data import VoltalisConfigEntry


class VoltalisSystemCaptureLoadSheddingButton(VoltalisSystemEntity, ButtonEntity):  # pyright: ignore[reportIncompatibleVariableOverride]
    """
    Temporary (issue 97): button that logs the raw Voltalis data, without stopping the load shedding.
    It only exists when the log level option of the entry is debug, as the data is logged at this level.
    """

    _attr_translation_key = "system_capture_load_shedding"
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, entry: VoltalisConfigEntry) -> None:
        """Initialize the button entity."""

        # The button reads no data: the coordinator only tells whether Voltalis is reachable
        super().__init__(entry, entry.runtime_data.voltalis_home_assistant_module.programs_coordinator)

    async def async_press(self) -> None:
        """Log the raw Voltalis data."""

        async with self._async_voltalis_action(error_key="capture_load_shedding_failed"):
            await self._voltalis_module.capture_load_shedding_handler.handle()
