from enum import StrEnum


class DeviceCurrentPresetEnum(StrEnum):
    """Presets offered for a device (converted to Home Assistant values in apps/home_assistant/converters.py)"""

    COMFORT = "comfort"
    ECO = "eco"
    AWAY = "away"
    TEMPERATURE = "temperature"

    ON = "on"
    OFF = "off"
    AUTO = "auto"
