from logging import Logger

from custom_components.voltalis.lib.application.devices_management.handlers.climates.disable_manual_mode_handler import (  # noqa: E501
    DisableManualModeHandler,
)
from custom_components.voltalis.lib.application.devices_management.handlers.climates.get_climate_action_handler import (  # noqa: E501
    GetClimateActionHandler,
)
from custom_components.voltalis.lib.application.devices_management.handlers.climates.get_climate_mode_handler import (
    GetClimateModeHandler,
)
from custom_components.voltalis.lib.application.devices_management.handlers.climates.set_climate_action_handler import (
    SetClimateActionHandler,
)
from custom_components.voltalis.lib.application.devices_management.handlers.climates.set_device_temperature_handler import (  # noqa: E501
    SetDeviceTemperatureHandler,
)
from custom_components.voltalis.lib.application.devices_management.handlers.climates.turn_off_device_handler import (
    TurnOffDeviceHandler,
)
from custom_components.voltalis.lib.application.devices_management.handlers.devices.get_device_mode_handler import (  # noqa: E501
    GetDeviceModeHandler,
)
from custom_components.voltalis.lib.application.devices_management.handlers.devices.get_devices_daily_energy_handler import (  # noqa: E501
    GetDevicesDailyEnergyHandler,
)  # noqa: E501
from custom_components.voltalis.lib.application.devices_management.handlers.devices.get_devices_handler import (
    GetDevicesHandler,
)
from custom_components.voltalis.lib.application.devices_management.handlers.devices.get_devices_health_handler import (
    GetDevicesHealthHandler,
)  # noqa: E501
from custom_components.voltalis.lib.application.devices_management.handlers.presets.get_device_preset_handler import (
    GetDevicePresetHandler,
)
from custom_components.voltalis.lib.application.devices_management.handlers.presets.get_device_presets_handler import (
    GetDevicePresetsHandler,
)
from custom_components.voltalis.lib.application.devices_management.handlers.presets.set_device_preset_handler import (
    SetDevicePresetHandler,
)
from custom_components.voltalis.lib.application.devices_management.handlers.water_heaters.get_water_heater_current_operation_handler import (  # noqa: E501
    GetWaterHeaterCurrentOperationHandler,
)
from custom_components.voltalis.lib.application.devices_management.handlers.water_heaters.set_water_heater_operation_handler import (  # noqa: E501
    SetWaterHeaterOperationHandler,
)
from custom_components.voltalis.lib.application.energy_contracts.handlers.get_current_energy_contract_handler import (
    GetCurrentEnergyContractHandler,
)
from custom_components.voltalis.lib.application.energy_contracts.handlers.get_energy_contract_current_tariff_handler import (  # noqa: E501
    GetEnergyContractCurrentTariffHandler,
)
from custom_components.voltalis.lib.application.energy_contracts.handlers.get_energy_contract_kwh_current_price_handler import (  # noqa: E501
    GetEnergyContractKwhCurrentPriceHandler,
)
from custom_components.voltalis.lib.application.energy_contracts.handlers.get_live_power_handler import (
    GetLivePowerHandler,
)
from custom_components.voltalis.lib.application.load_shedding.handlers.capture_load_shedding_handler import (
    CaptureLoadSheddingHandler,
)
from custom_components.voltalis.lib.application.load_shedding.handlers.stop_modulation_handler import (
    StopModulationHandler,
)
from custom_components.voltalis.lib.application.programs_management.handlers.get_programs_handler import (
    GetProgramsHandler,
)
from custom_components.voltalis.lib.application.programs_management.handlers.set_program_handler import (  # noqa: E501
    SetProgramHandler,
)
from custom_components.voltalis.lib.domain.shared.custom_model import CustomModel
from custom_components.voltalis.lib.domain.shared.providers.date_provider import DateProvider
from custom_components.voltalis.lib.domain.shared.providers.voltalis_provider import VoltalisProvider


class VoltalisModuleConfig(CustomModel):
    """Config for the voltalis module."""

    climate_min_temp: float
    climate_max_temp: float

    default_temperature: float
    default_away_temp: float
    default_eco_temp: float
    default_comfort_temp: float
    default_water_heater_temp: float


