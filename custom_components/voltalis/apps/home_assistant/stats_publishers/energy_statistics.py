from __future__ import annotations

import asyncio
from collections import defaultdict
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from logging import Logger

from homeassistant.components import persistent_notification
from homeassistant.components.recorder.models import StatisticData, StatisticMeanType, StatisticMetaData
from homeassistant.components.recorder.statistics import async_add_external_statistics, get_last_statistics
from homeassistant.const import CURRENCY_EURO, UnitOfEnergy
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import device_registry
from homeassistant.helpers.recorder import get_instance
from homeassistant.helpers.translation import async_get_translations
from homeassistant.util import dt as dt_util
from homeassistant.util.unit_conversion import EnergyConverter

from custom_components.voltalis.apps.home_assistant.coordinators.base import BaseVoltalisCoordinator
from custom_components.voltalis.const import DOMAIN
from custom_components.voltalis.lib.application.devices_management.handlers.devices.get_devices_daily_energy_handler import (  # noqa: E501
    GetDevicesDailyEnergyHandler,
)
from custom_components.voltalis.lib.domain.devices_management.energy.device_energy import DeviceEnergy, EnergyRecord
from custom_components.voltalis.lib.domain.energy_contracts.energy_contract import EnergyContract
from custom_components.voltalis.lib.domain.energy_contracts.energy_contract_enum import EnergyContractTypeEnum
from custom_components.voltalis.lib.domain.shared.exceptions import VoltalisConnectionException, VoltalisException
from custom_components.voltalis.lib.domain.shared.providers.date_provider import DateProvider

PEAK = "peak"
OFF_PEAK = "off-peak"


@dataclass(frozen=True, slots=True)
class _LastStatistic:
    """Last hour stored by the Recorder for one statistic."""

    start: float
    sum: float


