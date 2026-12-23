import asyncio
import json
import logging
from datetime import date
from typing import cast

from pydantic import TypeAdapter, ValidationError

from custom_components.voltalis.lib.domain.devices_management.climates.manual_setting import (
    ManualSetting,
    ManualSettingUpdate,
)
from custom_components.voltalis.lib.domain.devices_management.devices.device import Device
from custom_components.voltalis.lib.domain.devices_management.devices.device_enum import DeviceModeEnum
from custom_components.voltalis.lib.domain.devices_management.energy.device_energy import EnergyRecord
from custom_components.voltalis.lib.domain.devices_management.health.device_health import DeviceHealth
from custom_components.voltalis.lib.domain.energy_contracts.energy_contract import EnergyContract
from custom_components.voltalis.lib.domain.energy_contracts.live_power import LivePower
from custom_components.voltalis.lib.domain.programs_management.programs.program import Program
from custom_components.voltalis.lib.domain.programs_management.programs.program_enum import ProgramTypeEnum
from custom_components.voltalis.lib.domain.shared.exceptions import (
    VoltalisConnectionException,
    VoltalisValidationException,
)
from custom_components.voltalis.lib.domain.shared.providers.http_client import (
    HttpClient,
    HttpClientException,
    HttpClientResponse,
)
from custom_components.voltalis.lib.domain.shared.providers.voltalis_provider import VoltalisProvider
from custom_components.voltalis.lib.infrastructure.dtos.voltalis_api.voltalis_device import (
    REVERSED_MODE_MAPPING,
    VoltalisDeviceDto,
    VoltalisDeviceDtoModeEnum,
)
from custom_components.voltalis.lib.infrastructure.dtos.voltalis_api.voltalis_device_consumption import (
    VoltalisConsumptionDto,
)
from custom_components.voltalis.lib.infrastructure.dtos.voltalis_api.voltalis_device_health import (
    VoltalisDeviceHealthDto,
)
from custom_components.voltalis.lib.infrastructure.dtos.voltalis_api.voltalis_manual_setting import (
    VoltalisManualSettingDto,
    VoltalisManualSettingUpdateDto,
)
from custom_components.voltalis.lib.infrastructure.dtos.voltalis_api.voltalis_program import (
    VoltalisProgramDto,
    VoltalisProgramUpdateDto,
)
from custom_components.voltalis.lib.infrastructure.dtos.voltalis_api.voltalis_realtime_consumption import (
    VoltalisRealtimeConsumptionDto,
)
from custom_components.voltalis.lib.infrastructure.dtos.voltalis_api.voltalis_subscriber_contract import (
    VoltalisSubscriberContractDto,
)


