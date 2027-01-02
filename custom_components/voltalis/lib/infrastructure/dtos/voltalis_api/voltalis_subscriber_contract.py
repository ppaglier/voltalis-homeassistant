from datetime import date, time
from typing import Annotated

from pydantic import Field

from custom_components.voltalis.lib.domain.energy_contracts.energy_contract import EnergyContract, EnergyContractPrices
from custom_components.voltalis.lib.domain.energy_contracts.energy_contract_enum import EnergyContractTypeEnum
from custom_components.voltalis.lib.domain.shared.custom_model import CustomModel
from custom_components.voltalis.lib.domain.shared.range_model import RangeModel


class VoltalisTimeRange(CustomModel):
    """Class to represent time ranges for peak/off-peak hours"""

    from_time: Annotated[time, Field(alias="from")]
    to_time: Annotated[time, Field(alias="to")]

    def to_range(self) -> RangeModel[time]:
        """Convert to domain model, whose end is excluded: 23:59 means the end of the day, last minute included."""

        end = time.max if self.to_time >= time(23, 59) else self.to_time
        return RangeModel(start=self.from_time, end=end)


class VoltalisSubscriberContractDto(CustomModel):
    """Class to represent a Voltalis subscriber contract DTO"""

    id: int
    subscriber_id: Annotated[int, Field(alias="subscriberId")]
    company_name: Annotated[str, Field(alias="companyName")]
    name: str
    subscribed_power: Annotated[int, Field(alias="subscribedPower")]
    is_peak_off_peak_contract: Annotated[bool, Field(alias="isPeakOffPeakContract")]
    end_date: Annotated[date | None, Field(alias="endDate")] = None

    subscription_base_price: Annotated[float | None, Field(alias="subscriptionBasePrice")] = None
    subscription_peak_off_peak_base_price: Annotated[float | None, Field(alias="subscriptionPeakOffPeakBasePrice")] = (
        None
    )
    kwh_base_price: Annotated[float | None, Field(alias="kwhBasePrice")] = None
    kwh_peak_hour_price: Annotated[float | None, Field(alias="kwhPeakHourPrice")] = None
    kwh_off_peak_hour_price: Annotated[float | None, Field(alias="kwhOffpeakHourPrice")] = None

    peak_hours: Annotated[list[VoltalisTimeRange], Field(alias="peakHours")]
    off_peak_hours: Annotated[list[VoltalisTimeRange], Field(alias="offpeakHours")]

    @staticmethod
    def from_energy_contract(energy_contract: EnergyContract) -> "VoltalisSubscriberContractDto":
        return VoltalisSubscriberContractDto(
            id=energy_contract.id,
            subscriber_id=energy_contract.subscriber_id,
            company_name=energy_contract.company_name,
            name=energy_contract.name,
            subscribed_power=energy_contract.subscribed_power,
            is_peak_off_peak_contract=(energy_contract.type == EnergyContractTypeEnum.PEAK_OFF_PEAK),
            end_date=energy_contract.end_date,
            subscription_base_price=(
                energy_contract.prices.subscription if energy_contract.type == EnergyContractTypeEnum.BASE else None
            ),
            subscription_peak_off_peak_base_price=(
                energy_contract.prices.subscription
                if energy_contract.type == EnergyContractTypeEnum.PEAK_OFF_PEAK
                else None
            ),
            kwh_base_price=energy_contract.prices.kwh_base,
            kwh_peak_hour_price=energy_contract.prices.kwh_peak,
            kwh_off_peak_hour_price=energy_contract.prices.kwh_off_peak,
            peak_hours=[
                VoltalisTimeRange(from_time=time_range.start, to_time=time_range.end)
                for time_range in energy_contract.peak_hours
            ],
            off_peak_hours=[
                VoltalisTimeRange(from_time=time_range.start, to_time=time_range.end)
                for time_range in energy_contract.off_peak_hours
            ],
        )

    def to_energy_contract(self) -> EnergyContract:
        return EnergyContract(
            id=self.id,
            subscriber_id=self.subscriber_id,
            company_name=self.company_name,
            name=self.name,
            subscribed_power=self.subscribed_power,
            end_date=self.end_date,
            type=(
                EnergyContractTypeEnum.BASE
                if not self.is_peak_off_peak_contract
                else EnergyContractTypeEnum.PEAK_OFF_PEAK
            ),
            prices=EnergyContractPrices(
                subscription=(
                    (self.subscription_base_price or 0.0)
                    if not self.is_peak_off_peak_contract
                    else (self.subscription_peak_off_peak_base_price or 0.0)
                ),
                kwh_base=self.kwh_base_price,
                kwh_peak=self.kwh_peak_hour_price,
                kwh_off_peak=self.kwh_off_peak_hour_price,
            ),
            peak_hours=[time_range.to_range() for time_range in self.peak_hours],
            off_peak_hours=[time_range.to_range() for time_range in self.off_peak_hours],
        )
