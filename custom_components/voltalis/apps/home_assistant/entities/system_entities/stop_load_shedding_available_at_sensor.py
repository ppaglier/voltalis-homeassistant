from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.core import callback
from propcache.api import cached_property

from custom_components.voltalis.apps.home_assistant.entities.base_entities.voltalis_system_entity import (
    VoltalisSystemEntity,
)
from custom_components.voltalis.apps.home_assistant.entities.config_entry_data import VoltalisConfigEntry


class VoltalisSystemStopLoadSheddingAvailableAtSensor(VoltalisSystemEntity, SensorEntity):  # pyright: ignore[reportIncompatibleVariableOverride]
    """Date from which the load shedding can be stopped again. Unknown if it was never stopped."""

    _attr_device_class = SensorDeviceClass.TIMESTAMP
    _attr_translation_key = "system_stop_load_shedding_available_at"
    _attr_icon = "mdi:timer-lock-open-outline"

    def __init__(self, entry: VoltalisConfigEntry) -> None:
        """Initialize the sensor entity."""

        super().__init__(entry, entry.runtime_data.voltalis_home_assistant_module.programs_coordinator)
        self._attr_native_value = self._voltalis_module.stop_modulation_manager.available_at

    async def async_added_to_hass(self) -> None:
        """Follow the date."""

        await super().async_added_to_hass()
        self.async_on_remove(
            self._voltalis_module.stop_modulation_manager.async_add_listener(self._handle_available_at_update)
        )

    @callback
    def _handle_available_at_update(self) -> None:
        self._attr_native_value = self._voltalis_module.stop_modulation_manager.available_at
        self.async_write_ha_state()

    @cached_property
    def available(self) -> bool:  # pyright: ignore[reportIncompatibleMethodOverride]
        """The date is kept by the integration: it does not depend on Voltalis."""
        return True