class VoltalisProviderVoltalisApi(VoltalisProvider):
    """Provider for Voltalis data access using the Voltalis API client."""

    # Temporary (issue 97): routes logged at debug level before a load shedding is stopped, to find which field
    # tells that a load shedding is in progress. Never add programming/reset here: it is a GET, but
    # its name says it resets the programming.
    LOAD_SHEDDING_CAPTURE_ROUTES: tuple[tuple[str, dict[str, str] | None], ...] = (
        ("/api/site/{site_id}/consumption/welcome", None),
        ("/api/site/{site_id}/managed-appliance", None),
        ("/api/site/{site_id}/consumption/realtime", {"mode": "TEN_SECONDS", "numPoints": "10"}),
        ("/api/site/{site_id}/consumption/realtime", {"mode": "TEN_MINUTES", "numPoints": "10"}),
        ("/api/site/{site_id}/manualsetting", None),
        ("/api/site/{site_id}/programming/state", None),
        ("/api/site/{site_id}/autodiag", None),
        ("/api/site/{site_id}/energymanager", None),
        ("/api/site/{site_id}/notification", None),
    )
    # In seconds. The requests are sent one by one, with a pause, to stay away from the Voltalis rate limit
    LOAD_SHEDDING_CAPTURE_PAUSE = 1.0
    LOAD_SHEDDING_CAPTURE_TIMEOUT = 60.0

    def __init__(self, *, http_client: HttpClient) -> None:
        self._client = http_client
        self.__logger = logging.getLogger(__name__)

    async def get_devices(self) -> dict[int, Device]:
        response: HttpClientResponse[list[dict]]
        try:
            response = await self._client.send_request(
                url="/api/site/{site_id}/managed-appliance",
                method="GET",
            )
        except HttpClientException as err:
            raise VoltalisConnectionException("Error connecting to Voltalis API to get devices") from err

        parsed_devices: list[VoltalisDeviceDto]
        try:
            parsed_devices = TypeAdapter(list[VoltalisDeviceDto]).validate_python(response.data)
        except ValidationError as err:
            self.__logger.error("Error parsing devices: %s", err)
            raise VoltalisValidationException(*err.args) from err

        devices = {device.id: device.to_device() for device in parsed_devices}

        return devices

    async def get_devices_health(self) -> dict[int, DeviceHealth]:
        response: HttpClientResponse[list[dict]]
        try:
            response = await self._client.send_request(
                url="/api/site/{site_id}/autodiag",
                method="GET",
            )
        except HttpClientException as err:
            raise VoltalisConnectionException("Error connecting to Voltalis API to get devices health") from err

        parsed_devices_health: list[VoltalisDeviceHealthDto]
        try:
            parsed_devices_health = TypeAdapter(list[VoltalisDeviceHealthDto]).validate_python(response.data)
        except ValidationError as err:
            self.__logger.error("Error parsing health: %s", err)
            raise VoltalisValidationException(*err.args) from err

        devices_health = {
            device_health.cs_appliance_id: device_health.to_device_health() for device_health in parsed_devices_health
        }

        return devices_health

    async def get_live_power(self) -> LivePower:
        response: HttpClientResponse[dict]
        try:
            response = await self._client.send_request(
                url="/api/site/{site_id}/consumption/realtime",
                method="GET",
                query_params={"mode": "TEN_MINUTES", "numPoints": "1"},
            )
        except HttpClientException as err:
            raise VoltalisConnectionException("Error connecting to Voltalis API to get live power") from err

        parsed_realtime_consumption: VoltalisRealtimeConsumptionDto
        try:
            parsed_realtime_consumption = TypeAdapter(VoltalisRealtimeConsumptionDto).validate_python(response.data)
        except ValidationError as err:
            self.__logger.error("Error parsing realtime consumption: %s", err)
            raise VoltalisValidationException(*err.args) from err

        live_power = sum(
            consumption_record.total_consumption_in_wh
            for consumption_record in parsed_realtime_consumption.consumptions
        )

        return LivePower(power=live_power)

    async def get_devices_daily_energy(self, target_date: date) -> dict[int, list[EnergyRecord]]:
        # Fetch the data from the voltalis API
        target_date_str = target_date.isoformat()

        response: HttpClientResponse[dict]
        try:
            response = await self._client.send_request(
                url=f"/api/site/{{site_id}}/consumption/day/{target_date_str}/full-data",
                method="GET",
            )
        except HttpClientException as err:
            raise VoltalisConnectionException("Error connecting to Voltalis API to get devices daily energy") from err

        parsed_consumption: VoltalisConsumptionDto
        try:
            parsed_consumption = TypeAdapter(VoltalisConsumptionDto).validate_python(response.data)
        except ValidationError as err:
            self.__logger.error("Error parsing consumptions: %s", err)
            raise VoltalisValidationException(*err.args) from err

        devices_consumptions = {
            device_id: [
                EnergyRecord(
                    timestamp=consumption_record.step_timestamp_on_site,
                    total=consumption_record.total_consumption_in_wh,
                    peak=consumption_record.peak_hour_consumption_in_wh,
                    off_peak=consumption_record.off_peak_hour_consumption_in_wh,
                )
                for consumption_record in device_consumptions
                if consumption_record.step_timestamp_on_site.date() == target_date
            ]
            for device_id, device_consumptions in parsed_consumption.per_appliance.items()
        }

        return devices_consumptions

    async def get_manual_settings(self) -> dict[int, ManualSetting]:
        response: HttpClientResponse[list[dict]]
        try:
            response = await self._client.send_request(
                url="/api/site/{site_id}/manualsetting",
                method="GET",
            )
        except HttpClientException as err:
            raise VoltalisConnectionException("Error connecting to Voltalis API to get manual settings") from err

        parsed_manual_settings: list[VoltalisManualSettingDto]
        try:
            parsed_manual_settings = TypeAdapter(list[VoltalisManualSettingDto]).validate_python(response.data)
        except ValidationError as err:
            self.__logger.error("Error parsing manual settings: %s", err)
            raise VoltalisValidationException(*err.args) from err

        manual_settings = {
            manual_setting.id_appliance: manual_setting.to_manual_setting() for manual_setting in parsed_manual_settings
        }

        return manual_settings

    async def set_manual_setting(self, manual_setting_id: int, setting: ManualSettingUpdate) -> None:

        if setting.has_ecov and setting.mode is DeviceModeEnum.ECO:
            setting_mode = VoltalisDeviceDtoModeEnum.ECOV
        else:
            setting_mode = REVERSED_MODE_MAPPING[setting.mode]

        payload = VoltalisManualSettingUpdateDto(
            enabled=setting.enabled,
            id_appliance=setting.id_appliance,
            until_further_notice=setting.until_further_notice,
            is_on=setting.is_on,
            mode=setting_mode,
            end_date=setting.end_date,
            temperature_target=setting.temperature_target,
        ).model_dump(mode="json", by_alias=True)

        try:
            await self._client.send_request(
                url=f"/api/site/{{site_id}}/manualsetting/{manual_setting_id}",
                method="PUT",
                body=payload,
            )
        except HttpClientException as err:
            raise VoltalisConnectionException("Error connecting to Voltalis API to set manual setting") from err

        self.__logger.info("Manual setting %s updated for appliance %s", manual_setting_id, setting.id_appliance)

    async def get_energy_contracts(self) -> dict[int, EnergyContract]:
        response: HttpClientResponse[list[dict]]
        try:
            response = await self._client.send_request(
                url="/api/site/{site_id}/subscriber-contract",
                method="GET",
            )
        except HttpClientException as err:
            raise VoltalisConnectionException("Error connecting to Voltalis API to get energy contracts") from err

        parsed_contracts: list[VoltalisSubscriberContractDto]
        try:
            parsed_contracts = TypeAdapter(list[VoltalisSubscriberContractDto]).validate_python(response.data)
        except ValidationError as err:
            self.__logger.exception("Failed to parse subscriber contracts")
            raise VoltalisValidationException("Failed to parse subscriber contracts") from err

        contracts = {contract.id: contract.to_energy_contract() for contract in parsed_contracts}
        return contracts

    async def get_programs(self) -> dict[int, Program]:
        quick_programs_response: HttpClientResponse[list[dict]]
        user_programs_response: HttpClientResponse[list[dict]]
        try:
            quick_programs_response, user_programs_response = cast(
                tuple[HttpClientResponse[list[dict]], HttpClientResponse[list[dict]]],
                await asyncio.gather(
                    self._client.send_request(
                        url="/api/site/{site_id}/quicksettings",
                        method="GET",
                    ),
                    self._client.send_request(
                        url="/api/site/{site_id}/programming/program",
                        method="GET",
                    ),
                ),
            )
        except HttpClientException as err:
            raise VoltalisConnectionException("Error connecting to Voltalis API to get programs") from err

        parsed_quick_programs: list[VoltalisProgramDto]
        parsed_user_programs: list[VoltalisProgramDto]
        try:
            parsed_quick_programs = TypeAdapter(list[VoltalisProgramDto]).validate_python(quick_programs_response.data)
            parsed_user_programs = TypeAdapter(list[VoltalisProgramDto]).validate_python(user_programs_response.data)
        except ValidationError as err:
            self.__logger.error("Error parsing programs: %s", err)
            raise VoltalisValidationException(*err.args) from err

        # Set program
        # /api/site/{{site_id}}/programming/program/{program_id}
        # Set quick program
        # /api/site/{{site_id}}/quicksettings/{program_id}/enable

        return {
            **{program.id: program.to_program(ProgramTypeEnum.QUICK) for program in parsed_quick_programs},
            **{program.id: program.to_program(ProgramTypeEnum.USER) for program in parsed_user_programs},
        }

    async def toggle_program(self, program: Program) -> None:
        url = (
            f"/api/site/{{site_id}}/quicksettings/{program.id}/enable"
            if program.type == ProgramTypeEnum.QUICK
            else f"/api/site/{{site_id}}/programming/program/{program.id}"
        )

        payload = VoltalisProgramUpdateDto(
            name=program.name,
            enabled=program.enabled,
        ).model_dump(mode="json", by_alias=True, exclude={"name"} if program.type == ProgramTypeEnum.QUICK else None)

        try:
            await self._client.send_request(
                url=url,
                method="PUT",
                body=payload,
            )
        except HttpClientException as err:
            raise VoltalisConnectionException("Error connecting to Voltalis API to toggle program") from err

        self.__logger.info("Program %s updated to %s", program.id, program.enabled)

    async def stop_modulation(self) -> None:
        is_debug = self.__logger.isEnabledFor(logging.DEBUG)
        if is_debug:
            # The whole capture must be done before the stop: the load shedding state is lost afterwards
            await self.__log_load_shedding_capture()

        response: HttpClientResponse[object]
        try:
            response = await self._client.send_request(
                url="/api/site/{site_id}/consumption/stopmodulation",
                method="POST",
            )
        except (HttpClientException, TimeoutError) as err:
            raise VoltalisConnectionException("Error connecting to Voltalis API to stop the load shedding") from err

        if is_debug:
            self.__logger.debug(
                "Load shedding capture - stopmodulation: HTTP %s %s", response.status, json.dumps(response.data)
            )
        self.__logger.info("Load shedding stopped")

    async def __log_load_shedding_capture(self) -> None:
        """Log the raw answers of the API. A failed request is logged too, and never prevents the stop."""

        self.__logger.debug("Load shedding capture - start")
        for route, query_params in self.LOAD_SHEDDING_CAPTURE_ROUTES:
            name = f"{route} {query_params}" if query_params else route
            try:
                async with asyncio.timeout(self.LOAD_SHEDDING_CAPTURE_TIMEOUT):
                    response: HttpClientResponse[object] = await self._client.send_request(
                        url=route,
                        method="GET",
                        query_params=query_params,
                    )
                self.__logger.debug("Load shedding capture - %s: %s", name, json.dumps(response.data))
            except Exception as err:
                status = err.response.status if isinstance(err, HttpClientException) and err.response else None
                self.__logger.debug(
                    "Load shedding capture - %s: failed (%s, HTTP %s)", name, type(err).__name__, status
                )
                if status == 429:
                    self.__logger.debug("Load shedding capture - interrupted by the Voltalis rate limit")
                    break
            await asyncio.sleep(self.LOAD_SHEDDING_CAPTURE_PAUSE)
        self.__logger.debug("Load shedding capture - end")
