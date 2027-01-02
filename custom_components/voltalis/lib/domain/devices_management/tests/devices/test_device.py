"""Unit tests for Device."""

import pytest

from custom_components.voltalis.lib.domain.devices_management.devices.device_builder import DeviceBuilder
from custom_components.voltalis.lib.domain.devices_management.devices.device_enum import DeviceModeEnum


@pytest.mark.unit
@pytest.mark.parametrize(
    "available_modes,expected",
    [
        ([DeviceModeEnum.ECO, DeviceModeEnum.ON, DeviceModeEnum.COMFORT], DeviceModeEnum.COMFORT),
        ([DeviceModeEnum.ECO, DeviceModeEnum.ON], DeviceModeEnum.ON),
        ([DeviceModeEnum.ECO], None),
        ([], None),
    ],
)
def test_get_first_available_mode(available_modes: list[DeviceModeEnum], expected: DeviceModeEnum | None) -> None:
    """The order of preference decides, not the order of the device."""

    device = DeviceBuilder().with_available_modes(available_modes).build()

    assert device.get_first_available_mode(DeviceModeEnum.COMFORT, DeviceModeEnum.ON) is expected
