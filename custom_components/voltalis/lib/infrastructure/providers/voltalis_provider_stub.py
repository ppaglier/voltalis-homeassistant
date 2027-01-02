from datetime import date

from custom_components.voltalis.lib.domain.devices_management.climates.manual_setting import (
    ManualSetting,
    ManualSettingUpdate,
)
from custom_components.voltalis.lib.domain.devices_management.devices.device import Device
from custom_components.voltalis.lib.domain.devices_management.energy.device_energy import EnergyRecord
from custom_components.voltalis.lib.domain.devices_management.health.device_health import DeviceHealth
from custom_components.voltalis.lib.domain.energy_contracts.energy_contract import EnergyContract
from custom_components.voltalis.lib.domain.energy_contracts.live_power import LivePower
from custom_components.voltalis.lib.domain.programs_management.programs.program import Program
from custom_components.voltalis.lib.domain.programs_management.programs.program_enum import ProgramTypeEnum
from custom_components.voltalis.lib.domain.shared.exceptions import VoltalisConnectionException
from custom_components.voltalis.lib.domain.shared.providers.voltalis_provider import VoltalisProvider


class VoltalisProviderStub(VoltalisProvider):
    """Stub implementation of the VoltalisProvider for testing purposes."""

    def __init__(self) -> None:
        self._devices: dict[int, Device] = {}
        self._devices_health: dict[int, DeviceHealth] = {}
        self._live_power = LivePower(power=0.0)
        self._devices_energy: dict[int, list[EnergyRecord]] = {}
        self._manual_settings: dict[int, ManualSetting] = {}
        self._energy_contracts: dict[int, EnergyContract] = {}
        self._programs: dict[int, Program] = {}
        self._unreachable_program_ids: set[int] = set()
        self._stop_modulation_count = 0

    def set_devices(self, devices: list[Device]) -> None:
        self._devices = {device.id: device for device in devices}

    def set_devices_health(self, devices_health: list[DeviceHealth]) -> None:
        self._devices_health = {device_health.device_id: device_health for device_health in devices_health}

    def set_live_power(self, power: LivePower) -> None:
        self._live_power = power

    def set_devices_energy(self, devices_energy: dict[int, list[EnergyRecord]]) -> None:
        self._devices_energy = devices_energy

    def set_manual_settings(self, manual_settings: list[ManualSetting]) -> None:
        self._manual_settings = {manual_setting.id: manual_setting for manual_setting in manual_settings}

    def set_energy_contracts(self, energy_contracts: list[EnergyContract]) -> None:
        self._energy_contracts = {energy_contract.id: energy_contract for energy_contract in energy_contracts}

    def set_programs(self, programs: list[Program]) -> None:
        # Copies, like the answers of an API: changing a program requires toggle_program
        self._programs = {program.id: program.model_copy() for program in programs}

    def set_unreachable_programs(self, program_ids: set[int]) -> None:
        """Make the changes of these programs fail."""
        self._unreachable_program_ids = program_ids

    # ------------------------------------------------------------
    # Implementation of VoltalisProvider methods
    # ------------------------------------------------------------

    async def get_devices(self) -> dict[int, Device]:
        return self._devices

    async def get_devices_health(self) -> dict[int, DeviceHealth]:
        return self._devices_health

    async def get_live_power(self) -> LivePower:
        return self._live_power

    async def get_devices_daily_energy(self, target_date: date) -> dict[int, list[EnergyRecord]]:
        devices_energy = {
            device_id: [record for record in records if record.timestamp.date() == target_date]
            for device_id, records in self._devices_energy.items()
        }
        return devices_energy

    async def get_manual_settings(self) -> dict[int, ManualSetting]:
        return {manual_setting.id_appliance: manual_setting for manual_setting in self._manual_settings.values()}

    async def set_manual_setting(self, manual_setting_id: int, setting: ManualSettingUpdate) -> None:
        existing_setting = self._manual_settings[manual_setting_id]
        updated_setting = existing_setting.model_copy(update=setting.model_dump(exclude_unset=True))
        self._manual_settings[manual_setting_id] = updated_setting

    async def get_energy_contracts(self) -> dict[int, EnergyContract]:
        return self._energy_contracts

    async def get_programs(self) -> dict[int, Program]:
        return {
            program_id: program.model_copy()
            for program_id, program in self._programs.items()
            if program.type in [ProgramTypeEnum.USER, ProgramTypeEnum.QUICK]
        }

    async def toggle_program(self, program: Program) -> None:
        if program.id in self._unreachable_program_ids:
            raise VoltalisConnectionException("Error connecting to Voltalis API to toggle program")
        self._programs[program.id].enabled = program.enabled

    async def stop_modulation(self) -> None:
        self._stop_modulation_count += 1

    async def capture_load_shedding(self) -> None:
        pass
