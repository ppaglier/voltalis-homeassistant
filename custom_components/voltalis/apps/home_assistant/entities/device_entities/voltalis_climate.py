from typing import Any

from homeassistant.components.climate import ClimateEntity
from homeassistant.components.climate.const import ATTR_HVAC_MODE, ClimateEntityFeature, HVACAction, HVACMode
from homeassistant.const import ATTR_TEMPERATURE
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from propcache.api import cached_property

from custom_components.voltalis.apps.home_assistant.converters import (
    CLIMATE_ACTION_TO_HA,
    CLIMATE_MODE_FROM_HA,
    CLIMATE_MODE_TO_HA,
    PRESET_FROM_HA,
    PRESET_TO_HA,
)
from custom_components.voltalis.apps.home_assistant.entities.base_entities.voltalis_device_entity import (
    VoltalisDeviceEntity,
)
from custom_components.voltalis.apps.home_assistant.entities.config_entry_data import VoltalisConfigEntry
from custom_components.voltalis.const import (
    CLIMATE_BOOST_DURATION,
    CLIMATE_BOOST_TEMP_INCREASE,
    CLIMATE_TEMP_STEP,
    CLIMATE_UNIT,
    DOMAIN,
)
from custom_components.voltalis.lib.application.devices_management.commands.disable_manual_mode_command import (
    DisableManualModeCommand,
)
from custom_components.voltalis.lib.application.devices_management.commands.set_climate_action_command import (
    SetClimateActionCommand,
)
from custom_components.voltalis.lib.application.devices_management.commands.set_device_preset_command import (
    SetDevicePresetCommand,
)
from custom_components.voltalis.lib.application.devices_management.commands.set_device_temperature_command import (
    SetDeviceTemperatureCommand,
)
from custom_components.voltalis.lib.application.devices_management.commands.turn_off_device_command import (
    TurnOffDeviceCommand,
)
from custom_components.voltalis.lib.application.devices_management.dtos.device_dto import DeviceDto
from custom_components.voltalis.lib.application.devices_management.queries.get_climate_action_query import (
    GetClimateActionQuery,
)
from custom_components.voltalis.lib.application.devices_management.queries.get_climate_mode_query import (
    GetClimateModeQuery,
)
from custom_components.voltalis.lib.application.devices_management.queries.get_device_preset_query import (
    GetDevicePresetQuery,
)
from custom_components.voltalis.lib.application.devices_management.queries.get_device_presets_query import (
    GetDevicePresetsQuery,
)
from custom_components.voltalis.lib.domain.devices_management.climates.climate_enum import (
    ClimateActionEnum,
    ClimateModeEnum,
)
from custom_components.voltalis.lib.domain.devices_management.devices.device import Device
from custom_components.voltalis.lib.domain.devices_management.devices.device_enum import DeviceModeEnum
from custom_components.voltalis.lib.domain.devices_management.presets.preset_enum import DeviceCurrentPresetEnum