class VoltalisEnergyStatisticsPublisher:
    """Publish Voltalis hourly energy and cost as Home Assistant external statistics.

    Same approach as Home Assistant's suez_water integration: each update reads the last statistic stored
    by the Recorder and appends only the hours after it, continuing its running sum. Hours missed while
    Home Assistant was stopped are caught up at the next update. Values that Voltalis corrects after they
    were published are ignored.

    When a series has no statistic yet (first setup, new device, new tariff), the update imports
    HISTORY_DAYS days of history: series that already have rows keep only their newer hours. It runs in
    the background and shows a notification while it lasts.
    """

    HISTORY_DAYS = 365
    # Days fetched before their statistics are written, so an interrupted import keeps its progress
    DAYS_PER_BATCH = 30
    NOTIFICATION_ID = "voltalis_statistics_backfill"
    # Voltalis completes an hour about an hour after it ended (see VoltalisDeviceEnergyDailyCoordinator)
    PUBLISH_DELAY = timedelta(hours=1)

    def __init__(
        self,
        *,
        hass: HomeAssistant,
        entry_id: str,
        site_id: str,
        logger: Logger,
        date_provider: DateProvider,
        energy_coordinator: BaseVoltalisCoordinator[dict[int, DeviceEnergy]],
        energy_contract_coordinator: BaseVoltalisCoordinator[dict[int, EnergyContract]],
        daily_energy_handler: GetDevicesDailyEnergyHandler,
    ) -> None:
        self.__hass = hass
        self.__entry_id = entry_id
        self.__site_id = site_id
        # One per site: the first import to end must not remove the notification of another one
        self.__notification_id = f"{self.NOTIFICATION_ID}_{site_id}"
        self.__logger = logger
        self.__date_provider = date_provider
        self.__energy_coordinator = energy_coordinator
        self.__energy_contract_coordinator = energy_contract_coordinator
        self.__daily_energy_handler = daily_energy_handler
        self.__device_registry = device_registry.async_get(hass)
        self.__lock = asyncio.Lock()
        self.__remove_listeners: list[Callable[[], None]] = []
        self.__update_task: asyncio.Task[None] | None = None
        self.__imported_statistic_ids: set[str] = set()

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------

    def start(self) -> None:
        """Catch up in the background now, then update after each refresh of the energy or of the contract."""
        if not self.__remove_listeners:
            # The contract too: Home Assistant only refreshes a coordinator that has a listener, and every contract
            # sensor can be disabled
            self.__remove_listeners = [
                self.__energy_coordinator.async_add_listener(self.__schedule_update),
                self.__energy_contract_coordinator.async_add_listener(self.__schedule_update),
            ]
        self.__schedule_update()

    async def async_stop(self) -> None:
        """Stop updating and cancel a running update."""
        for remove_listener in self.__remove_listeners:
            remove_listener()
        self.__remove_listeners = []

        task, self.__update_task = self.__update_task, None
        if task is None or task.done():
            return
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass

    @callback
    def __schedule_update(self) -> None:
        # A running update is enough: the next one will append whatever it did not see
        if self.__update_task is not None and not self.__update_task.done():
            return
        self.__update_task = self.__hass.async_create_background_task(
            self.__async_safe_update(), name=f"{DOMAIN} energy statistics {self.__site_id}"
        )

    async def __async_safe_update(self) -> None:
        try:
            await self.async_update()
        except asyncio.CancelledError:
            raise
        except VoltalisConnectionException as err:
            # Like the coordinators: the next update catches up
            self.__logger.info("Voltalis energy statistics update failed: %s", err)
        except VoltalisException as err:
            self.__logger.error("Voltalis energy statistics update failed: %s", err)
        except Exception:
            self.__logger.exception("Voltalis energy statistics update failed")

    # ------------------------------------------------------------------
    # Update
    # ------------------------------------------------------------------

    async def async_update(self) -> None:
        """Append every hour Voltalis returns after the last statistic stored by the Recorder."""
        async with self.__lock:
            now = self.__date_provider.get_now()
            today = now.date()
            today_data = self.__energy_coordinator.data or {}

            # Every series resumes from its own last row; a series with no row yet needs the history
            statistic_ids = self.__get_statistic_ids(today_data)
            if not statistic_ids:
                # No contract: nothing to publish, and an import would fetch the history for nothing
                self.__logger.debug("No Voltalis energy contract: energy statistics are not updated")
                return
            last_statistics = [await self.__get_last_statistic(statistic_id) for statistic_id in statistic_ids]
            missing_ids = {
                statistic_id
                for statistic_id, last_statistic in zip(statistic_ids, last_statistics, strict=True)
                if last_statistic is None and statistic_id not in self.__imported_statistic_ids
            }
            known_days = [self.__day_of(last_statistic) for last_statistic in last_statistics if last_statistic]

            is_history_import = bool(missing_ids)
            if is_history_import:
                first_day = today - timedelta(days=self.HISTORY_DAYS)
            else:
                # No day is known when the import found nothing: Voltalis had no data at all
                first_day = min(known_days, default=today - timedelta(days=1))
            self.__logger.debug("Updating Voltalis energy statistics since %s", first_day)

            if is_history_import:
                await self.__async_show_import_notification()
            try:
                # Same delay as the energy coordinator: an hour is published once it ended more than an hour ago
                await self.__async_publish_past_days(first_day, today, cutoff=now - self.PUBLISH_DELAY)
                # Today's completed hours come from the energy coordinator: no extra API call
                await self.__async_publish(today_data)
            finally:
                if is_history_import:
                    persistent_notification.async_dismiss(self.__hass, self.__notification_id)

            # Only after a successful import: a failed one must run again at the next update.
            # A series Voltalis has no data for must not start a new import at every update.
            self.__imported_statistic_ids.update(missing_ids)

    def __get_statistic_ids(self, today_data: dict[int, DeviceEnergy]) -> list[str]:
        """IDs of every series the contracts and today's devices should have."""
        statistic_ids: list[str] = []
        for energy_contract in self.__energy_contract_coordinator.data.values():
            for suffix in self.__get_tariff_suffixes(energy_contract):
                statistic_ids.append(self.__get_statistic_id(stat_suffix=f"system_energy_daily{suffix}"))
                statistic_ids.append(self.__get_statistic_id(stat_suffix=f"system_energy_cost{suffix}"))
                statistic_ids.extend(
                    self.__get_statistic_id(stat_suffix=f"device_energy_daily{suffix}", device_id=device_id)
                    for device_id, device_energy in today_data.items()
                    # A device with no record yet today could not create its series
                    if device_energy.daily_energy_records
                )
        return statistic_ids

    @staticmethod
    def __get_tariff_suffixes(energy_contract: EnergyContract) -> tuple[str, ...]:
        if energy_contract.type == EnergyContractTypeEnum.PEAK_OFF_PEAK:
            return ("", f"_{PEAK}", f"_{OFF_PEAK}")
        return ("",)

    async def __async_publish_past_days(self, first_day: date, today: date, *, cutoff: datetime) -> None:
        """Fetch days from first_day to yesterday and publish them in batches.

        On the day of the cutoff, only the hours that ended before it are kept: shortly after midnight,
        yesterday's last hour is not complete yet.
        """
        batch: dict[int, list[EnergyRecord]] = defaultdict(list)
        batch_days = 0
        day = first_day
        while day < today:
            target_time = cutoff.time() if day == cutoff.date() else None
            devices_energy = await self.__daily_energy_handler.handle(target_date=day, target_time=target_time)
            for device_id, device_energy in devices_energy.items():
                batch[device_id].extend(device_energy.daily_energy_records)
            batch_days += 1
            day += timedelta(days=1)

            if batch_days == self.DAYS_PER_BATCH or day == today:
                await self.__async_publish(
                    {device_id: DeviceEnergy(daily_energy_records=records) for device_id, records in batch.items()}
                )
                batch = defaultdict(list)
                batch_days = 0

    async def __async_publish(self, devices_data: dict[int, DeviceEnergy]) -> None:
        """Publish every series of the contracts for the given records."""
        if not devices_data:
            return

        translations = await async_get_translations(
            self.__hass, self.__hass.config.language, "entity", integrations=[DOMAIN]
        )

        for energy_contract in self.__energy_contract_coordinator.data.values():
            for suffix in self.__get_tariff_suffixes(energy_contract):
                sensor_type = suffix.removeprefix("_") or None

                await self.__async_publish_series(
                    stat_suffix=f"system_energy_daily{suffix}",
                    translations=translations,
                    hourly_values=self.__get_energy_by_hour(devices_data.values(), sensor_type),
                )
                await self.__async_publish_series(
                    stat_suffix=f"system_energy_cost{suffix}",
                    translations=translations,
                    hourly_values=self.__get_cost_by_hour(devices_data.values(), sensor_type, energy_contract),
                    unit_of_measurement=CURRENCY_EURO,
                    unit_class=None,
                )
                for device_id, device_data in devices_data.items():
                    await self.__async_publish_series(
                        stat_suffix=f"device_energy_daily{suffix}",
                        translations=translations,
                        hourly_values=self.__get_energy_by_hour([device_data], sensor_type),
                        device_id=device_id,
                    )

        # The next update reads the last statistics back: wait until the Recorder has written these
        await get_instance(self.__hass).async_block_till_done()

    async def __async_publish_series(
        self,
        *,
        stat_suffix: str,
        translations: dict[str, str],
        hourly_values: dict[datetime, float],
        device_id: int | None = None,
        unit_of_measurement: str = UnitOfEnergy.WATT_HOUR,
        unit_class: str | None = EnergyConverter.UNIT_CLASS,
    ) -> None:
        statistic_id = self.__get_statistic_id(stat_suffix=stat_suffix, device_id=device_id)
        last_statistic = await self.__get_last_statistic(statistic_id)

        running_sum = last_statistic.sum if last_statistic else 0.0
        statistics: list[StatisticData] = []
        for start in sorted(hourly_values):
            if last_statistic is not None and start.timestamp() <= last_statistic.start:
                continue
            running_sum += hourly_values[start]
            statistics.append(StatisticData(start=start, state=hourly_values[start], sum=running_sum))

        if not statistics:
            return

        async_add_external_statistics(
            self.__hass,
            StatisticMetaData(
                mean_type=StatisticMeanType.NONE,
                has_sum=True,
                name=self.__get_statistic_name(stat_suffix=stat_suffix, translations=translations, device_id=device_id),
                source=DOMAIN,
                statistic_id=statistic_id,
                unit_class=unit_class,
                unit_of_measurement=unit_of_measurement,
            ),
            statistics,
        )
        self.__logger.debug("Added %s Voltalis statistics for %s", len(statistics), statistic_id)

    # ------------------------------------------------------------------
    # Hourly values
    # ------------------------------------------------------------------

    @classmethod
    def __get_energy_by_hour(
        cls, devices_data: Iterable[DeviceEnergy], sensor_type: str | None
    ) -> dict[datetime, float]:
        """Sum the energy (Wh) of the given devices for each hour."""
        totals: defaultdict[datetime, float] = defaultdict(float)
        for device_data in devices_data:
            for record in device_data.daily_energy_records:
                if sensor_type == PEAK:
                    value = record.peak or 0.0
                elif sensor_type == OFF_PEAK:
                    value = record.off_peak or 0.0
                else:
                    value = record.total
                totals[cls.__hour_of(record)] += value
        return dict(totals)

    @classmethod
    def __get_cost_by_hour(
        cls,
        devices_data: Iterable[DeviceEnergy],
        sensor_type: str | None,
        energy_contract: EnergyContract,
    ) -> dict[datetime, float]:
        """Cost (EUR) of the given devices for each hour, at the contract's current prices."""
        prices = energy_contract.prices
        totals: defaultdict[datetime, float] = defaultdict(float)
        for device_data in devices_data:
            for record in device_data.daily_energy_records:
                if sensor_type == PEAK:
                    cost_wh = (record.peak or 0.0) * (prices.kwh_peak or 0.0)
                elif sensor_type == OFF_PEAK:
                    cost_wh = (record.off_peak or 0.0) * (prices.kwh_off_peak or 0.0)
                elif energy_contract.type == EnergyContractTypeEnum.PEAK_OFF_PEAK:
                    cost_wh = (record.peak or 0.0) * (prices.kwh_peak or 0.0)
                    cost_wh += (record.off_peak or 0.0) * (prices.kwh_off_peak or 0.0)
                else:
                    cost_wh = record.total * (prices.kwh_base or 0.0)
                totals[cls.__hour_of(record)] += cost_wh / 1000
        return dict(totals)

    @staticmethod
    def __hour_of(record: EnergyRecord) -> datetime:
        """Start of the hour of a record, in the local time zone (Voltalis gives site-local times)."""
        start = record.timestamp.replace(minute=0, second=0, microsecond=0)
        if start.tzinfo is None:
            return start.replace(tzinfo=dt_util.get_default_time_zone())
        return dt_util.as_local(start)

    # ------------------------------------------------------------------
    # Recorder and naming helpers
    # ------------------------------------------------------------------

    async def __get_last_statistic(self, statistic_id: str) -> _LastStatistic | None:
        rows = await get_instance(self.__hass).async_add_executor_job(
            get_last_statistics, self.__hass, 1, statistic_id, False, {"sum"}
        )
        if not rows.get(statistic_id):
            return None
        row = rows[statistic_id][0]
        return _LastStatistic(start=float(row["start"]), sum=float(row.get("sum") or 0.0))

    @staticmethod
    def __day_of(statistic: _LastStatistic) -> date:
        return dt_util.as_local(dt_util.utc_from_timestamp(statistic.start)).date()

    def __get_statistic_id(self, *, stat_suffix: str, device_id: int | None = None) -> str:
        """Build a readable and stable Recorder statistic ID."""
        normalized_suffix = stat_suffix.replace("-", "_")
        if device_id is None:
            return f"{DOMAIN}:{self.__site_id}_{normalized_suffix}"
        return f"{DOMAIN}:{self.__site_id}_{device_id}_{normalized_suffix}"

    def __get_statistic_name(self, *, stat_suffix: str, translations: dict[str, str], device_id: int | None) -> str:
        """Build the display name stored with an external statistic: device name + translated label."""
        # Energy series have their own label: the entity names mention a delay that statistics do not have
        label_key = stat_suffix.replace("system_energy_daily", "statistic_energy").replace(
            "device_energy_daily", "statistic_energy"
        )
        label = translations.get(f"component.{DOMAIN}.entity.sensor.{label_key}.name")
        if label is None:
            label = stat_suffix.removeprefix("system_").removeprefix("device_").replace("_", " ")

        device = self.__device_registry.async_get_device_by_identifier(
            identifier=(DOMAIN, f"{self.__site_id}_{device_id or 'system'}"),
            config_entry_id=self.__entry_id,
        )
        device_name = "Voltalis"
        if device is not None:
            device_name = device.name_by_user or device.name or device_name
        return f"{device_name} {label}".capitalize()

    async def __async_show_import_notification(self) -> None:
        # Home Assistant has no translation category for notifications: their texts are in "exceptions"
        translations = await async_get_translations(
            self.__hass, self.__hass.config.language, "exceptions", integrations=[DOMAIN]
        )
        persistent_notification.async_create(
            self.__hass,
            translations.get(
                f"component.{DOMAIN}.exceptions.statistics_backfill.message",
                "Voltalis is retrieving historical statistics in the background, for up to one year. "
                "This notification will be removed when synchronization is complete.",
            ),
            title=translations.get(
                f"component.{DOMAIN}.exceptions.statistics_backfill_title.message",
                "Voltalis statistics synchronization",
            ),
            notification_id=self.__notification_id,
        )
