import asyncio
from typing import Any

from homeassistant.components.water_heater import WaterHeaterEntity
from homeassistant.components.water_heater.const import WaterHeaterEntityFeature
from homeassistant.core import callback
from homeassistant.helpers.restore_state import RestoredExtraData, RestoreEntity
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
from custom_components.voltalis.lib.domain.programs_management.programs.program_enum import ProgramTypeEnum


class VoltalisWaterHeater(VoltalisDeviceEntity, WaterHeaterEntity, RestoreEntity):  # pyright: ignore[reportIncompatibleVariableOverride]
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
        # A cancelled action goes on: the next one must wait for its result
        self.__operation_lock = asyncio.Lock()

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
        """Set new operation mode from a library value. Any operation ends the away mode."""

        await self._voltalis_module.running_actions.async_run(self.__async_set_operation_and_end_away_mode(operation))

    async def __async_set_operation_and_end_away_mode(self, operation: WaterHeaterCurrentOperationEnum) -> None:
        async with self.__operation_lock, self._async_voltalis_action():
            await self.__async_send_operation(operation)
            # Only once Voltalis accepted the change
            self.__end_away_mode()

    async def __async_send_operation(self, operation: WaterHeaterCurrentOperationEnum) -> None:
        await self._voltalis_module.set_water_heater_operation_handler.handle(
            SetWaterHeaterOperationCommand(
                device=self._current_device,
                operation_mode=operation,
            )
        )

    # ------------------------------------------------------------------
    # Away mode handling
    # ------------------------------------------------------------------

    @callback
    def _handle_coordinator_update(self) -> None:
        """Handle updated data from the coordinator."""

        if (
            self._attr_is_away_mode_on
            and self.coordinator.last_update_success
            and self._device.id in self.coordinator.data
            and self.__current_operation is not WaterHeaterCurrentOperationEnum.OFF
        ):
            # Turned on elsewhere, for example in the Voltalis application
            self.__end_away_mode()
        super()._handle_coordinator_update()

    def __end_away_mode(self) -> None:
        self._attr_is_away_mode_on = False
        self.__before_away_mode_operation = None

    async def async_added_to_hass(self) -> None:
        """Restore the away mode, which Voltalis does not know."""

        last_data = await self.async_get_last_extra_data()
        if last_data is not None:
            stored = last_data.as_dict()
            operation = stored.get("before_away_mode_operation")
            self._attr_is_away_mode_on = stored.get("is_away_mode_on") is True
            self.__before_away_mode_operation = WATER_HEATER_OPERATION_FROM_HA.get(str(operation))
        # Last, because it writes the state
        await super().async_added_to_hass()

    @property
    def extra_restore_state_data(self) -> RestoredExtraData:
        """Return the data to restore after a restart or a reload."""

        operation = self.__before_away_mode_operation
        return RestoredExtraData(
            {
                "is_away_mode_on": self._attr_is_away_mode_on,
                "before_away_mode_operation": WATER_HEATER_OPERATION_TO_HA[operation] if operation else None,
            }
        )

    async def async_turn_away_mode_on(self) -> None:
        """Enable away mode by turning off the water heater."""

        # The operation to go back to must be kept, whatever happens to the caller
        await self._voltalis_module.running_actions.async_run(self.__async_turn_away_mode_on())

    async def __async_turn_away_mode_on(self) -> None:
        async with self.__operation_lock:
            if self._attr_is_away_mode_on:
                # The current operation is "off": the one to go back to is already known
                before_away_mode_operation = self.__before_away_mode_operation
            elif self._current_device.programming.prog_type is not ProgramTypeEnum.MANUAL:
                # "Off" can be a part of the planning
                before_away_mode_operation = WaterHeaterCurrentOperationEnum.AUTO
            else:
                before_away_mode_operation = self.__current_operation

            was_off = self.__current_operation is WaterHeaterCurrentOperationEnum.OFF
            was_forced_off = self.__is_forced_off
            is_accepted = False
            try:
                async with self._async_voltalis_action():
                    await self.__async_send_operation(WaterHeaterCurrentOperationEnum.OFF)
                    is_accepted = True
            finally:
                # Voltalis may have accepted a request that failed: the refreshed data tell it. If they are missing too,
                # the next ones end the away mode if it was not accepted
                if not self.coordinator.last_update_success:
                    is_accepted = is_accepted or not was_off
                elif self.__is_forced_off and not was_forced_off:
                    is_accepted = True
                if is_accepted:
                    self.__before_away_mode_operation = before_away_mode_operation
                    self._attr_is_away_mode_on = True
                    self.async_write_ha_state()

    @property
    def __is_forced_off(self) -> bool:
        """Off because of a manual setting, and not because of the planning."""

        return (
            self.__current_operation is WaterHeaterCurrentOperationEnum.OFF
            and self._current_device.programming.prog_type is ProgramTypeEnum.MANUAL
        )

    async def async_turn_away_mode_off(self) -> None:
        """Disable away mode by returning to the previous operation (automatic if it is unknown)."""

        await self._voltalis_module.running_actions.async_run(self.__async_turn_away_mode_off())

    async def __async_turn_away_mode_off(self) -> None:
        async with self.__operation_lock:
            if not self._attr_is_away_mode_on:
                # Nothing to leave: keep the operation that the user chose
                return
            async with self._async_voltalis_action():
                await self.__async_send_operation(
                    self.__before_away_mode_operation or WaterHeaterCurrentOperationEnum.AUTO
                )
                self.__end_away_mode()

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
