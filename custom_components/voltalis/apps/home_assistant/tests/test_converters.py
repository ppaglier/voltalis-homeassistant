from enum import Enum

import pytest
from homeassistant.components.climate.const import HVACAction, HVACMode

from custom_components.voltalis.apps.home_assistant import converters

TABLES = [
    (converters.CLIMATE_MODE_TO_HA, converters.CLIMATE_MODE_FROM_HA),
    (converters.CLIMATE_ACTION_TO_HA, converters.CLIMATE_ACTION_FROM_HA),
    (converters.PRESET_TO_HA, converters.PRESET_FROM_HA),
    (converters.DEVICE_MODE_TO_HA, converters.DEVICE_MODE_FROM_HA),
    (converters.WATER_HEATER_OPERATION_TO_HA, converters.WATER_HEATER_OPERATION_FROM_HA),
]


@pytest.mark.unit
@pytest.mark.parametrize(("to_ha", "from_ha"), TABLES)
def test_every_library_value_converts_both_ways(to_ha: dict, from_ha: dict) -> None:
    library_enum: type[Enum] = type(next(iter(to_ha)))

    assert set(to_ha) == set(library_enum), "a library value has no Home Assistant value"
    for library_value, ha_value in to_ha.items():
        assert from_ha[ha_value] is library_value


@pytest.mark.unit
def test_climate_tables_cover_every_home_assistant_value_used() -> None:
    assert set(converters.CLIMATE_MODE_FROM_HA) == {HVACMode.OFF, HVACMode.HEAT, HVACMode.AUTO}
    assert set(converters.CLIMATE_ACTION_FROM_HA) == {HVACAction.OFF, HVACAction.IDLE, HVACAction.HEATING}


@pytest.mark.unit
def test_home_assistant_states_stay_stable() -> None:
    """These values are entity states seen by users: changing one breaks their automations."""
    assert sorted(converters.PRESET_TO_HA.values()) == ["auto", "away", "comfort", "eco", "none", "on", "temperature"]
    assert sorted(converters.DEVICE_MODE_TO_HA.values()) == [
        "auto",
        "away",
        "comfort",
        "eco",
        "none",
        "on",
        "temperature",
    ]
    assert sorted(converters.WATER_HEATER_OPERATION_TO_HA.values()) == ["auto", "off", "on"]


@pytest.mark.unit
def test_invert_refuses_a_table_that_is_not_one_to_one() -> None:
    with pytest.raises(ValueError):
        converters._invert({HVACMode.OFF: "x", HVACMode.HEAT: "x"})
