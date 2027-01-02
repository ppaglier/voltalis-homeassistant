import logging
import traceback
from datetime import date, datetime, time
from typing import AsyncGenerator, TypeAlias
from unittest.mock import AsyncMock

import pytest
import pytest_asyncio
from pydantic import SecretStr

from custom_components.voltalis.lib.domain.devices_management.climates.manual_setting import (
    ManualSetting,
    ManualSettingUpdate,
)
from custom_components.voltalis.lib.domain.devices_management.climates.manual_setting_builder import (
    ManualSettingBuilder,
)
from custom_components.voltalis.lib.domain.devices_management.devices.device import Device
from custom_components.voltalis.lib.domain.devices_management.devices.device_builder import DeviceBuilder
from custom_components.voltalis.lib.domain.devices_management.devices.device_enum import (
    DeviceModeEnum,
    DeviceModulatorTypeEnum,
    DeviceTypeEnum,
)
from custom_components.voltalis.lib.domain.devices_management.energy.device_energy import EnergyRecord
from custom_components.voltalis.lib.domain.devices_management.health.device_health import (
    DeviceHealth,
    DeviceHealthStatusEnum,
)
from custom_components.voltalis.lib.domain.devices_management.health.device_health_builder import DeviceHealthBuilder
from custom_components.voltalis.lib.domain.energy_contracts.energy_contract import EnergyContract
from custom_components.voltalis.lib.domain.energy_contracts.energy_contract_builder import EnergyContractBuilder
from custom_components.voltalis.lib.domain.energy_contracts.live_power import LivePower
from custom_components.voltalis.lib.domain.helpers.is_in_time_range import is_in_time_range
from custom_components.voltalis.lib.domain.programs_management.programs.program import Program
from custom_components.voltalis.lib.domain.programs_management.programs.program_builder import ProgramBuilder
from custom_components.voltalis.lib.domain.programs_management.programs.program_enum import ProgramTypeEnum
from custom_components.voltalis.lib.domain.shared.exceptions import (
    VoltalisConnectionException,
    VoltalisValidationException,
)
from custom_components.voltalis.lib.domain.shared.providers.http_client import (
    HttpClientException,
    HttpClientResponse,
)
from custom_components.voltalis.lib.domain.shared.range_model import RangeModel
from custom_components.voltalis.lib.infrastructure.dtos.voltalis_api.voltalis_device import VoltalisDeviceDto
from custom_components.voltalis.lib.infrastructure.dtos.voltalis_api.voltalis_subscriber_contract import (
    VoltalisSubscriberContractDto,
)
from custom_components.voltalis.lib.infrastructure.providers.voltalis_provider_stub import (
    VoltalisProviderStub,
)
from custom_components.voltalis.lib.infrastructure.providers.voltalis_provider_voltalis_api import (
    VoltalisProviderVoltalisApi,
)
from custom_components.voltalis.tests.utils.base_fixture import BaseFixture
from custom_components.voltalis.tests.utils.mock_voltalis_server import MockVoltalisServer


@pytest.mark.integration
async def test_get_devices(fixture: "VoltalisProviderFixture") -> None:
    """Test get_devices method."""

    devices = [
        DeviceBuilder()
        .with_id(1)
        .with_name("Device 1")
        .with_type(DeviceTypeEnum.HEATER)
        .with_modulator_type(DeviceModulatorTypeEnum.VX_WIRE)
        .with_available_modes([DeviceModeEnum.COMFORT, DeviceModeEnum.ECO])
        .with_has_ecov(True)
        .build(),
        DeviceBuilder()
        .with_id(2)
        .with_name("Device 2")
        .with_type(DeviceTypeEnum.WATER_HEATER)
        .with_modulator_type(DeviceModulatorTypeEnum.VX_RELAY)
        .with_available_modes([DeviceModeEnum.COMFORT, DeviceModeEnum.ECO])
        .with_has_ecov(False)
        .build(),
    ]

    # Arrange
    fixture.given_devices(devices)

    # Act
    result = await fixture.provider.get_devices()

    # Assert
    expected_result = {device.id: device for device in devices}
    fixture.compare_data(result, expected_result)


