from typing import Any

from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from propcache.api import cached_property

from custom_components.voltalis.apps.home_assistant.coordinators.base import BaseVoltalisCoordinator
from custom_components.voltalis.apps.home_assistant.entities.base_entities.voltalis_base_entity import (
    VoltalisBaseEntity,
)
from custom_components.voltalis.apps.home_assistant.entities.config_entry_data import VoltalisConfigEntry
from custom_components.voltalis.const import DOMAIN
from custom_components.voltalis.lib.domain.energy_contracts.energy_contract import EnergyContract


class VoltalisEnergyContractEntity(VoltalisBaseEntity):
    """Base class for Voltalis energy contract entities."""

    def __init__(
        self,
        entry: VoltalisConfigEntry,
        energy_contract: EnergyContract,
        coordinator: BaseVoltalisCoordinator[dict[int, Any]],
    ) -> None:
        """Initialize the energy contract entity."""
        super().__init__(entry, coordinator)

        self._energy_contract = energy_contract

        # Unique id for Home Assistant
        unique_id = f"{entry.runtime_data.site_id}"
        self._attr_unique_id = f"{unique_id}_{self._attr_translation_key}"

        contract_model = self.__get_energy_contract_model()
        self._attr_device_info: DeviceInfo = DeviceInfo(  # pyright: ignore[reportIncompatibleVariableOverride]
            identifiers={(DOMAIN, f"{unique_id}_energy_contract")},
            name=contract_model,
            manufacturer=energy_contract.company_name,
            model=contract_model,
            model_id=str(energy_contract.subscriber_id),
            configuration_url=f"https://myvoltalis.com/contract?mode=edit&contractId={energy_contract.id}",
            entry_type=DeviceEntryType.SERVICE,
        )

    @property
    def _current_energy_contract(self) -> EnergyContract | None:
        """
        Get the current contract of the site. Its id changes when the contract is renewed or replaced: the entities
        belong to the site and follow it.
        """
        return next(iter(self.coordinator.data.values()), None)

    @property
    def unique_internal_name(self) -> str:
        """Return a unique internal name for the entity."""
        return f"{self._energy_contract.name.lower()}_{self._attr_unique_id}"

    @cached_property
    def has_entity_name(self) -> bool:
        return True

    @cached_property
    def device_info(self) -> DeviceInfo:
        return self._attr_device_info

    def __get_energy_contract_model(self) -> str:
        """Return a formatted string representing the energy contract model."""

        contract_name = self._energy_contract.name
        contract_power = f"{self._energy_contract.subscribed_power} kVA"
        contract_type = self._energy_contract.type.value

        return f"{contract_name} | {contract_power} | {contract_type}"

    # ------------------------------------------------------------------
    # Availability handling
    # ------------------------------------------------------------------
    @property
    def available(self) -> bool:
        """Return True if entity is available.

        We consider an entity available only if:
        - The last coordinator update succeeded AND
        - Energy contract data exists for this entity AND
        - Subclass-specific data is present.
        """
        data = self._current_energy_contract
        if data is None:
            return False
        return self.coordinator.last_update_success and self._is_available_from_data(data)
