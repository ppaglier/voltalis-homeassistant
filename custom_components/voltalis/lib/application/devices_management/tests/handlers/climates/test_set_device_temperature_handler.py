from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pytest

from custom_components.voltalis.lib.application.devices_management.commands.set_device_temperature_command import (
    SetDeviceTemperatureCommand,
)
from custom_components.voltalis.lib.application.devices_management.dtos.device_dto import DeviceDto
from custom_components.voltalis.lib.application.devices_management.tests.device_management_fixture import (
    DeviceManagementFixture,
)
from custom_components.voltalis.lib.domain.devices_management.climates.manual_setting_builder import (
    ManualSettingBuilder,
)
from custom_components.voltalis.lib.domain.devices_management.devices.device_builder import DeviceBuilder
from custom_components.voltalis.lib.domain.devices_management.devices.device_enum import DeviceModeEnum
from custom_components.voltalis.lib.domain.shared.exceptions import VoltalisManualSettingException


@pytest.mark.unit
async def test_set_device_temperature_sets_manual_mode_with_duration(
    fixture: DeviceManagementFixture,
) -> None:
    """Test set device temperature sets duration and target temperature."""

    # Given
    now = datetime(2024, 1, 2, 10, 0, 0)
    fixture.given_now(now)
    device = DeviceBuilder().with_id(1).build()
    manual_setting_builder = ManualSettingBuilder().with_id(1).with_id_appliance(device.id)
    manual_setting = manual_setting_builder.build()
    fixture.given_manual_settings([manual_setting])

    # When
    await fixture.set_device_temperature_handler.handle(
        SetDeviceTemperatureCommand(
            device=DeviceDto.from_device(device, manual_setting),
            temperature=22.5,
            mode=DeviceModeEnum.TEMPERATURE,
            duration_hours=2,
        )
    )

    # Then
    expected = (
        manual_setting_builder.with_enabled(True)
        .with_until_further_notice(False)
        .with_is_on(True)
        .with_mode(DeviceModeEnum.TEMPERATURE)
        .with_end_date(now + timedelta(hours=2))
        .with_temperature_target(22.5)
        .build()
    )
    fixture.then_manual_settings_should_be({expected.id: expected})


@pytest.mark.unit
@pytest.mark.parametrize(
    "duration_hours,expected_minutes",
    [
        (1.5, 90),
        (0.25, 15),
        (0.33, 20),  # 19.8 minutes
        (1.1, 66),
        (0.001, 1),  # Never ends immediately
    ],
)
async def test_set_device_temperature_rounds_fractional_duration_to_the_minute(
    fixture: DeviceManagementFixture,
    duration_hours: float,
    expected_minutes: int,
) -> None:
    """Test a fractional duration ends on a whole minute, at least one minute later."""

    # Given
    fixture.given_now(datetime(2024, 1, 2, 10, 0, 42))
    device = DeviceBuilder().with_id(1).build()
    manual_setting_builder = ManualSettingBuilder().with_id(1).with_id_appliance(device.id)
    manual_setting = manual_setting_builder.build()
    fixture.given_manual_settings([manual_setting])

    # When
    await fixture.set_device_temperature_handler.handle(
        SetDeviceTemperatureCommand(
            device=DeviceDto.from_device(device, manual_setting),
            temperature=22.5,
            mode=DeviceModeEnum.TEMPERATURE,
            duration_hours=duration_hours,
        )
    )

    # Then
    expected = (
        manual_setting_builder.with_enabled(True)
        .with_until_further_notice(False)
        .with_is_on(True)
        .with_mode(DeviceModeEnum.TEMPERATURE)
        .with_end_date(datetime(2024, 1, 2, 10, 0) + timedelta(minutes=expected_minutes))
        .with_temperature_target(22.5)
        .build()
    )
    fixture.then_manual_settings_should_be({expected.id: expected})


