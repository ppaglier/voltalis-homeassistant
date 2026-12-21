from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.const import EntityCategory
from homeassistant.core import callback
from propcache.api import cached_property

from custom_components.voltalis.apps.home_assistant.entities.base_entities.voltalis_device_entity import (
    VoltalisDeviceEntity,
)
from custom_components.voltalis.apps.home_assistant.entities.config_entry_data import VoltalisConfigEntry
from custom_components.voltalis.lib.application.devices_management.dtos.device_dto import DeviceDto
from custom_components.voltalis.lib.domain.devices_management.devices.device import Device
from custom_components.voltalis.lib.domain.programs_management.programs.program_enum import (
    ProgramTypeEnum,
)


class VoltalisDeviceProgrammingSensor(VoltalisDeviceEntity, SensorEntity):  # pyright: ignore[reportIncompatibleVariableOverride]
    """Sensor for programming of devices (manual, default, user, quick)."""

    _attr_device_class = SensorDeviceClass.ENUM
    _attr_translation_key = "device_programming"
    _attr_options = [option for option in ProgramTypeEnum]
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_entity_registry_enabled_default = False

    def __init__(self, entry: VoltalisConfigEntry, device: DeviceDto) -> None:
        """Initialize the sensor entity."""
        super().__init__(entry, device, entry.runtime_data.voltalis_home_assistant_module.device_coordinator)

    @cached_property
    def icon(self) -> str:
        """Return the icon to use for this entity."""
        current = self.native_value
        if current is not None:
            if current == ProgramTypeEnum.USER:
                return "mdi:calendar-account-outline"
            if current == ProgramTypeEnum.MANUAL:
                return "mdi:calendar-edit-outline"
            if current == ProgramTypeEnum.QUICK:
                return "mdi:calendar-clock-outline"
            return "mdi:calendar-blank-outline"
        return "mdi:calendar-minus"

    @callback
    def _handle_coordinator_update(self) -> None:
        """Handle updated data from the coordinator."""

        device = self._voltalis_module.device_coordinator.data.get(self._device.id)
        if device is None:
            self._voltalis_module.logger.warning("Device %s not found in coordinator data", self._device.id)
            return

        new_value = str(device.programming.prog_type)
        if new_value is None or self.native_value == new_value:
            return

        self._attr_native_value = new_value
        # The base class invalidates cached properties (such as the icon), then writes the state
        super()._handle_coordinator_update()

    # ------------------------------------------------------------------
    # Availability handling override
    # ------------------------------------------------------------------
    def _is_available_from_data(self, data: Device) -> bool:
        return data.programming.prog_type is not None
