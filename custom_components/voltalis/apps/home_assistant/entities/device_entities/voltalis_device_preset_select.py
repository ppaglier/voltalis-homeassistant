from homeassistant.components.select import SelectEntity
from homeassistant.core import callback
from homeassistant.exceptions import HomeAssistantError
from propcache.api import cached_property

from custom_components.voltalis.apps.home_assistant.converters import (
    PRESET_FROM_HA,
    PRESET_TO_HA,
)
from custom_components.voltalis.apps.home_assistant.entities.base_entities.voltalis_device_entity import (
    VoltalisDeviceEntity,
)
from custom_components.voltalis.apps.home_assistant.entities.config_entry_data import VoltalisConfigEntry
from custom_components.voltalis.lib.application.devices_management.commands.set_device_preset_command import (
    SetDevicePresetCommand,
)
from custom_components.voltalis.lib.application.devices_management.dtos.device_dto import DeviceDto
from custom_components.voltalis.lib.application.devices_management.queries.get_device_preset_query import (
    GetDevicePresetQuery,
)
from custom_components.voltalis.lib.application.devices_management.queries.get_device_presets_query import (
    GetDevicePresetsQuery,
)
from custom_components.voltalis.lib.domain.devices_management.devices.device import Device
from custom_components.voltalis.lib.domain.devices_management.presets.preset_enum import DeviceCurrentPresetEnum


class VoltalisDevicePresetSelect(VoltalisDeviceEntity, SelectEntity):  # pyright: ignore[reportIncompatibleVariableOverride]
    """Select entity for Voltalis heating device mode."""

    _attr_translation_key = "device_preset"

    def __init__(self, entry: VoltalisConfigEntry, device: DeviceDto) -> None:
        """Initialize the program select entity."""
        super().__init__(entry, device, entry.runtime_data.voltalis_home_assistant_module.device_coordinator)

        result = self._voltalis_module.get_device_presets_handler.handle(
            GetDevicePresetsQuery(available_modes=device.available_modes)
        )

        self.__has_on_mode = result.has_on_mode
        self._attr_options = [PRESET_TO_HA[preset] for preset in result.presets]

    @property
    def _current_device(self) -> DeviceDto:
        """Get the current device data from coordinator."""
        device = self._voltalis_module.device_coordinator.data.get(self._device.id)
        return device if device else self._device

    @cached_property
    def icon(self) -> str:
        """Return the icon to use for this entity."""
        current = PRESET_FROM_HA.get(self.current_option) if self.current_option is not None else None
        if current is not None:
            if current == DeviceCurrentPresetEnum.COMFORT:
                return "mdi:home-thermometer"
            if current == DeviceCurrentPresetEnum.ECO:
                return "mdi:leaf"
            if current == DeviceCurrentPresetEnum.AWAY:
                return "mdi:snowflake-alert"
            if current == DeviceCurrentPresetEnum.TEMPERATURE:
                return "mdi:thermometer"
            if current == DeviceCurrentPresetEnum.ON:
                return "mdi:flash-outline"
            if current == DeviceCurrentPresetEnum.OFF:
                return "mdi:power"
            if current == DeviceCurrentPresetEnum.AUTO:
                return "mdi:autorenew"
        return "mdi:playlist-edit"

    @callback
    def _handle_coordinator_update(self) -> None:
        """Handle updated data from the coordinator."""
        device = self._voltalis_module.device_coordinator.data.get(self._device.id)
        if device is None:
            self._voltalis_module.logger.warning("Device %s not found in coordinator data", self._device.id)
            super()._handle_coordinator_update()
            return

        current_preset = self._voltalis_module.get_device_preset_handler.handle(
            GetDevicePresetQuery(
                is_on=device.programming.is_on,
                prog_type=device.programming.prog_type,
                mode=device.programming.mode,
            )
        )

        self._attr_current_option = PRESET_TO_HA[current_preset] if current_preset is not None else None
        # The base class invalidates cached properties (such as the icon), then writes the state
        super()._handle_coordinator_update()

    async def async_select_option(self, option: str) -> None:
        """Change the selected program mode."""

        device = self._current_device

        # Get manual setting ID
        if not device.manual_setting:
            raise HomeAssistantError(f"Manual setting not available for device {device.id}")

        await self._voltalis_module.set_device_preset_handler.handle(
            SetDevicePresetCommand(
                device=device,
                preset=PRESET_FROM_HA[option],
                duration_hours=None,  # Indefinite until user changes it again
                has_on_mode=self.__has_on_mode,
            )
        )

        # Refresh coordinator data
        await self.coordinator.async_request_refresh()

    # ------------------------------------------------------------------
    # Availability handling override
    # ------------------------------------------------------------------
    def _is_available_from_data(self, data: Device) -> bool:
        return data.programming.is_on is not None and data.programming.mode is not None