@pytest.mark.integration
async def test_get_devices_empty(fixture: "VoltalisProviderFixture") -> None:
    """Test get_devices method with no devices."""

    # Arrange
    fixture.given_devices([])

    # Act
    result = await fixture.provider.get_devices()

    # Assert
    assert result == {}


@pytest.mark.integration
async def test_get_devices_health(fixture: "VoltalisProviderFixture") -> None:
    """Test get_devices_health method."""

    devices_health = [
        DeviceHealthBuilder().with_device_id(1).with_status(DeviceHealthStatusEnum.OK).build(),
        DeviceHealthBuilder().with_device_id(2).with_status(DeviceHealthStatusEnum.NOT_OK).build(),
    ]

    # Arrange
    fixture.given_devices_health(devices_health)

    # Act
    result = await fixture.provider.get_devices_health()

    # Assert
    expected_result = {device_health.device_id: device_health for device_health in devices_health}
    fixture.compare_data(result, expected_result)


@pytest.mark.integration
async def test_get_devices_health_empty(fixture: "VoltalisProviderFixture") -> None:
    """Test get_devices_health method with no health data."""

    # Arrange
    fixture.given_devices_health([])

    # Act
    result = await fixture.provider.get_devices_health()

    # Assert
    assert result == {}


@pytest.mark.integration
async def test_get_live_power(fixture: "VoltalisProviderFixture") -> None:
    """Test get_live_power method."""

    live_power = LivePower(power=123.45)

    # Arrange
    fixture.given_live_power(live_power)

    # Act
    result = await fixture.provider.get_live_power()

    # Assert
    expected_result = live_power
    fixture.compare_data(result, expected_result)


@pytest.mark.integration
async def test_get_devices_daily_energy(fixture: "VoltalisProviderFixture") -> None:
    """Test get_devices_daily_energy method."""

    target_date = date(2024, 11, 24)
    target_datetime = datetime(target_date.year, target_date.month, target_date.day, 12, 0, 0)
    devices_energy_records = {
        1: [
            EnergyRecord(timestamp=datetime(2024, 11, 24, 11, 0, 0), total=100.5),
            EnergyRecord(timestamp=target_datetime, total=150.75),
            EnergyRecord(timestamp=datetime(2024, 11, 25, 13, 0, 0), total=200.0),
        ],
        2: [
            EnergyRecord(timestamp=datetime(2024, 11, 24, 11, 0, 0), total=50.25),
            EnergyRecord(timestamp=target_datetime, total=75.5),
        ],
    }

    # Arrange
    fixture.given_devices_energy_records(devices_energy_records)

    # Act
    result = await fixture.provider.get_devices_daily_energy(target_date)

    # Assert
    expected_result = {
        1: [
            EnergyRecord(timestamp=datetime(2024, 11, 24, 11, 0, 0), total=100.5),
            EnergyRecord(timestamp=target_datetime, total=150.75),
        ],
        2: [
            EnergyRecord(timestamp=datetime(2024, 11, 24, 11, 0, 0), total=50.25),
            EnergyRecord(timestamp=target_datetime, total=75.5),
        ],
    }
    fixture.compare_data(result, expected_result)


@pytest.mark.integration
async def test_get_devices_daily_energy_no_match(fixture: "VoltalisProviderFixture") -> None:
    """Test get_devices_daily_energy method with no matching datetime."""

    target_date = date(2024, 11, 25)
    devices_energy_records = {
        1: [
            EnergyRecord(timestamp=datetime(2024, 11, 24, 13, 0, 0), total=100.5),
            EnergyRecord(timestamp=datetime(2024, 11, 24, 14, 0, 0), total=200.0),
        ],
    }

    # Arrange
    fixture.given_devices_energy_records(devices_energy_records)

    # Act
    result = await fixture.provider.get_devices_daily_energy(target_date)

    # Assert
    assert result == {1: []}


