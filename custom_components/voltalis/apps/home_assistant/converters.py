"""Conversion tables between the library enums (lib/) and Home Assistant values.

The library never uses Home Assistant values, and entities never use library enum values as Home Assistant
states directly: everything goes through the tables below, in both directions. A change on either side
(Home Assistant constants, library enums) is then absorbed here, without touching the other side.

The Voltalis API <-> library direction lives in lib/infrastructure/dtos/voltalis_api/.

Changing a Home Assistant value below changes an entity state seen by users (automations, translations):
keep them stable.
"""

from enum import Enum

from homeassistant.components.climate.const import (
    PRESET_AWAY,
    PRESET_COMFORT,
    PRESET_ECO,
    PRESET_NONE,
    HVACAction,
    HVACMode,
)

from custom_components.voltalis.lib.application.devices_management.handlers.devices.get_device_mode_handler import (
    DeviceCurrentModeEnum,
)
from custom_components.voltalis.lib.domain.devices_management.climates.climate_enum import (
    ClimateActionEnum,
    ClimateModeEnum,
)
from custom_components.voltalis.lib.domain.devices_management.presets.preset_enum import DeviceCurrentPresetEnum
from custom_components.voltalis.lib.domain.devices_management.water_heaters.water_heater_current_operations_enum import (  # noqa: E501
    WaterHeaterCurrentOperationEnum,
)


def _invert[K: Enum, V](mapping: dict[K, V]) -> dict[V, K]:
    """Build the reverse table, refusing a table that is not one-to-one."""
    inverted = {value: key for key, value in mapping.items()}
    if len(inverted) != len(mapping):
        raise ValueError(f"Conversion table is not one-to-one: {mapping}")
    return inverted


# ----------------------------------------------------------------------
# Climate HVAC mode
# ----------------------------------------------------------------------
CLIMATE_MODE_TO_HA: dict[ClimateModeEnum, HVACMode] = {
    ClimateModeEnum.OFF: HVACMode.OFF,
    ClimateModeEnum.HEAT: HVACMode.HEAT,
    ClimateModeEnum.AUTO: HVACMode.AUTO,
}
CLIMATE_MODE_FROM_HA = _invert(CLIMATE_MODE_TO_HA)

# ----------------------------------------------------------------------
# Climate HVAC action
# ----------------------------------------------------------------------
CLIMATE_ACTION_TO_HA: dict[ClimateActionEnum, HVACAction] = {
    ClimateActionEnum.OFF: HVACAction.OFF,
    ClimateActionEnum.IDLE: HVACAction.IDLE,
    ClimateActionEnum.HEATING: HVACAction.HEATING,
}
CLIMATE_ACTION_FROM_HA = _invert(CLIMATE_ACTION_TO_HA)

# ----------------------------------------------------------------------
# Device presets (climate preset_mode, preset select, set_manual_mode service)
# ----------------------------------------------------------------------
PRESET_TO_HA: dict[DeviceCurrentPresetEnum, str] = {
    DeviceCurrentPresetEnum.COMFORT: PRESET_COMFORT,
    DeviceCurrentPresetEnum.ECO: PRESET_ECO,
    DeviceCurrentPresetEnum.AWAY: PRESET_AWAY,
    DeviceCurrentPresetEnum.TEMPERATURE: "temperature",
    DeviceCurrentPresetEnum.ON: "on",
    DeviceCurrentPresetEnum.OFF: PRESET_NONE,
    DeviceCurrentPresetEnum.AUTO: "auto",
}
PRESET_FROM_HA = _invert(PRESET_TO_HA)

# ----------------------------------------------------------------------
# Device current mode (current mode sensor)
# ----------------------------------------------------------------------
DEVICE_MODE_TO_HA: dict[DeviceCurrentModeEnum, str] = {
    DeviceCurrentModeEnum.COMFORT: PRESET_COMFORT,
    DeviceCurrentModeEnum.ECO: PRESET_ECO,
    DeviceCurrentModeEnum.AWAY: PRESET_AWAY,
    DeviceCurrentModeEnum.TEMPERATURE: "temperature",
    DeviceCurrentModeEnum.ON: "on",
    DeviceCurrentModeEnum.OFF: PRESET_NONE,
    DeviceCurrentModeEnum.AUTO: "auto",
}
DEVICE_MODE_FROM_HA = _invert(DEVICE_MODE_TO_HA)

# ----------------------------------------------------------------------
# Water heater operation
# ----------------------------------------------------------------------
WATER_HEATER_OPERATION_TO_HA: dict[WaterHeaterCurrentOperationEnum, str] = {
    WaterHeaterCurrentOperationEnum.ON: "on",
    WaterHeaterCurrentOperationEnum.OFF: "off",
    WaterHeaterCurrentOperationEnum.AUTO: "auto",
}
WATER_HEATER_OPERATION_FROM_HA = _invert(WATER_HEATER_OPERATION_TO_HA)