@pytest.mark.unit
@pytest.mark.parametrize(
    "now,duration_hours,expected_end_date",
    [
        (datetime(2027, 3, 28, 1, 30), 2, datetime(2027, 3, 28, 4, 30)),  # 02:00 becomes 03:00
        (datetime(2027, 10, 31, 1, 30), 4, datetime(2027, 10, 31, 4, 30)),  # 03:00 becomes 02:00
        # The end is in the second 02:00-03:00: one hour more, as it could be read as the first one
        (datetime(2027, 10, 31, 1, 30), 1.5, datetime(2027, 10, 31, 3, 0)),
        (datetime(2027, 10, 31, 1, 30), 2, datetime(2027, 10, 31, 3, 30)),
        (datetime(2027, 10, 31, 2, 40), 0.5, datetime(2027, 10, 31, 3, 10)),
        (datetime(2027, 10, 31, 2, 40), 1, datetime(2027, 10, 31, 3, 40)),
        # Just before and just after this hour
        (datetime(2027, 10, 31, 1, 30), 1, datetime(2027, 10, 31, 2, 30)),
        (datetime(2027, 10, 31, 2, 40), 2, datetime(2027, 10, 31, 3, 40)),
    ],
)
async def test_set_device_temperature_keeps_the_duration_when_the_clocks_change(
    fixture: DeviceManagementFixture,
    now: datetime,
    duration_hours: float,
    expected_end_date: datetime,
) -> None:
    """Test the duration is kept when the clocks change, and never shortened."""

    # Given
    fixture.given_time_zone(ZoneInfo("Europe/Paris"))
    fixture.given_now(now)
    device = DeviceBuilder().with_id(1).build()
    manual_setting_builder = ManualSettingBuilder().with_id(1).with_id_appliance(device.id)
    manual_setting = manual_setting_builder.build()
    fixture.given_manual_settings([manual_setting])

    # When
    await fixture.set_device_temperature_handler.handle(
        SetDeviceTemperatureCommand(
            device=DeviceDto.from_device(device, manual_setting),
            temperature=22.5,
            mode=DeviceModeEnum.TEMPERATURE,
            duration_hours=duration_hours,
        )
    )

    # Then
    expected = (
        manual_setting_builder.with_enabled(True)
        .with_until_further_notice(False)
        .with_is_on(True)
        .with_mode(DeviceModeEnum.TEMPERATURE)
        .with_end_date(expected_end_date)
        .with_temperature_target(22.5)
        .build()
    )
    fixture.then_manual_settings_should_be({expected.id: expected})


@pytest.mark.unit
async def test_set_device_temperature_using_target_temperature_from_programming(
    fixture: DeviceManagementFixture,
) -> None:
    """Test set device temperature uses target temperature from programming if available."""

    # Given
    device = DeviceBuilder().with_id(1).with_programming_temperature_target(21.0).build()
    manual_setting = ManualSettingBuilder().with_id(1).with_id_appliance(device.id).build()
    fixture.given_manual_settings([manual_setting])

    # When
    await fixture.set_device_temperature_handler.handle(
        SetDeviceTemperatureCommand(
            device=DeviceDto.from_device(device, manual_setting),
            mode=DeviceModeEnum.TEMPERATURE,
        )
    )

    # Then
    expected = (
        ManualSettingBuilder()
        .with_id(1)
        .with_id_appliance(device.id)
        .with_enabled(True)
        .with_until_further_notice(True)
        .with_is_on(True)
        .with_mode(DeviceModeEnum.TEMPERATURE)
        .with_temperature_target(21.0)
        .build()
    )
    fixture.then_manual_settings_should_be({expected.id: expected})


@pytest.mark.unit
async def test_set_device_temperature_using_default_temperature_from_programming(
    fixture: DeviceManagementFixture,
) -> None:
    """Test set device temperature uses default temperature from programming if target is not available."""

    # Given
    device = DeviceBuilder().with_id(1).with_programming_default_temperature(20.0).build()
    manual_setting = ManualSettingBuilder().with_id(1).with_id_appliance(device.id).build()
    fixture.given_manual_settings([manual_setting])

    # When
    await fixture.set_device_temperature_handler.handle(
        SetDeviceTemperatureCommand(
            device=DeviceDto.from_device(device, manual_setting),
            mode=DeviceModeEnum.TEMPERATURE,
        )
    )

    # Then
    expected = (
        ManualSettingBuilder()
        .with_id(1)
        .with_id_appliance(device.id)
        .with_enabled(True)
        .with_until_further_notice(True)
        .with_is_on(True)
        .with_mode(DeviceModeEnum.TEMPERATURE)
        .with_temperature_target(20.0)
        .build()
    )
    fixture.then_manual_settings_should_be({expected.id: expected})


@pytest.mark.unit
async def test_set_device_temperature_requires_manual_setting(
    fixture: DeviceManagementFixture,
) -> None:
    """Test set device temperature raises when device has no manual setting."""

    device = DeviceBuilder().with_id(1).build()

    with pytest.raises(VoltalisManualSettingException, match="does not support manual settings"):
        await fixture.set_device_temperature_handler.handle(
            SetDeviceTemperatureCommand(
                device=DeviceDto.from_device(device, None),
                temperature=22.0,
            )
        )


@pytest.fixture
def fixture() -> DeviceManagementFixture:
    return DeviceManagementFixture()