@pytest.mark.integration
async def test_get_manual_settings(fixture: "VoltalisProviderFixture") -> None:
    """Test get_manual_settings method."""

    manual_settings = [
        ManualSettingBuilder()
        .with_id(1)
        .with_enabled(True)
        .with_id_appliance(10)
        .with_until_further_notice(True)
        .with_is_on(True)
        .with_mode(DeviceModeEnum.COMFORT)
        .with_temperature_target(21.5)
        .build(),
        ManualSettingBuilder()
        .with_id(2)
        .with_enabled(False)
        .with_id_appliance(20)
        .with_until_further_notice(False)
        .with_is_on(False)
        .with_mode(DeviceModeEnum.ECO)
        .with_end_date(datetime(2024, 12, 31))
        .with_temperature_target(19.0)
        .build(),
    ]

    # Arrange
    fixture.given_manual_settings(manual_settings)

    # Act
    result = await fixture.provider.get_manual_settings()

    # Assert
    expected_result = {manual_setting.id_appliance: manual_setting for manual_setting in manual_settings}
    fixture.compare_data(result, expected_result)


@pytest.mark.integration
async def test_get_manual_settings_empty(fixture: "VoltalisProviderFixture") -> None:
    """Test get_manual_settings method with no manual settings."""

    # Arrange
    fixture.given_manual_settings([])

    # Act
    result = await fixture.provider.get_manual_settings()

    # Assert
    assert result == {}


@pytest.mark.integration
async def test_set_manual_setting(fixture: "VoltalisProviderFixture") -> None:
    """Test set_manual_setting method."""

    manual_setting_builder = (
        ManualSettingBuilder()
        .with_id(1)
        .with_enabled(True)
        .with_id_appliance(10)
        .with_until_further_notice(True)
        .with_is_on(True)
        .with_mode(DeviceModeEnum.COMFORT)
        .with_temperature_target(21.5)
    )
    manual_settings = [manual_setting_builder.build()]

    update = ManualSettingUpdate(
        enabled=True,
        id_appliance=10,
        until_further_notice=False,
        is_on=True,
        has_ecov=False,
        mode=DeviceModeEnum.ECO,
        end_date=datetime(2024, 12, 31),
        temperature_target=19.0,
    )

    # Arrange
    fixture.given_manual_settings(manual_settings)

    # Act
    await fixture.provider.set_manual_setting(1, update)

    # Assert
    result = await fixture.provider.get_manual_settings()
    expected = (
        manual_setting_builder.with_until_further_notice(update.until_further_notice)
        .with_mode(update.mode)
        .with_end_date(update.end_date)
        .with_temperature_target(update.temperature_target)
        .build()
    )
    fixture.compare_data(result[10], expected)


@pytest.mark.integration
async def test_set_manual_setting_with_ecov(fixture: "VoltalisProviderFixture") -> None:
    """Test set_manual_setting method."""

    manual_setting_builder = (
        ManualSettingBuilder()
        .with_id(1)
        .with_enabled(True)
        .with_id_appliance(10)
        .with_until_further_notice(True)
        .with_is_on(True)
        .with_mode(DeviceModeEnum.COMFORT)
        .with_temperature_target(21.5)
    )
    manual_settings = [manual_setting_builder.build()]

    update = ManualSettingUpdate(
        enabled=True,
        id_appliance=10,
        until_further_notice=False,
        is_on=True,
        has_ecov=True,
        mode=DeviceModeEnum.ECO,
        end_date=datetime(2024, 12, 31),
        temperature_target=19.0,
    )

    # Arrange
    fixture.given_manual_settings(manual_settings)

    # Act
    await fixture.provider.set_manual_setting(1, update)

    # Assert
    result = await fixture.provider.get_manual_settings()
    expected = (
        manual_setting_builder.with_until_further_notice(update.until_further_notice)
        .with_mode(update.mode)
        .with_end_date(update.end_date)
        .with_temperature_target(update.temperature_target)
        .build()
    )
    fixture.compare_data(result[10], expected)


@pytest.mark.integration
async def test_get_energy_contracts(fixture: "VoltalisProviderFixture") -> None:
    """Test get_energy_contracts method."""

    energy_contracts = [
        EnergyContractBuilder().with_id(1).build(),
        EnergyContractBuilder().with_id(2).build(),
    ]
    fixture.given_energy_contracts(energy_contracts)

    # Act
    result = await fixture.provider.get_energy_contracts()

    # Assert
    expected_result = {energy_contract.id: energy_contract for energy_contract in energy_contracts}
    fixture.compare_data(result, expected_result)


