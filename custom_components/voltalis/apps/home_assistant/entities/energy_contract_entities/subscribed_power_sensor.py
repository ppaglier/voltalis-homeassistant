from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.const import UnitOfApparentPower
from homeassistant.core import callback

from custom_components.voltalis.apps.home_assistant.entities.base_entities.voltalis_energy_contract_entity import (
    VoltalisEnergyContractEntity,
)
from custom_components.voltalis.apps.home_assistant.entities.config_entry_data import VoltalisConfigEntry
from custom_components.voltalis.lib.domain.energy_contracts.energy_contract import EnergyContract


class VoltalisEnergyContractSubscribedPowerSensor(VoltalisEnergyContractEntity, SensorEntity):  # pyright: ignore[reportIncompatibleVariableOverride]
    """Sensor entity for Voltalis energy contract subscribed power."""

    _attr_device_class = SensorDeviceClass.APPARENT_POWER
    _attr_native_unit_of_measurement = UnitOfApparentPower.KILO_VOLT_AMPERE
    _attr_translation_key = "energy_contract_subscribed_power"
    _attr_icon = "mdi:meter-electric"

    def __init__(self, entry: VoltalisConfigEntry, energy_contract: EnergyContract) -> None:
        """Initialize the energy contract subscribed power sensor."""
        super().__init__(
            entry, energy_contract, entry.runtime_data.voltalis_home_assistant_module.energy_contract_coordinator
        )

    @callback
    def _handle_coordinator_update(self) -> None:
        """Handle updated data from the coordinator."""

        energy_contract = self._voltalis_module.energy_contract_coordinator.data.get(self._energy_contract.id)
        if energy_contract is None:
            self._voltalis_module.logger.warning("Energy contract with id %s is None", self._energy_contract.id)
            super()._handle_coordinator_update()
            return

        new_value = energy_contract.subscribed_power
        if new_value is not None:
            self._attr_native_value = new_value
        # The base class writes the state, also when only the availability changed
        super()._handle_coordinator_update()

    # ------------------------------------------------------------------
    # Availability handling override
    # ------------------------------------------------------------------
    def _is_available_from_data(self, data: EnergyContract) -> bool:
        return data.subscribed_power is not None
