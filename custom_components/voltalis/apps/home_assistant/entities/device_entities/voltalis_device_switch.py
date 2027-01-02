from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.core import callback

from custom_components.voltalis.apps.home_assistant.entities.base_entities.voltalis_device_entity import (
    VoltalisDeviceEntity,
)
from custom_components.voltalis.apps.home_assistant.entities.config_entry_data import VoltalisConfigEntry
from custom_components.voltalis.lib.application.devices_management.commands.set_device_temperature_command import (
    SetDeviceTemperatureCommand,
)
from custom_components.voltalis.lib.application.devices_management.commands.turn_off_device_command import (
    TurnOffDeviceCommand,
)
from custom_components.voltalis.lib.application.devices_management.dtos.device_dto import DeviceDto
from custom_components.voltalis.lib.domain.devices_management.devices.device import Device
from custom_components.voltalis.lib.domain.devices_management.devices.device_enum import DeviceModeEnum


class VoltalisDeviceSwitch(VoltalisDeviceEntity, SwitchEntity):  # pyright: ignore[reportIncompatibleVariableOverride]
    """Switch entity for Voltalis heating device on/off state."""

    _attr_translation_key = "device_switch"

    def __init__(self, entry: VoltalisConfigEntry, device: DeviceDto) -> None:
        """Initialize the program select entity."""
        super().__init__(entry, device, entry.runtime_data.voltalis_home_assistant_module.device_coordinator)

        # The mode that heats the most, among those of the device
        self.__on_mode = (
            device.get_first_available_mode(
                DeviceModeEnum.ON,
                DeviceModeEnum.COMFORT,
                DeviceModeEnum.TEMPERATURE,
                DeviceModeEnum.ECO,
                DeviceModeEnum.AWAY,
            )
            or DeviceModeEnum.COMFORT
        )

    @property
    def _current_device(self) -> DeviceDto:
        """Get the current device data from coordinator."""
        device = self._voltalis_module.device_coordinator.data.get(self._device.id)
        return device if device else self._device

    @callback
    def _handle_coordinator_update(self) -> None:
        """Handle updated data from the coordinator."""
        device = self._voltalis_module.device_coordinator.data.get(self._device.id)
        if device is None:
            self._voltalis_module.logger.debug("Device %s not found in coordinator data", self._device.id)
            super()._handle_coordinator_update()
            return

        self._attr_is_on = device.programming.is_on
        super()._handle_coordinator_update()

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Turn the entity on."""
        await self.__toggle(is_on=True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Turn the entity off."""
        await self.__toggle(is_on=False)

    # ------------------------------------------------------------------
    # Internal helper methods
    # ------------------------------------------------------------------

    async def __toggle(self, is_on: bool) -> None:
        """Set manual mode for the device.

        When turning on, forces the mode that heats the most, for immediate heating.
        When turning off, maintains current mode.
        """

        if not is_on:
            async with self._async_voltalis_action():
                await self._voltalis_module.turn_off_device_handler.handle(
                    TurnOffDeviceCommand(
                        device=self._current_device,
                        duration_hours=None,  # Indefinite until user turns it back on
                    )
                )
            return

        async with self._async_voltalis_action():
            await self._voltalis_module.set_device_temperature_handler.handle(
                SetDeviceTemperatureCommand(
                    device=self._current_device,
                    mode=self.__on_mode,
                    duration_hours=None,  # Indefinite until user turns it back off
                )
            )

    # ------------------------------------------------------------------
    # Availability handling override
    # ------------------------------------------------------------------
    def _is_available_from_data(self, data: Device) -> bool:
        return data.programming.is_on is not None