@pytest.mark.integration
@pytest.mark.parametrize("end", [time(23, 59), time(23, 59, 59)])
async def test_get_energy_contracts_range_until_the_end_of_the_day(
    fixture: "VoltalisProviderFixture", end: time
) -> None:
    """A range that ends at 23:59 includes the last minute of the day."""

    _require_api_provider(fixture)
    off_peak_hours = [RangeModel[time](start=time(22, 0), end=end), RangeModel[time](start=time(0, 0), end=time(6, 0))]
    fixture.given_energy_contracts([EnergyContractBuilder().with_id(1).with_off_peak_hours(off_peak_hours).build()])

    # Act
    result = (await fixture.provider.get_energy_contracts())[1].off_peak_hours

    # Assert
    assert is_in_time_range(result[0], time(23, 59))
    assert is_in_time_range(result[0], time(23, 59, 59))
    assert not is_in_time_range(result[0], time(0, 0))
    assert result[1] == off_peak_hours[1]


@pytest.mark.integration
async def test_get_energy_contracts_empty(fixture: "VoltalisProviderFixture") -> None:
    """Test get_energy_contracts method with no energy contracts."""

    fixture.given_energy_contracts([])

    # Act
    result = await fixture.provider.get_energy_contracts()

    # Assert
    assert result == {}


@pytest.mark.integration
async def test_get_programs(fixture: "VoltalisProviderFixture") -> None:
    """Test get_programs method."""

    programs = [
        ProgramBuilder().with_id(1).with_type(ProgramTypeEnum.MANUAL).build(),
        ProgramBuilder().with_id(2).with_name("quicksettings-longleave").with_type(ProgramTypeEnum.QUICK).build(),
        ProgramBuilder().with_id(3).with_type(ProgramTypeEnum.USER).build(),
    ]
    fixture.given_programs(programs)

    # Act
    result = await fixture.provider.get_programs()

    # Assert
    expected_result = {
        2: programs[1],
        3: programs[2],
    }
    fixture.compare_data(result, expected_result)


@pytest.mark.integration
async def test_toggle_program_user(fixture: "VoltalisProviderFixture") -> None:
    """Test toggle_program method."""

    program_builder = ProgramBuilder().with_id(1).with_type(ProgramTypeEnum.USER).with_enabled(False)
    program = program_builder.build()
    fixture.given_programs([program])

    # Act
    updated_program = program_builder.with_enabled(True).build()
    await fixture.provider.toggle_program(updated_program)

    # Assert
    result = await fixture.provider.get_programs()
    expected_result = {1: updated_program}
    fixture.compare_dicts(result, expected_result)


@pytest.mark.integration
async def test_toggle_program_quick(fixture: "VoltalisProviderFixture") -> None:
    """Test toggle_program method with a quick setting program."""

    program_builder = ProgramBuilder().with_id(1).with_type(ProgramTypeEnum.QUICK).with_enabled(False)
    program = program_builder.build()
    fixture.given_programs([program])

    # Act
    updated_program = program_builder.with_enabled(True).build()
    await fixture.provider.toggle_program(updated_program)

    # Assert
    result = await fixture.provider.get_programs()
    expected_result = {1: updated_program}
    fixture.compare_dicts(result, expected_result)


def _require_api_provider(fixture: "VoltalisProviderFixture") -> VoltalisProviderVoltalisApi:
    if not isinstance(fixture.provider, VoltalisProviderVoltalisApi):
        pytest.skip("This test targets only VoltalisProviderVoltalisApi")
    return fixture.provider


@pytest.mark.integration
@pytest.mark.parametrize(
    "method_name,response_data,method_args",
    [
        ("get_devices", [{}], tuple()),
        ("get_devices_health", [{}], tuple()),
        ("get_live_power", {}, tuple()),
        ("get_devices_daily_energy", {"per_appliance": {"bad": []}}, (date(2024, 11, 24),)),
        ("get_manual_settings", [{}], tuple()),
        ("get_energy_contracts", [{}], tuple()),
        ("get_programs", {"bad": "payload"}, tuple()),
    ],
)
async def test_api_provider_raises_validation_exception_on_invalid_payload(
    fixture: "VoltalisProviderFixture",
    monkeypatch: pytest.MonkeyPatch,
    method_name: str,
    response_data: object,
    method_args: tuple,
) -> None:
    """Ensure malformed API payloads are converted to VoltalisValidationException."""

    provider = _require_api_provider(fixture)

    async def invalid_payload_send_request(**kwargs: object) -> HttpClientResponse[object]:
        return HttpClientResponse(data=response_data, status=200, url=str(kwargs.get("url", "")))

    monkeypatch.setattr(provider._client, "send_request", invalid_payload_send_request)

    method = getattr(provider, method_name)
    with pytest.raises(VoltalisValidationException):
        await method(*method_args)


