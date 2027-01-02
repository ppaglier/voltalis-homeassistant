from typing import Any

from homeassistant.components.water_heater import WaterHeaterEntity
from homeassistant.components.water_heater.const import WaterHeaterEntityFeature
from homeassistant.core import callback
from propcache.api import cached_property

from custom_components.voltalis.apps.home_assistant.converters import (
    WATER_HEATER_OPERATION_FROM_HA,
    WATER_HEATER_OPERATION_TO_HA,
)
from custom_components.voltalis.apps.home_assistant.entities.base_entities.voltalis_device_entity import (
    VoltalisDeviceEntity,
)
from custom_components.voltalis.apps.home_assistant.entities.config_entry_data import VoltalisConfigEntry
from custom_components.voltalis.const import CLIMATE_UNIT
from custom_components.voltalis.lib.application.devices_management.commands.set_water_heater_operation_command import (
    SetWaterHeaterOperationCommand,
)
from custom_components.voltalis.lib.application.devices_management.dtos.device_dto import DeviceDto
from custom_components.voltalis.lib.application.devices_management.queries.get_water_heater_current_operation_query import (  # noqa: E501
    GetWaterHeaterCurrentOperationQuery,
)
from custom_components.voltalis.lib.domain.devices_management.devices.device import Device
from custom_components.voltalis.lib.domain.devices_management.water_heaters.water_heater_current_operations_enum import (  # noqa: E501
    WaterHeaterCurrentOperationEnum,
)


class VoltalisWaterHeater(VoltalisDeviceEntity, WaterHeaterEntity):  # pyright: ignore[reportIncompatibleVariableOverride]
    """Water heater entity for Voltalis water heater devices.

    This is a relay controller with 3 states:
    - ON: Manually forced on
    - OFF: Manually forced off (cut off regardless of HP/HC contactor)
    - AUTO: Voltalis controls the device according to its programming

    Note: When ON, it doesn't mean actively heating - depends on HP/HC contactors.
    """

    _attr_native_temperature_unit = CLIMATE_UNIT
    _attr_translation_key = "water_heater"

    def __init__(self, entry: VoltalisConfigEntry, device: DeviceDto) -> None:
        """Initialize the water heater entity."""
        super().__init__(entry, device, entry.runtime_data.voltalis_home_assistant_module.device_coordinator)
        # We don't set name there because this is only one entity per device
        # and the device name is already used for the main entity.
        self._attr_name = None

        # Water heater supports ON/OFF and operation modes (ON, OFF, AUTO)
        self._attr_supported_features = (
            WaterHeaterEntityFeature.ON_OFF
            | WaterHeaterEntityFeature.OPERATION_MODE
            | WaterHeaterEntityFeature.AWAY_MODE
        )
        self._attr_operation_list = list(WATER_HEATER_OPERATION_TO_HA.values())
        self._attr_is_away_mode_on = False
        self.__before_away_mode_operation: WaterHeaterCurrentOperationEnum | None = None
        # An answer requested before the away mode can still arrive: it must not end it
        self.__is_away_mode_confirmed = False

    @property
    def _current_device(self) -> DeviceDto:
        """Get the current device data from coordinator."""
        device = self._voltalis_module.device_coordinator.data.get(self._device.id)
        return device if device else self._device

    @cached_property
    def icon(self) -> str:
        """Return the icon to use for this entity."""
        current = self.__current_operation
        if current is not None:
            if current == WaterHeaterCurrentOperationEnum.ON:
                return "mdi:water-boiler"
            if current == WaterHeaterCurrentOperationEnum.OFF:
                return "mdi:water-boiler-off"
            if current == WaterHeaterCurrentOperationEnum.AUTO:
                return "mdi:water-boiler-auto"
        return "mdi:water-boiler-alert"

    # ------------------------------------------------------------------
    # Operation mode handling
    # ------------------------------------------------------------------

    @property
    def __current_operation(self) -> WaterHeaterCurrentOperationEnum | None:
        """Current operation as a library value."""
        device = self._current_device

        return self._voltalis_module.get_water_heater_current_operation_handler.handle(
            GetWaterHeaterCurrentOperationQuery(
                is_on=device.programming.is_on,
                prog_type=device.programming.prog_type,
            )
        )

    @cached_property
    def current_operation(self) -> str | None:
        """Return current operation mode: on, off, or auto."""
        operation = self.__current_operation
        return WATER_HEATER_OPERATION_TO_HA[operation] if operation is not None else None

    async def async_set_operation_mode(self, operation_mode: str) -> None:
        """Set new operation mode: on, off, or auto."""
        await self.__async_set_operation(WATER_HEATER_OPERATION_FROM_HA[operation_mode])

    async def __async_set_operation(self, operation: WaterHeaterCurrentOperationEnum) -> None:
        """Set new operation mode from a library value."""

        async with self._async_voltalis_action():
            await self._voltalis_module.set_water_heater_operation_handler.handle(
                SetWaterHeaterOperationCommand(
                    device=self._current_device,
                    operation_mode=operation,
                )
            )
            # Only once Voltalis accepted the change. Any operation ends the away mode
            self.__set_away_mode(False)
            self.async_write_ha_state()

    # ------------------------------------------------------------------
    # Away mode handling
    # ------------------------------------------------------------------

    @callback
    def _handle_coordinator_update(self) -> None:
        """Handle updated data from the coordinator."""

        if self._attr_is_away_mode_on and self._device.id in self.coordinator.data:
            if self.__current_operation is WaterHeaterCurrentOperationEnum.OFF:
                self.__is_away_mode_confirmed = True
            elif self.__is_away_mode_confirmed:
                # Turned on elsewhere, for example in the Voltalis application
                self.__set_away_mode(False)
        super()._handle_coordinator_update()

    def __set_away_mode(self, is_on: bool) -> None:
        self._attr_is_away_mode_on = is_on
        self.__is_away_mode_confirmed = False

    async def async_turn_away_mode_on(self) -> None:
        """Enable away mode by turning off the water heater."""

        if self._attr_is_away_mode_on:
            # The operation to go back to is already known: the current one is "off"
            return

        before_away_mode_operation = self.__current_operation
        await self.__async_set_operation(WaterHeaterCurrentOperationEnum.OFF)
        self.__before_away_mode_operation = before_away_mode_operation
        self.__set_away_mode(True)
        self.__is_away_mode_confirmed = self.__current_operation is WaterHeaterCurrentOperationEnum.OFF
        self.async_write_ha_state()

    async def async_turn_away_mode_off(self) -> None:
        """Disable away mode by returning to the previous operation (automatic if it is unknown)."""

        await self.__async_set_operation(self.__before_away_mode_operation or WaterHeaterCurrentOperationEnum.AUTO)
        self.__before_away_mode_operation = None

    # ------------------------------------------------------------------
    # On/Off handling
    # ------------------------------------------------------------------

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Turn the water heater on."""
        await self.__async_set_operation(WaterHeaterCurrentOperationEnum.ON)

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Turn the water heater off."""
        await self.__async_set_operation(WaterHeaterCurrentOperationEnum.OFF)

    # ------------------------------------------------------------------
    # Availability handling override
    # ------------------------------------------------------------------
    def _is_available_from_data(self, data: Device) -> bool:
        return data.programming.is_on is not None and data.programming.mode is not None
