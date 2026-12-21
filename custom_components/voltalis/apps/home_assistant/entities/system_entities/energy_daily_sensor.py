from typing import Literal

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.const import UnitOfEnergy
from homeassistant.core import callback
from propcache.api import cached_property

from custom_components.voltalis.apps.home_assistant.entities.base_entities.voltalis_system_entity import (
    VoltalisSystemEntity,
)
from custom_components.voltalis.apps.home_assistant.entities.config_entry_data import VoltalisConfigEntry


class VoltalisSystemEnergyDailySensor(VoltalisSystemEntity, SensorEntity):  # pyright: ignore[reportIncompatibleVariableOverride]
    """References the daily energy of the voltalis system."""

    _attr_device_class = SensorDeviceClass.ENERGY
    _attr_state_class = None
    _attr_native_unit_of_measurement = UnitOfEnergy.WATT_HOUR

    def __init__(
        self,
        entry: VoltalisConfigEntry,
        sensor_type: Literal["peak", "off-peak"] | None,
    ) -> None:
        """Initialize the sensor entity."""

        suffix = f"_{sensor_type}" if sensor_type else ""
        self.__sensor_type = sensor_type
        self._attr_translation_key = f"system_energy_daily{suffix}"
        # Keep the entity ID the sensor had before its name mentioned the one-hour delay
        self.entity_id = f"sensor.voltalis_daily_energy{suffix.replace('-', '_')}"
        super().__init__(
            entry,
            entry.runtime_data.voltalis_home_assistant_module.device_energy_daily_coordinator,
        )

    @callback
    def _handle_coordinator_update(self) -> None:
        """Handle updated data from the coordinator."""

        devices_data = self._voltalis_module.device_energy_daily_coordinator.data
        new_value = sum(
            [
                (
                    record.total
                    if self.__sensor_type is None
                    else (record.peak or 0.0)
                    if self.__sensor_type == "peak"
                    else (record.off_peak or 0.0)
                )
                for device_data in devices_data.values()
                for record in device_data.daily_energy_records
            ],
            0.0,
        )
        self._attr_native_value = new_value
        # The base class invalidates cached properties (such as availability), then writes the state
        super()._handle_coordinator_update()

    # ------------------------------------------------------------------
    # Availability handling override
    # ------------------------------------------------------------------
    @cached_property
    def available(self) -> bool:  # pyright: ignore[reportIncompatibleMethodOverride]
        """Return if the entity is available."""
        if not self.coordinator.data:
            return False
        return self.coordinator.last_update_success

    def _is_available_from_data(self, data: float) -> bool:
        return True
