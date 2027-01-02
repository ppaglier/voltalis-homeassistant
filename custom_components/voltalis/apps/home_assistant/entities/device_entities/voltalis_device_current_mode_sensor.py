from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.core import callback
from propcache.api import cached_property

from custom_components.voltalis.apps.home_assistant.converters import (
    DEVICE_MODE_FROM_HA,
    DEVICE_MODE_TO_HA,
)
from custom_components.voltalis.apps.home_assistant.entities.base_entities.voltalis_device_entity import (
    VoltalisDeviceEntity,
)
from custom_components.voltalis.apps.home_assistant.entities.config_entry_data import VoltalisConfigEntry
from custom_components.voltalis.lib.application.devices_management.dtos.device_dto import DeviceDto
from custom_components.voltalis.lib.application.devices_management.handlers.devices.get_device_mode_handler import (
    DeviceCurrentModeEnum,
)
from custom_components.voltalis.lib.application.devices_management.queries.get_device_mode_query import (
    GetDeviceModeQuery,
)
from custom_components.voltalis.lib.domain.devices_management.devices.device import Device


class VoltalisDeviceCurrentModeSensor(VoltalisDeviceEntity, SensorEntity):  # pyright: ignore[reportIncompatibleVariableOverride]
    """Select entity for Voltalis heating device mode."""

    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = list(DEVICE_MODE_TO_HA.values())
    _attr_translation_key = "device_current_mode"

    def __init__(self, entry: VoltalisConfigEntry, device: DeviceDto) -> None:
        """Initialize the sensor entity."""
        super().__init__(entry, device, entry.runtime_data.voltalis_home_assistant_module.device_coordinator)

    @cached_property
    def icon(self) -> str:
        """Return the icon to use for this entity."""
        current = DEVICE_MODE_FROM_HA.get(str(self.native_value)) if self.native_value is not None else None
        if current is not None:
            if current == DeviceCurrentModeEnum.COMFORT:
                return "mdi:home-thermometer"
            if current == DeviceCurrentModeEnum.ECO:
                return "mdi:leaf"
            if current == DeviceCurrentModeEnum.AWAY:
                return "mdi:snowflake-alert"
            if current == DeviceCurrentModeEnum.TEMPERATURE:
                return "mdi:thermometer"
            if current == DeviceCurrentModeEnum.ON:
                return "mdi:flash-outline"
            if current == DeviceCurrentModeEnum.OFF:
                return "mdi:power"
        return "mdi:eye-off"

    @callback
    def _handle_coordinator_update(self) -> None:
        """Handle updated data from the coordinator."""

        device = self._voltalis_module.device_coordinator.data.get(self._device.id)
        if device is None:
            self._voltalis_module.logger.warning("Device %s not found in coordinator data", self._device.id)
            super()._handle_coordinator_update()
            return

        # Check if device is off
        current_mode = self._voltalis_module.get_device_mode_handler.handle(
            GetDeviceModeQuery(
                is_on=device.programming.is_on,
                mode=device.programming.mode,
            )
        )
        self._attr_native_value = DEVICE_MODE_TO_HA[current_mode] if current_mode is not None else None

        # The base class invalidates cached properties (such as the icon), then writes the state
        super()._handle_coordinator_update()

    def _is_available_from_data(self, data: Device) -> bool:
        return data.programming.mode is not None
