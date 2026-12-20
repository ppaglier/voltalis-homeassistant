from enum import StrEnum


class ClimateModeEnum(StrEnum):
    """Operating mode of a climate device (converted to HA HVACMode in apps/home_assistant/converters.py)."""

    OFF = "off"
    HEAT = "heat"
    AUTO = "auto"


class ClimateActionEnum(StrEnum):
    """What a climate device is doing (converted to HA HVACAction in apps/home_assistant/converters.py)."""

    OFF = "off"
    IDLE = "idle"
    HEATING = "heating"
