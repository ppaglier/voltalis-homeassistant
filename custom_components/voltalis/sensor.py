from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from custom_components.voltalis.apps.home_assistant.entities.base_entities.voltalis_base_entity import (
    VoltalisBaseEntity,
)
from custom_components.voltalis.apps.home_assistant.entities.base_entities.voltalis_device_entity import (
    VoltalisDeviceEntity,
)
from custom_components.voltalis.apps.home_assistant.entities.base_entities.voltalis_energy_contract_entity import (
    VoltalisEnergyContractEntity,
)
from custom_components.voltalis.apps.home_assistant.entities.base_entities.voltalis_system_entity import (
    VoltalisSystemEntity,
)
from custom_components.voltalis.apps.home_assistant.entities.config_entry_data import VoltalisConfigEntry
from custom_components.voltalis.apps.home_assistant.entities.device_entities.add_device_entities import (
    async_add_device_entities,
)
from custom_components.voltalis.apps.home_assistant.entities.device_entities.voltalis_device_current_mode_sensor import (  # noqa: E501
    VoltalisDeviceCurrentModeSensor,
)
from custom_components.voltalis.apps.home_assistant.entities.device_entities.voltalis_device_energy_daily_sensor import (  # noqa: E501
    VoltalisDeviceEnergyDailySensor,
)
from custom_components.voltalis.apps.home_assistant.entities.device_entities.voltalis_device_health_status_sensor import (  # noqa: E501
    VoltalisDeviceHealthStatusSensor,
)
from custom_components.voltalis.apps.home_assistant.entities.device_entities.voltalis_device_programming_sensor import (
    VoltalisDeviceProgrammingSensor,
)
from custom_components.voltalis.apps.home_assistant.entities.energy_contract_entities.current_tariff_sensor import (
    VoltalisEnergyContractCurrentTariffSensor,
)
from custom_components.voltalis.apps.home_assistant.entities.energy_contract_entities.kwh_current_price_sensor import (
    VoltalisEnergyContractKwhCurrentPriceSensor,
)
from custom_components.voltalis.apps.home_assistant.entities.energy_contract_entities.kwh_price_sensor import (
    VoltalisEnergyContractKwhPriceSensor,
)
from custom_components.voltalis.apps.home_assistant.entities.energy_contract_entities.subscribed_power_sensor import (
    VoltalisEnergyContractSubscribedPowerSensor,
)
from custom_components.voltalis.apps.home_assistant.entities.system_entities.energy_daily_sensor import (
    VoltalisSystemEnergyDailySensor,
)
from custom_components.voltalis.apps.home_assistant.entities.system_entities.live_power_sensor import (
    VoltalisSystemLivePowerSensor,
)
from custom_components.voltalis.apps.home_assistant.entities.system_entities.stop_load_shedding_available_at_sensor import (  # noqa: E501
    VoltalisSystemStopLoadSheddingAvailableAtSensor,
)
from custom_components.voltalis.lib.application.devices_management.dtos.device_dto import DeviceDto
from custom_components.voltalis.lib.domain.energy_contracts.energy_contract_enum import EnergyContractTypeEnum

# Limit parallel updates (the DataUpdateCoordinator already centralizes calls)
PARALLEL_UPDATES = 1


async def async_setup_entry(
    hass: HomeAssistant,
    entry: VoltalisConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Voltalis sensors from a config entry."""

    voltalis_home_assistant_module = entry.runtime_data.voltalis_home_assistant_module
    energy_contract_coordinator = voltalis_home_assistant_module.energy_contract_coordinator

    energy_contract_sensors: list[VoltalisEnergyContractEntity] = []
    current_contract = next(iter(energy_contract_coordinator.data.values()), None)
    if current_contract is not None:
        energy_contract_sensors.append(VoltalisEnergyContractSubscribedPowerSensor(entry, current_contract))

        # Create peak/off-peak specific sensors
        if current_contract.type == EnergyContractTypeEnum.BASE:
            energy_contract_sensors.append(VoltalisEnergyContractKwhPriceSensor(entry, current_contract, None))

        elif current_contract.type == EnergyContractTypeEnum.PEAK_OFF_PEAK:
            energy_contract_sensors.append(VoltalisEnergyContractCurrentTariffSensor(entry, current_contract))
            energy_contract_sensors.append(VoltalisEnergyContractKwhCurrentPriceSensor(entry, current_contract))
            energy_contract_sensors.append(VoltalisEnergyContractKwhPriceSensor(entry, current_contract, "peak"))
            energy_contract_sensors.append(VoltalisEnergyContractKwhPriceSensor(entry, current_contract, "off-peak"))

    system_sensors: list[VoltalisSystemEntity] = []
    system_sensors.append(VoltalisSystemLivePowerSensor(entry))
    system_sensors.append(VoltalisSystemEnergyDailySensor(entry, None))
    system_sensors.append(VoltalisSystemStopLoadSheddingAvailableAtSensor(entry))
    if current_contract and current_contract.type == EnergyContractTypeEnum.PEAK_OFF_PEAK:
        system_sensors.append(VoltalisSystemEnergyDailySensor(entry, "peak"))
        system_sensors.append(VoltalisSystemEnergyDailySensor(entry, "off-peak"))

    all_entities: dict[str, VoltalisBaseEntity] = {
        sensor.unique_internal_name: sensor for sensor in (energy_contract_sensors + system_sensors)
    }
    async_add_entities(all_entities.values())
    voltalis_home_assistant_module.logger.info(
        "Added %s Voltalis sensor entities: %s",
        len(all_entities),
        list(all_entities.keys()),
    )

    def create_device_sensors(device: DeviceDto) -> list[VoltalisDeviceEntity]:
        # Create the energy sensor for each device
        device_sensors: list[VoltalisDeviceEntity] = [VoltalisDeviceEnergyDailySensor(entry, device, None)]

        if device.programming.mode is not None:
            device_sensors.append(VoltalisDeviceCurrentModeSensor(entry, device))

        # Create the programming sensor for each device (if applicable)
        if device.programming.prog_type is not None:
            device_sensors.append(VoltalisDeviceProgrammingSensor(entry, device))

        # A contract of another type reloads the entry
        if current_contract is not None and (current_contract.type == EnergyContractTypeEnum.PEAK_OFF_PEAK):
            device_sensors.append(VoltalisDeviceEnergyDailySensor(entry, device, "peak"))
            device_sensors.append(VoltalisDeviceEnergyDailySensor(entry, device, "off-peak"))

        return device_sensors

    async_add_device_entities(entry=entry, async_add_entities=async_add_entities, create_entities=create_device_sensors)
    # Create the connected sensor for each device (if status is available)
    async_add_device_entities(
        entry=entry,
        async_add_entities=async_add_entities,
        create_entities=lambda device: [VoltalisDeviceHealthStatusSensor(entry, device)],
        required_coordinator=voltalis_home_assistant_module.device_health_coordinator,
    )