class VoltalisClimate(VoltalisDeviceEntity, ClimateEntity):  # pyright: ignore[reportIncompatibleVariableOverride]
    """Climate entity for Voltalis heating devices."""

    _attr_native_temperature_unit = CLIMATE_UNIT
    _attr_hvac_modes = list(CLIMATE_MODE_TO_HA.values())
    _attr_target_temperature_step = CLIMATE_TEMP_STEP
    _attr_translation_key = "climate"

    def __init__(self, entry: VoltalisConfigEntry, device: DeviceDto) -> None:
        """Initialize the climate entity."""
        super().__init__(entry, device, entry.runtime_data.voltalis_home_assistant_module.device_coordinator)
        # We don't set name there because this is only one entity per device
        # and the device name is already used for the main entity.
        self._attr_name = None

        self._attr_min_temp = self._voltalis_module.config.climate_min_temp
        self._attr_max_temp = self._voltalis_module.config.climate_max_temp

        result = self._voltalis_module.get_device_presets_handler.handle(
            GetDevicePresetsQuery(
                available_modes=device.available_modes,
                climate_mode=True,
            )
        )

        self._attr_preset_modes = [PRESET_TO_HA[preset] for preset in result.presets]

        # Determine supported features
        features = ClimateEntityFeature.TURN_ON | ClimateEntityFeature.TURN_OFF

        # Add preset mode support if device has available modes other than DeviceCurrentPresetEnum.OFF
        if len(self._attr_preset_modes) > 1:
            features |= ClimateEntityFeature.PRESET_MODE

        # Only add temperature control if device supports TEMPERATURE mode
        if DeviceModeEnum.TEMPERATURE in self._device.available_modes:
            features |= ClimateEntityFeature.TARGET_TEMPERATURE

        self._attr_supported_features = features

    @property
    def _current_device(self) -> DeviceDto:
        """Get the current device data from coordinator."""
        device = self._voltalis_module.device_coordinator.data.get(self._device.id)
        return device if device else self._device

    # ------------------------------------------------------------------
    # Temperature handling
    # ------------------------------------------------------------------

    @cached_property
    def native_current_temperature(self) -> float | None:
        """Return the current temperature."""
        # API doesn't provide current temperature yet
        return None

    @cached_property
    def native_target_temperature(self) -> float | None:
        """Return the target temperature."""
        device = self._current_device
        if not device.programming:
            return None

        temp = device.programming.temperature_target
        if temp is not None:
            return temp

        # Fallback to default temperature if available
        return device.programming.default_temperature

    async def async_set_temperature(self, **kwargs: Any) -> None:
        """Set new target temperature, and the HVAC mode given with it."""

        hvac_mode = kwargs.get(ATTR_HVAC_MODE)
        if hvac_mode is not None and hvac_mode not in self.hvac_modes:
            # Home Assistant does not check it in this action
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="mode_not_supported",
                translation_placeholders={"mode": str(hvac_mode), "modes": ", ".join(self.hvac_modes)},
            )
        if hvac_mode is not None and hvac_mode != HVACMode.HEAT:
            # A temperature is a manual setting: it applies neither when off nor during the automatic planning
            await self.async_set_hvac_mode(hvac_mode)
            return

        async with self._async_voltalis_action():
            await self._voltalis_module.set_device_temperature_handler.handle(
                SetDeviceTemperatureCommand(
                    device=self._current_device,
                    mode=DeviceModeEnum.TEMPERATURE,
                    temperature=kwargs.get(ATTR_TEMPERATURE),
                )
            )

    # ------------------------------------------------------------------
    # HVAC mode handling
    # ------------------------------------------------------------------

    @cached_property
    def hvac_mode(self) -> HVACMode:
        """Return current HVAC mode."""
        device = self._current_device

        climate_mode = self._voltalis_module.get_climate_mode_handler.handle(
            GetClimateModeQuery(
                is_on=device.programming.is_on,
                prog_type=device.programming.prog_type,
            )
        )
        return CLIMATE_MODE_TO_HA[climate_mode]

    @cached_property
    def hvac_action(self) -> HVACAction:
        """Return current HVAC action."""
        device = self._current_device

        climate_action = self._voltalis_module.get_climate_action_handler.handle(
            GetClimateActionQuery(
                is_on=device.programming.is_on,
                mode=device.programming.mode,
            )
        )
        return CLIMATE_ACTION_TO_HA[climate_action]

    async def async_set_hvac_mode(self, hvac_mode: HVACMode) -> None:
        """Set new HVAC mode."""

        mode_to_action = {
            ClimateModeEnum.OFF: ClimateActionEnum.OFF,
            ClimateModeEnum.HEAT: ClimateActionEnum.HEATING,
            ClimateModeEnum.AUTO: ClimateActionEnum.IDLE,
        }

        async with self._async_voltalis_action():
            await self._voltalis_module.set_climate_action_handler.handle(
                SetClimateActionCommand(
                    device=self._current_device,
                    action=mode_to_action[CLIMATE_MODE_FROM_HA[hvac_mode]],
                )
            )

    async def async_turn_on(self) -> None:
        """Turn the entity on."""

        async with self._async_voltalis_action():
            await self._voltalis_module.set_device_temperature_handler.handle(
                SetDeviceTemperatureCommand(
                    device=self._current_device,
                    mode=self._current_device.programming.mode or DeviceModeEnum.ECO,
                )
            )

    async def async_turn_off(self) -> None:
        """Turn the entity off."""

        async with self._async_voltalis_action():
            await self._voltalis_module.turn_off_device_handler.handle(
                TurnOffDeviceCommand(device=self._current_device)
            )

    # ------------------------------------------------------------------
    # Preset mode handling
    # ------------------------------------------------------------------

    @cached_property
    def preset_mode(self) -> str | None:
        """Return current preset mode."""
        device = self._current_device

        preset = self._voltalis_module.get_device_preset_handler.handle(
            GetDevicePresetQuery(
                is_on=device.programming.is_on,
                prog_type=device.programming.prog_type,
                mode=device.programming.mode,
                climate_mode=True,
            )
        )
        return PRESET_TO_HA[preset] if preset is not None else None

    async def async_set_preset_mode(self, preset_mode: str) -> None:
        """Set new preset mode."""

        async with self._async_voltalis_action():
            await self._voltalis_module.set_device_preset_handler.handle(
                SetDevicePresetCommand(
                    device=self._current_device,
                    preset=self.__preset_from_ha(preset_mode),
                    climate_mode=True,
                )
            )

    @staticmethod
    def __preset_from_ha(preset_mode: str) -> DeviceCurrentPresetEnum:
        """Convert a Home Assistant preset to a library preset, rejecting unknown values."""
        preset = PRESET_FROM_HA.get(preset_mode)
        if preset is None:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="mode_not_supported",
                translation_placeholders={"mode": preset_mode, "modes": ", ".join(PRESET_FROM_HA)},
            )
        return preset

    # ------------------------------------------------------------------
    # Availability handling override
    # ------------------------------------------------------------------
    def _is_available_from_data(self, data: Device) -> bool:
        return data.programming.is_on is not None and data.programming.mode is not None

    # ------------------------------------------------------------------
    # Service action methods
    # ------------------------------------------------------------------
    def __check_temperature(self, temperature: float | None) -> None:
        """Apply the limits of the climate entity, like Home Assistant does for its own actions."""

        if temperature is None or self.min_temp <= temperature <= self.max_temp:
            return
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="temperature_out_of_range",
            translation_placeholders={
                "temperature": str(temperature),
                "min_temp": str(self.min_temp),
                "max_temp": str(self.max_temp),
            },
        )

    def __check_preset(self, preset_mode: str) -> None:
        """Refuse a preset that the device does not have."""

        result = self._voltalis_module.get_device_presets_handler.handle(
            GetDevicePresetsQuery(available_modes=self._device.available_modes, climate_mode=False)
        )
        presets = [PRESET_TO_HA[preset] for preset in result.presets]
        if preset_mode not in presets:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="mode_not_supported",
                translation_placeholders={"mode": preset_mode, "modes": ", ".join(presets)},
            )

    async def async_service_set_manual_mode(
        self,
        preset_mode: str | None = None,
        temperature: float | None = None,
        duration_hours: float | None = None,
    ) -> None:
        """Service action to set manual mode with preset or temperature."""

        self.__check_temperature(temperature)

        if preset_mode is not None:
            self.__check_preset(preset_mode)
            async with self._async_voltalis_action():
                await self._voltalis_module.set_device_preset_handler.handle(
                    SetDevicePresetCommand(
                        device=self._current_device,
                        temperature=temperature,
                        preset=self.__preset_from_ha(preset_mode),
                        duration_hours=duration_hours,
                    )
                )

            return

        target_mode = self._current_device.programming.mode or DeviceModeEnum.ECO
        # Determine the mode to use
        if temperature is not None:
            # Use TEMPERATURE mode if temperature is specified
            self.__check_preset(PRESET_TO_HA[DeviceCurrentPresetEnum.TEMPERATURE])
            target_mode = DeviceModeEnum.TEMPERATURE

        async with self._async_voltalis_action():
            await self._voltalis_module.set_device_temperature_handler.handle(
                SetDeviceTemperatureCommand(
                    device=self._current_device,
                    mode=target_mode,
                    temperature=temperature,
                    duration_hours=duration_hours,
                )
            )

    async def async_service_disable_manual_mode(self) -> None:
        """Service action to disable manual mode and return to automatic planning."""

        async with self._async_voltalis_action():
            await self._voltalis_module.disable_manual_mode_handler.handle(
                DisableManualModeCommand(device=self._current_device)
            )

    async def async_service_set_quick_boost(
        self,
        duration_hours: float = CLIMATE_BOOST_DURATION,
        temperature: float | None = None,
    ) -> None:
        """Service action to quickly boost heating for a short period."""

        self.__check_temperature(temperature)
        device = self._current_device

        if device.manual_setting is None:
            raise HomeAssistantError(translation_domain=DOMAIN, translation_key="manual_setting_not_supported")

        # Some devices only have the "on" mode, or only a temperature
        target_mode = device.get_first_available_mode(
            DeviceModeEnum.COMFORT, DeviceModeEnum.ON, DeviceModeEnum.TEMPERATURE
        )
        target_temp = min(
            self._voltalis_module.config.default_comfort_temp + CLIMATE_BOOST_TEMP_INCREASE, self.max_temp
        )

        # In temperature mode, the comfort mode could be colder than the current target: a boost never lowers it
        current_temp = device.programming.temperature_target
        if device.programming.mode is DeviceModeEnum.TEMPERATURE and current_temp is not None:
            target_mode = DeviceModeEnum.TEMPERATURE
            # A temporary setting can be a boost (Voltalis does not tell it): do not add up the increases
            is_temporary = device.manual_setting.enabled and device.manual_setting.end_date is not None
            increase = 0 if is_temporary else CLIMATE_BOOST_TEMP_INCREASE
            boosted_temp = max(target_temp, current_temp + increase)
            target_temp = max(current_temp, min(boosted_temp, self.max_temp))

        # Determine the mode to use
        if temperature is not None:
            # Use TEMPERATURE mode if temperature is specified
            self.__check_preset(PRESET_TO_HA[DeviceCurrentPresetEnum.TEMPERATURE])
            target_mode = DeviceModeEnum.TEMPERATURE
            target_temp = temperature

        if target_mode is None:
            raise ServiceValidationError(translation_domain=DOMAIN, translation_key="quick_boost_not_supported")

        async with self._async_voltalis_action():
            await self._voltalis_module.set_device_temperature_handler.handle(
                SetDeviceTemperatureCommand(
                    device=device,
                    mode=target_mode,
                    temperature=target_temp,
                    duration_hours=duration_hours,
                )
            )
