from datetime import datetime
from typing import Callable

from homeassistant.components.sensor import SensorEntity, SensorStateClass
from homeassistant.const import CURRENCY_EURO, UnitOfEnergy
from homeassistant.core import callback
from homeassistant.helpers.event import async_track_time_change

from custom_components.voltalis.apps.home_assistant.entities.base_entities.voltalis_energy_contract_entity import (
    VoltalisEnergyContractEntity,
)
from custom_components.voltalis.apps.home_assistant.entities.config_entry_data import VoltalisConfigEntry
from custom_components.voltalis.lib.application.energy_contracts.queries.get_energy_contract_current_tariff_query import (  # noqa: E501
    GetEnergyContractCurrentTariffQuery,
)
from custom_components.voltalis.lib.application.energy_contracts.queries.get_energy_contract_kwh_current_price_query import (  # noqa: E501
    GetEnergyContractKwhCurrentPriceQuery,
)
from custom_components.voltalis.lib.domain.energy_contracts.energy_contract import EnergyContract
from custom_components.voltalis.lib.domain.energy_contracts.energy_contract_current_tariff_enum import (
    EnergyContractCurrentTariffEnum,
)
from custom_components.voltalis.lib.domain.energy_contracts.energy_contract_enum import EnergyContractTypeEnum


class VoltalisEnergyContractKwhCurrentPriceSensor(VoltalisEnergyContractEntity, SensorEntity):  # pyright: ignore[reportIncompatibleVariableOverride]
    """Sensor entity for Voltalis energy contract kWh current price."""

    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = f"{CURRENCY_EURO}/{UnitOfEnergy.KILO_WATT_HOUR}"
    _attr_translation_key = "energy_contract_kwh_current_price"
    _attr_icon = "mdi:currency-eur"

    def __init__(
        self,
        entry: VoltalisConfigEntry,
        energy_contract: EnergyContract,
    ) -> None:
        """Initialize the energy contract kWh current price sensor."""
        super().__init__(
            entry, energy_contract, entry.runtime_data.voltalis_home_assistant_module.energy_contract_coordinator
        )
        self.__date_provider = self._voltalis_module.date_provider
        self.__current_mode: EnergyContractCurrentTariffEnum | None = None
        self.__unsub: Callable | None = None

    @property
    def icon(self) -> str:
        """Return the icon to use for this entity."""
        current = self.__current_mode
        if current is not None:
            if current == EnergyContractCurrentTariffEnum.PEAK:
                return "mdi:gauge-full"
            if current == EnergyContractCurrentTariffEnum.OFF_PEAK:
                return "mdi:gauge-low"
            return "mdi:gauge"
        return "mdi:gauge-empty"

    @callback
    def _handle_coordinator_update(self) -> None:
        """Handle updated data from the coordinator, without waiting for the next minute."""

        self.hass.async_create_task(self.__update(self.__date_provider.get_now()))
        # The base class writes the state, also when only the availability changed
        super()._handle_coordinator_update()

    async def __update(self, _: datetime) -> None:
        energy_contract = self._current_energy_contract
        if energy_contract is None:
            self._voltalis_module.logger.debug("Energy contract with id %s is None", self._energy_contract.id)
            return

        current_mode = await self._voltalis_module.get_energy_contract_current_tariff_handler.handle(
            GetEnergyContractCurrentTariffQuery(
                type=energy_contract.type, off_peak_hours=energy_contract.off_peak_hours
            )
        )

        new_value = await self._voltalis_module.get_energy_contract_kwh_current_price_handler.handle(
            GetEnergyContractKwhCurrentPriceQuery(
                current_mode=current_mode,
                base_kwh_cost=energy_contract.prices.kwh_base,
                peak_kwh_cost=energy_contract.prices.kwh_peak,
                off_peak_kwh_cost=energy_contract.prices.kwh_off_peak,
            )
        )

        has_new_mode = self.__current_mode != current_mode
        self.__current_mode = current_mode

        # Without a price, the state becomes unknown: the price of the other tariff would be wrong
        if self._attr_native_value == new_value and not has_new_mode:
            return

        self._attr_native_value = new_value
        self.async_write_ha_state()

    async def async_added_to_hass(self) -> None:
        # Start periodic updates every minute
        self.__unsub = async_track_time_change(
            self.hass,
            self.__update,
            second=0,  # Start every minute at second 0
        )

        await self.__update(self.__date_provider.get_now())
        # Last, because it writes the state
        await super().async_added_to_hass()

    async def async_will_remove_from_hass(self) -> None:
        if self.__unsub:
            self.__unsub()
            self.__unsub = None
        await super().async_will_remove_from_hass()

    # ------------------------------------------------------------------
    # Availability handling override
    # ------------------------------------------------------------------
    def _is_available_from_data(self, data: EnergyContract) -> bool:
        if data.type == EnergyContractTypeEnum.BASE:
            return data.prices.kwh_base is not None
        return data.prices.kwh_peak is not None or data.prices.kwh_off_peak is not None