@pytest.mark.integration
@pytest.mark.parametrize(
    "target_method",
    [
        "set_manual_setting",
        "get_manual_settings",
        "toggle_program",
        "get_devices",
        "get_devices_health",
        "get_live_power",
        "get_energy_contracts",
        "get_programs",
    ],
)
async def test_api_provider_raises_connection_exception_on_update_error(
    fixture: "VoltalisProviderFixture",
    monkeypatch: pytest.MonkeyPatch,
    target_method: str,
) -> None:
    """Ensure every endpoint converts HttpClientException into VoltalisConnectionException."""

    provider = _require_api_provider(fixture)

    async def failing_send_request(**kwargs: object) -> HttpClientResponse[object]:
        raise HttpClientException(message="boom", request={"url": kwargs.get("url")}, response=None)

    monkeypatch.setattr(provider._client, "send_request", failing_send_request)

    with pytest.raises(VoltalisConnectionException):
        if target_method == "set_manual_setting":
            await provider.set_manual_setting(
                1,
                ManualSettingUpdate(
                    enabled=True,
                    id_appliance=10,
                    until_further_notice=True,
                    is_on=True,
                    has_ecov=False,
                    mode=DeviceModeEnum.ECO,
                    end_date=None,
                    temperature_target=19.0,
                ),
            )
        elif target_method == "toggle_program":
            await provider.toggle_program(ProgramBuilder().with_id(1).with_type(ProgramTypeEnum.USER).build())
        else:
            await getattr(provider, target_method)()