class VoltalisModule:
    """Module to initialize the voltalis lib."""

    def __init__(
        self,
        *,
        # Providers
        date_provider: DateProvider,
        logger: Logger,
        voltalis_provider: VoltalisProvider,
        # Config
        config: VoltalisModuleConfig,
    ) -> None:
        """Initialize the the voltalis module."""

        # Providers
        self.date_provider = date_provider
        self.logger = logger
        self.__voltalis_provider = voltalis_provider

        # Config
        self.config = config

    def setup_handlers(self) -> None:
        """Setup the handlers."""

        # Devices management
        self.get_devices_handler = GetDevicesHandler(
            logger=self.logger,
            voltalis_provider=self.__voltalis_provider,
        )
        self.get_devices_health_handler = GetDevicesHealthHandler(
            voltalis_provider=self.__voltalis_provider,
        )
        self.get_devices_daily_energy_handler = GetDevicesDailyEnergyHandler(
            voltalis_provider=self.__voltalis_provider,
        )
        self.get_device_mode_handler = GetDeviceModeHandler()

        # Device presets

        self.get_device_presets_handler = GetDevicePresetsHandler()
        self.get_device_preset_handler = GetDevicePresetHandler()
        self.set_device_preset_handler = SetDevicePresetHandler(
            logger=self.logger,
            date_provider=self.date_provider,
            voltalis_provider=self.__voltalis_provider,
            default_temperature=self.config.default_temperature,
            default_away_temperature=self.config.default_away_temp,
            default_eco_temperature=self.config.default_eco_temp,
            default_comfort_temperature=self.config.default_comfort_temp,
        )

        # Device water heater operations

        self.get_water_heater_current_operation_handler = GetWaterHeaterCurrentOperationHandler()
        self.set_water_heater_operation_handler = SetWaterHeaterOperationHandler(
            logger=self.logger,
            date_provider=self.date_provider,
            voltalis_provider=self.__voltalis_provider,
            default_water_heater_temp=self.config.default_water_heater_temp,
        )

        # Device climate management

        self.get_climate_mode_handler = GetClimateModeHandler()

        self.get_climate_action_handler = GetClimateActionHandler()
        self.set_climate_action_handler = SetClimateActionHandler(
            logger=self.logger,
            date_provider=self.date_provider,
            voltalis_provider=self.__voltalis_provider,
            default_temperature=self.config.default_temperature,
            default_away_temperature=self.config.default_away_temp,
            default_eco_temperature=self.config.default_eco_temp,
            default_comfort_temperature=self.config.default_comfort_temp,
        )

        self.turn_off_device_handler = TurnOffDeviceHandler(
            logger=self.logger,
            date_provider=self.date_provider,
            voltalis_provider=self.__voltalis_provider,
            default_temperature=self.config.default_temperature,
            default_away_temperature=self.config.default_away_temp,
            default_eco_temperature=self.config.default_eco_temp,
            default_comfort_temperature=self.config.default_comfort_temp,
        )

        self.set_device_temperature_handler = SetDeviceTemperatureHandler(
            logger=self.logger,
            date_provider=self.date_provider,
            voltalis_provider=self.__voltalis_provider,
            default_temperature=self.config.default_temperature,
            default_away_temperature=self.config.default_away_temp,
            default_eco_temperature=self.config.default_eco_temp,
            default_comfort_temperature=self.config.default_comfort_temp,
        )
        self.disable_manual_mode_handler = DisableManualModeHandler(
            logger=self.logger,
            date_provider=self.date_provider,
            voltalis_provider=self.__voltalis_provider,
            default_temperature=self.config.default_temperature,
            default_away_temp=self.config.default_away_temp,
            default_eco_temp=self.config.default_eco_temp,
            default_comfort_temp=self.config.default_comfort_temp,
        )

        # energy contracts
        self.get_current_energy_contract_handler = GetCurrentEnergyContractHandler(
            date_provider=self.date_provider,
            voltalis_provider=self.__voltalis_provider,
        )
        self.get_energy_contract_current_tariff_handler = GetEnergyContractCurrentTariffHandler(
            date_provider=self.date_provider,
        )
        self.get_energy_contract_kwh_current_price_handler = GetEnergyContractKwhCurrentPriceHandler()
        self.get_live_power_handler = GetLivePowerHandler(
            voltalis_provider=self.__voltalis_provider,
        )

        # programs management
        self.get_programs_handler = GetProgramsHandler(
            voltalis_provider=self.__voltalis_provider,
        )
        self.set_program_handler = SetProgramHandler(
            voltalis_provider=self.__voltalis_provider,
        )

        # load shedding
        self.stop_modulation_handler = StopModulationHandler(
            date_provider=self.date_provider,
            voltalis_provider=self.__voltalis_provider,
        )
        self.capture_load_shedding_handler = CaptureLoadSheddingHandler(
            voltalis_provider=self.__voltalis_provider,
        )