@pytest.mark.integration
async def test_an_invalid_item_does_not_hide_the_others(
    fixture: "VoltalisProviderFixture", monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """Regression: a value added by Voltalis on one device made every entity unavailable. Logged once."""

    provider = _require_api_provider(fixture)
    valid = VoltalisDeviceDto.from_device(DeviceBuilder().with_id(1).build()).model_dump(mode="json", by_alias=True)

    async def send_request(**_: object) -> HttpClientResponse[object]:
        return HttpClientResponse(data=[{"id": "unknown"}, valid], status=200, url="")

    monkeypatch.setattr(provider._client, "send_request", send_request)
    for _ in range(2):
        assert list(await provider.get_devices()) == [1]
    warnings = [record.getMessage() for record in caplog.records if "are ignored" in record.getMessage()]
    assert len(warnings) == 1


@pytest.mark.integration
async def test_toggle_program_sends_the_name_that_voltalis_knows(
    fixture: "VoltalisProviderFixture", monkeypatch: pytest.MonkeyPatch
) -> None:
    """Regression: the default program was renamed "program-default" on Voltalis."""

    provider = _require_api_provider(fixture)
    send_request = AsyncMock(return_value=HttpClientResponse(data=None, status=200, url=""))
    monkeypatch.setattr(provider._client, "send_request", send_request)
    await provider.toggle_program(
        ProgramBuilder().with_id(1).with_name("program-default").with_type(ProgramTypeEnum.USER).build()
    )
    assert send_request.await_args is not None
    assert "program.default" in str(send_request.await_args.kwargs)


@pytest.mark.integration
async def test_an_invalid_contract_refuses_the_whole_list(
    fixture: "VoltalisProviderFixture", monkeypatch: pytest.MonkeyPatch
) -> None:
    """Without the current contract, the site would look like a site without contract until the next day."""

    provider = _require_api_provider(fixture)
    contract = VoltalisSubscriberContractDto.from_energy_contract(EnergyContractBuilder().with_id(1).build())
    data = [contract.model_dump(mode="json", by_alias=True), {"id": "secret-value"}]
    monkeypatch.setattr(
        provider._client, "send_request", AsyncMock(return_value=HttpClientResponse(data=data, status=200, url=""))
    )
    with pytest.raises(VoltalisValidationException) as error:
        await provider.get_energy_contracts()
    # The values are personal data: they must not be in the logs
    assert "secret-value" not in str(error.value)


@pytest.mark.integration
async def test_an_invalid_program_refuses_the_whole_list(
    fixture: "VoltalisProviderFixture", monkeypatch: pytest.MonkeyPatch
) -> None:
    """Regression: without the enabled program, selecting another one left both of them enabled."""

    provider = _require_api_provider(fixture)
    data: list[dict[str, object]] = [{"id": 1, "name": None, "enabled": True}, {"id": 2, "name": "b", "enabled": False}]
    monkeypatch.setattr(
        provider._client, "send_request", AsyncMock(return_value=HttpClientResponse(data=data, status=200, url=""))
    )
    with pytest.raises(VoltalisValidationException):
        await provider.get_programs()

    # An invalid program that is not enabled changes nothing for the others
    data[0]["enabled"] = False
    assert list(await provider.get_programs()) == [2]


@pytest.mark.integration
async def test_an_invalid_consumption_is_described_without_its_values(
    fixture: "VoltalisProviderFixture", monkeypatch: pytest.MonkeyPatch
) -> None:
    """Regression: the answer of Voltalis was copied in the logs."""

    provider = _require_api_provider(fixture)
    response = HttpClientResponse(data={"address": "secret-value"}, status=200, url="")
    monkeypatch.setattr(provider._client, "send_request", AsyncMock(return_value=response))
    for request in (provider.get_live_power(), provider.get_devices_daily_energy(date(2027, 1, 2))):
        with pytest.raises(VoltalisValidationException) as error:
            await request
        assert "secret-value" not in "".join(traceback.format_exception(error.value))


PROVIDER_LOGGER = "tests.voltalis.provider"


class LoadSheddingClient:
    """Record the requests of a load shedding stop, and answer to them."""

    def __init__(self, errors: dict[str, Exception] | None = None) -> None:
        self.requests: list[tuple[str, str]] = []
        self.errors = errors or {}

    async def send_request(self, *, url: str, method: str, **kwargs: object) -> HttpClientResponse[object]:
        self.requests.append((method, url.removeprefix("/api/site/{site_id}/")))
        for route, error in self.errors.items():
            if url.endswith(route):
                raise error
        return HttpClientResponse(data={"route": url, "systemStatus": True}, status=200, url="")


def _http_error(status: int) -> HttpClientException[object]:
    response: HttpClientResponse[object] = HttpClientResponse(data=None, status=status, url="")
    return HttpClientException(message="boom", request={}, response=response)


STOP_REQUEST = ("POST", "consumption/stopmodulation")


@pytest.fixture
def load_shedding_provider(
    fixture: "VoltalisProviderFixture", monkeypatch: pytest.MonkeyPatch
) -> VoltalisProviderVoltalisApi:
    provider = _require_api_provider(fixture)
    monkeypatch.setattr(provider, "LOAD_SHEDDING_CAPTURE_PAUSE", 0)
    return provider


@pytest.mark.integration
async def test_stop_modulation_request(fixture: "VoltalisProviderFixture") -> None:
    """The stop is a POST request on the site."""

    if isinstance(fixture.provider, VoltalisProviderVoltalisApi):
        fixture.voltalis_server.given_stop_modulation()
    await fixture.provider.stop_modulation()


@pytest.mark.integration
async def test_stop_modulation_sends_only_the_stop(
    load_shedding_provider: VoltalisProviderVoltalisApi,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Even with the debug level, the stop does not capture anything."""

    client = LoadSheddingClient()
    monkeypatch.setattr(load_shedding_provider, "_client", client)
    caplog.set_level(logging.DEBUG, logger=PROVIDER_LOGGER)

    await load_shedding_provider.stop_modulation()

    assert client.requests == [STOP_REQUEST]
    assert "capture" not in caplog.text
    assert "Load shedding stop answer: HTTP 200" in caplog.text


@pytest.mark.integration
async def test_capture_load_shedding_logs_every_route(
    load_shedding_provider: VoltalisProviderVoltalisApi,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Every raw answer is logged, and nothing is stopped. A failed route does not prevent the next ones."""

    client = LoadSheddingClient({"managed-appliance": _http_error(500), "autodiag": TimeoutError()})
    monkeypatch.setattr(load_shedding_provider, "_client", client)
    caplog.set_level(logging.DEBUG, logger=PROVIDER_LOGGER)

    await load_shedding_provider.capture_load_shedding()

    assert len(client.requests) == len(VoltalisProviderVoltalisApi.LOAD_SHEDDING_CAPTURE_ROUTES)
    assert {method for method, _ in client.requests} == {"GET"}
    assert not any("reset" in route for _, route in client.requests)
    assert (
        'consumption/welcome: {"route": "/api/site/{site_id}/consumption/welcome", "systemStatus": true}' in caplog.text
    )
    assert "managed-appliance: failed (HttpClientException, HTTP 500)" in caplog.text
    assert "autodiag: failed (TimeoutError, HTTP None)" in caplog.text


@pytest.mark.integration
async def test_capture_load_shedding_respects_the_rate_limit(
    load_shedding_provider: VoltalisProviderVoltalisApi, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The capture ends at the first HTTP 429."""

    client = LoadSheddingClient({"managed-appliance": _http_error(429)})
    monkeypatch.setattr(load_shedding_provider, "_client", client)

    await load_shedding_provider.capture_load_shedding()

    assert client.requests == [("GET", "consumption/welcome"), ("GET", "managed-appliance")]


@pytest.mark.integration
async def test_capture_load_shedding_fails_without_any_answer(
    load_shedding_provider: VoltalisProviderVoltalisApi, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The user would think that the data are in the logs."""

    monkeypatch.setattr(load_shedding_provider, "_client", LoadSheddingClient({"": _http_error(503)}))

    with pytest.raises(VoltalisConnectionException):
        await load_shedding_provider.capture_load_shedding()


@pytest.mark.integration
@pytest.mark.parametrize("error", [_http_error(503), TimeoutError()])
async def test_stop_modulation_failure(
    load_shedding_provider: VoltalisProviderVoltalisApi, monkeypatch: pytest.MonkeyPatch, error: Exception
) -> None:
    """A failed stop is a connection error, timeouts included."""

    monkeypatch.setattr(load_shedding_provider, "_client", LoadSheddingClient({"stopmodulation": error}))

    with pytest.raises(VoltalisConnectionException):
        await load_shedding_provider.stop_modulation()


class VoltalisProviderFixture(BaseFixture):
    """VoltalisProvider fixture."""

    # Define the type of the providers to test
    TestedProvidersType: TypeAlias = VoltalisProviderStub | VoltalisProviderVoltalisApi

    # Define the tested providers
    # NOTE: VoltalisProviderVoltalisApi is disabled until MockVoltalisServer HTTP routes are fully implemented
    TESTED_PROVIDERS = [
        VoltalisProviderStub,
        VoltalisProviderVoltalisApi,
    ]

    def __init__(
        self,
        *,
        provider_type: type[TestedProvidersType],
    ) -> None:
        self.provider_type = provider_type
        # Only the voltalis-api provider needs the mock server: creating it opens a socket
        self.voltalis_server: MockVoltalisServer

    async def async_before_all(self) -> None:
        self.provider = await self.__get_provider(provider_type=self.provider_type)

    async def async_after_all(self) -> None:
        if self.provider_type == VoltalisProviderVoltalisApi:
            await self.voltalis_server.stop_server()

    def before_each(self) -> None:
        if isinstance(self.provider, VoltalisProviderStub):
            self.provider.set_devices([])
            self.provider.set_devices_health([])
            self.provider.set_devices_energy({})
            self.provider.set_manual_settings([])

        if isinstance(self.provider, VoltalisProviderVoltalisApi):
            self.voltalis_server.reset_storage()
            self.voltalis_server.given_login_ok()

    async def __get_provider(self, *, provider_type: type[TestedProvidersType]) -> TestedProvidersType:
        """Get the provider depends on the provider type."""

        # Initialize the in-memory provider
        if provider_type == VoltalisProviderStub:
            return VoltalisProviderStub()

        # Initialize the voltalis-api provider
        if provider_type == VoltalisProviderVoltalisApi:
            self.voltalis_server = MockVoltalisServer()
            await self.voltalis_server.start_server()
            client = self.voltalis_server.get_client()
            # The first request logs in with them
            client.storage["username"] = "user"
            client.storage["password"] = SecretStr("pass")
            return VoltalisProviderVoltalisApi(http_client=client, logger=logging.getLogger(PROVIDER_LOGGER))

        raise ValueError("Unknown provider type")

    # --------------------------------------
    # Arrange
    # --------------------------------------
    def given_devices(self, devices: list[Device]) -> None:
        """Set existing devices in the provider."""
        if isinstance(self.provider, VoltalisProviderStub):
            self.provider.set_devices(devices)
            return

        if isinstance(self.provider, VoltalisProviderVoltalisApi):
            self.voltalis_server.given_devices(devices)
            return

        raise ValueError("Unknown provider type")

    def given_devices_health(self, devices_health: list[DeviceHealth]) -> None:
        """Set existing devices health in the provider."""
        if isinstance(self.provider, VoltalisProviderStub):
            self.provider.set_devices_health(devices_health)
            return

        if isinstance(self.provider, VoltalisProviderVoltalisApi):
            self.voltalis_server.given_devices_health(devices_health)
            return

        raise ValueError("Unknown provider type")

    def given_live_power(self, live_power: LivePower) -> None:
        """Set existing live power in the provider."""
        if isinstance(self.provider, VoltalisProviderStub):
            self.provider.set_live_power(live_power)
            return

        if isinstance(self.provider, VoltalisProviderVoltalisApi):
            self.voltalis_server.given_live_power(live_power)
            return

        raise ValueError("Unknown provider type")

    def given_devices_energy_records(self, devices_energy_records: dict[int, list[EnergyRecord]]) -> None:
        """Set existing devices energy in the provider."""
        if isinstance(self.provider, VoltalisProviderStub):
            self.provider.set_devices_energy(devices_energy_records)
            return

        if isinstance(self.provider, VoltalisProviderVoltalisApi):
            self.voltalis_server.given_devices_energy_records(devices_energy_records)
            return

        raise ValueError("Unknown provider type")

    def given_manual_settings(self, manual_settings: list[ManualSetting]) -> None:
        """Set existing manual settings in the provider."""
        if isinstance(self.provider, VoltalisProviderStub):
            self.provider.set_manual_settings(manual_settings)
            return

        if isinstance(self.provider, VoltalisProviderVoltalisApi):
            self.voltalis_server.given_manual_settings(manual_settings)
            return

        raise ValueError("Unknown provider type")

    def given_energy_contracts(self, energy_contracts: list[EnergyContract]) -> None:
        """Set existing energy contracts in the provider."""
        if isinstance(self.provider, VoltalisProviderStub):
            self.provider.set_energy_contracts(energy_contracts)
            return

        if isinstance(self.provider, VoltalisProviderVoltalisApi):
            self.voltalis_server.given_energy_contracts(energy_contracts)
            return

        raise ValueError("Unknown provider type")

    def given_programs(self, programs: list[Program]) -> None:
        """Set existing programs in the provider."""
        if isinstance(self.provider, VoltalisProviderStub):
            self.provider.set_programs(programs)
            return

        if isinstance(self.provider, VoltalisProviderVoltalisApi):
            self.voltalis_server.given_programs(programs)
            return

        raise ValueError("Unknown provider type")


pytestmark = [pytest.mark.asyncio(loop_scope="module"), pytest.mark.enable_socket]


@pytest_asyncio.fixture(scope="module", loop_scope="module", params=VoltalisProviderFixture.TESTED_PROVIDERS)
async def fixture_all(request: pytest.FixtureRequest) -> AsyncGenerator[VoltalisProviderFixture, None]:
    """
    Before all tests, start the server.
    Then after all tests, stop the server.
    """
    fixture = VoltalisProviderFixture(provider_type=request.param)
    await fixture.async_before_all()
    yield fixture
    await fixture.async_after_all()


@pytest.fixture(scope="function")
async def fixture(fixture_all: VoltalisProviderFixture) -> AsyncGenerator[VoltalisProviderFixture, None]:
    """Before each test, initialize the collection."""
    fixture_all.before_each()
    yield fixture_all
