"""Integration tests of the energy statistics publisher, against a real Recorder."""

import logging
from collections.abc import Callable, Generator
from datetime import date, datetime, timedelta
from functools import partial
from typing import Any, cast
from unittest.mock import AsyncMock

import pytest
from homeassistant.components.recorder import Recorder
from homeassistant.components.recorder.statistics import get_metadata, statistics_during_period
from homeassistant.core import HomeAssistant
from homeassistant.helpers.recorder import get_instance
from homeassistant.util import dt as dt_util
from pytest_homeassistant.components.recorder.common import async_wait_recording_done

from custom_components.voltalis.apps.home_assistant.coordinators.base import BaseVoltalisCoordinator
from custom_components.voltalis.apps.home_assistant.stats_publishers.energy_statistics import (
    VoltalisEnergyStatisticsPublisher,
)
from custom_components.voltalis.lib.application.devices_management.handlers.devices.get_devices_daily_energy_handler import (  # noqa: E501
    GetDevicesDailyEnergyHandler,
)
from custom_components.voltalis.lib.domain.devices_management.energy.device_energy import DeviceEnergy, EnergyRecord
from custom_components.voltalis.lib.domain.energy_contracts.energy_contract import EnergyContract
from custom_components.voltalis.lib.domain.energy_contracts.energy_contract_builder import EnergyContractBuilder
from custom_components.voltalis.lib.domain.energy_contracts.energy_contract_enum import EnergyContractTypeEnum
from custom_components.voltalis.lib.domain.shared.exceptions import (
    VoltalisAuthenticationException,
    VoltalisConnectionException,
)
from custom_components.voltalis.lib.infrastructure.providers.date_provider_stub import DateProviderStub
from custom_components.voltalis.lib.infrastructure.providers.voltalis_provider_stub import VoltalisProviderStub

SITE_ID = "site"
SYSTEM_ENERGY = "voltalis:site_system_energy_daily"
SYSTEM_COST = "voltalis:site_system_energy_cost"
DEVICE_1_ENERGY = "voltalis:site_1_device_energy_daily"
TODAY = date(2024, 1, 10)


class FakeCoordinator:
    """The part of a coordinator the publisher uses: its data and its listeners."""

    def __init__(self, data: Any) -> None:
        self.data = data
        self.listeners: list[Callable[[], None]] = []

    def async_add_listener(self, listener: Callable[[], None]) -> Callable[[], None]:
        self.listeners.append(listener)
        return lambda: self.listeners.remove(listener)


class PublisherFixture:
    """Publisher wired to a provider stub, a fake energy coordinator and a fake contract coordinator."""

    def __init__(self, hass: HomeAssistant, contract_type: EnergyContractTypeEnum) -> None:
        self.hass = hass
        self.provider = VoltalisProviderStub()
        self.date_provider = DateProviderStub()
        self.date_provider.now = datetime.combine(TODAY, datetime.min.time()).replace(hour=12)
        self.energy_coordinator = FakeCoordinator({})
        contract: EnergyContract = EnergyContractBuilder().with_type(contract_type).build()
        self.contract_coordinator = FakeCoordinator({contract.id: contract})
        self.publisher = VoltalisEnergyStatisticsPublisher(
            hass=hass,
            entry_id="entry",
            site_id=SITE_ID,
            logger=logging.getLogger(__name__),
            date_provider=self.date_provider,
            energy_coordinator=cast(BaseVoltalisCoordinator[dict[int, DeviceEnergy]], self.energy_coordinator),
            energy_contract_coordinator=cast(
                BaseVoltalisCoordinator[dict[int, EnergyContract]], self.contract_coordinator
            ),
            daily_energy_handler=GetDevicesDailyEnergyHandler(voltalis_provider=self.provider),
        )

    def given_api_records(self, records: dict[int, list[EnergyRecord]]) -> None:
        self.provider.set_devices_energy(records)

    def given_today_records(self, records: dict[int, list[EnergyRecord]]) -> None:
        self.energy_coordinator.data = {
            device_id: DeviceEnergy(daily_energy_records=device_records)
            for device_id, device_records in records.items()
        }

    async def get_statistics(self, statistic_id: str) -> list[tuple[datetime, float, float]]:
        """Stored (local start, state, sum) rows of a statistic."""
        await async_wait_recording_done(self.hass)
        rows = await get_instance(self.hass).async_add_executor_job(
            statistics_during_period,
            self.hass,
            dt_util.utc_from_timestamp(0),
            None,
            {statistic_id},
            "hour",
            None,
            {"state", "sum"},
        )
        return [
            (
                dt_util.as_local(dt_util.utc_from_timestamp(row["start"])).replace(tzinfo=None),
                cast(float, row["state"]),
                cast(float, row["sum"]),
            )
            for row in rows.get(statistic_id, [])
        ]


def record(
    day: date, hour: int, total: float, peak: float | None = None, off_peak: float | None = None
) -> EnergyRecord:
    return EnergyRecord(
        timestamp=datetime.combine(day, datetime.min.time()).replace(hour=hour, minute=15),
        total=total,
        peak=peak,
        off_peak=off_peak,
    )


def hour(day: date, hour: int) -> datetime:
    return datetime.combine(day, datetime.min.time()).replace(hour=hour)


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(
    recorder_mock: Recorder, enable_custom_integrations: Any
) -> Generator[None, None, None]:
    """Override of the root fixture: the Recorder must start before hass, which enable_custom_integrations uses."""
    yield


@pytest.fixture
async def fixture(recorder_mock: Recorder, hass: HomeAssistant) -> PublisherFixture:
    return PublisherFixture(hass, EnergyContractTypeEnum.BASE)


@pytest.mark.integration
async def test_first_update_imports_history_then_today(fixture: PublisherFixture) -> None:
    yesterday = TODAY - timedelta(days=1)
    fixture.publisher.HISTORY_DAYS = 2
    fixture.given_api_records({1: [record(TODAY - timedelta(days=3), 8, 100.0), record(yesterday, 8, 10.0)]})
    fixture.given_today_records({1: [record(TODAY, 8, 20.0), record(TODAY, 9, 5.0)]})

    await fixture.publisher.async_update()

    # The day before the history window is not imported
    assert await fixture.get_statistics(SYSTEM_ENERGY) == [
        (hour(yesterday, 8), 10.0, 10.0),
        (hour(TODAY, 8), 20.0, 30.0),
        (hour(TODAY, 9), 5.0, 35.0),
    ]
    assert await fixture.get_statistics(DEVICE_1_ENERGY) == await fixture.get_statistics(SYSTEM_ENERGY)
    # Base contract at 0.2 EUR/kWh
    assert [round(row[2], 6) for row in await fixture.get_statistics(SYSTEM_COST)] == [0.002, 0.006, 0.007]


@pytest.mark.integration
async def test_first_update_shows_a_notification_while_importing(
    fixture: PublisherFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    notifications: list[str] = []
    module = "custom_components.voltalis.apps.home_assistant.stats_publishers.energy_statistics.persistent_notification"
    monkeypatch.setattr(f"{module}.async_create", lambda *args, **kwargs: notifications.append("added"))
    monkeypatch.setattr(f"{module}.async_dismiss", lambda *args, **kwargs: notifications.append("removed"))
    fixture.publisher.HISTORY_DAYS = 1
    fixture.given_today_records({1: [record(TODAY, 8, 20.0)]})

    await fixture.publisher.async_update()
    await fixture.hass.async_block_till_done()

    assert notifications == ["added", "removed"]

    # Later updates find the statistics: no notification
    notifications.clear()
    await fixture.publisher.async_update()
    await fixture.hass.async_block_till_done()
    assert notifications == []


@pytest.mark.integration
async def test_the_import_notification_is_translated(
    fixture: PublisherFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    created: list[tuple[str, str | None]] = []
    module = "custom_components.voltalis.apps.home_assistant.stats_publishers.energy_statistics.persistent_notification"
    monkeypatch.setattr(
        f"{module}.async_create", lambda hass, message, title=None, **kwargs: created.append((message, title))
    )
    fixture.hass.config.language = "fr"
    fixture.publisher.HISTORY_DAYS = 1
    fixture.given_today_records({1: [record(TODAY, 8, 20.0)]})

    await fixture.publisher.async_update()
    await fixture.hass.async_block_till_done()

    assert len(created) == 1
    message, title = created[0]
    assert title == "Synchronisation des statistiques Voltalis"
    assert message.startswith("Voltalis récupère les statistiques historiques en arrière-plan")


@pytest.mark.integration
async def test_next_update_appends_new_hours_and_ignores_corrections(fixture: PublisherFixture) -> None:
    fixture.publisher.HISTORY_DAYS = 0
    fixture.given_today_records({1: [record(TODAY, 8, 20.0)]})
    await fixture.publisher.async_update()

    # 08:00 corrected by Voltalis, 09:00 is new
    fixture.given_today_records({1: [record(TODAY, 8, 999.0), record(TODAY, 9, 5.0)]})
    await fixture.publisher.async_update()

    assert await fixture.get_statistics(SYSTEM_ENERGY) == [
        (hour(TODAY, 8), 20.0, 20.0),
        (hour(TODAY, 9), 5.0, 25.0),
    ]


@pytest.mark.integration
async def test_update_catches_up_the_days_missed_while_home_assistant_was_stopped(fixture: PublisherFixture) -> None:
    two_days_ago = TODAY - timedelta(days=2)
    yesterday = TODAY - timedelta(days=1)
    fixture.publisher.HISTORY_DAYS = 0

    # Last update, two days ago at 10:05
    fixture.date_provider.now = hour(two_days_ago, 10)
    fixture.given_today_records({1: [record(two_days_ago, 8, 1.0)]})
    await fixture.publisher.async_update()

    # Home Assistant comes back today
    fixture.date_provider.now = hour(TODAY, 10)
    fixture.given_api_records(
        {1: [record(two_days_ago, 8, 1.0), record(two_days_ago, 23, 2.0), record(yesterday, 12, 3.0)]}
    )
    fixture.given_today_records({1: [record(TODAY, 8, 4.0)]})
    await fixture.publisher.async_update()

    assert await fixture.get_statistics(SYSTEM_ENERGY) == [
        (hour(two_days_ago, 8), 1.0, 1.0),
        (hour(two_days_ago, 23), 2.0, 3.0),
        (hour(yesterday, 12), 3.0, 6.0),
        (hour(TODAY, 8), 4.0, 10.0),
    ]


@pytest.mark.integration
async def test_history_is_written_in_batches(fixture: PublisherFixture) -> None:
    fixture.publisher.HISTORY_DAYS = 5
    fixture.publisher.DAYS_PER_BATCH = 2
    fixture.given_api_records({1: [record(TODAY - timedelta(days=days_ago), 8, 1.0) for days_ago in range(1, 6)]})

    await fixture.publisher.async_update()

    assert [row[2] for row in await fixture.get_statistics(SYSTEM_ENERGY)] == [1.0, 2.0, 3.0, 4.0, 5.0]


@pytest.mark.integration
async def test_records_of_one_hour_are_summed(fixture: PublisherFixture) -> None:
    fixture.publisher.HISTORY_DAYS = 0
    fixture.given_today_records(
        {
            1: [record(TODAY, 8, 1.0), EnergyRecord(timestamp=hour(TODAY, 8).replace(minute=45), total=2.0)],
            2: [record(TODAY, 8, 4.0)],
        }
    )

    await fixture.publisher.async_update()

    assert await fixture.get_statistics(SYSTEM_ENERGY) == [(hour(TODAY, 8), 7.0, 7.0)]
    assert await fixture.get_statistics(DEVICE_1_ENERGY) == [(hour(TODAY, 8), 3.0, 3.0)]


@pytest.mark.integration
async def test_peak_off_peak_contract_publishes_one_series_per_tariff(
    recorder_mock: Recorder, hass: HomeAssistant
) -> None:
    fixture = PublisherFixture(hass, EnergyContractTypeEnum.PEAK_OFF_PEAK)
    fixture.publisher.HISTORY_DAYS = 0
    fixture.given_today_records({1: [record(TODAY, 8, 30.0, peak=10.0, off_peak=20.0)]})

    await fixture.publisher.async_update()

    assert await fixture.get_statistics(SYSTEM_ENERGY) == [(hour(TODAY, 8), 30.0, 30.0)]
    assert await fixture.get_statistics(f"{SYSTEM_ENERGY}_peak") == [(hour(TODAY, 8), 10.0, 10.0)]
    assert await fixture.get_statistics(f"{SYSTEM_ENERGY}_off_peak") == [(hour(TODAY, 8), 20.0, 20.0)]
    assert await fixture.get_statistics(f"{DEVICE_1_ENERGY}_off_peak") == [(hour(TODAY, 8), 20.0, 20.0)]
    # 10 Wh at 0.3 EUR/kWh + 20 Wh at 0.1 EUR/kWh
    assert [round(row[1], 6) for row in await fixture.get_statistics(SYSTEM_COST)] == [0.005]
    assert [round(row[1], 6) for row in await fixture.get_statistics(f"{SYSTEM_COST}_peak")] == [0.003]
    assert [round(row[1], 6) for row in await fixture.get_statistics(f"{SYSTEM_COST}_off_peak")] == [0.002]


@pytest.mark.integration
async def test_start_updates_now_and_after_each_coordinator_refresh(fixture: PublisherFixture) -> None:
    fixture.publisher.HISTORY_DAYS = 0
    fixture.given_today_records({1: [record(TODAY, 8, 20.0)]})

    fixture.publisher.start()
    await fixture.hass.async_block_till_done(wait_background_tasks=True)
    assert len(await fixture.get_statistics(SYSTEM_ENERGY)) == 1

    fixture.given_today_records({1: [record(TODAY, 8, 20.0), record(TODAY, 9, 5.0)]})
    for listener in fixture.energy_coordinator.listeners:
        listener()
    await fixture.hass.async_block_till_done(wait_background_tasks=True)
    assert len(await fixture.get_statistics(SYSTEM_ENERGY)) == 2

    await fixture.publisher.async_stop()
    assert fixture.energy_coordinator.listeners == []


@pytest.mark.integration
async def test_stop_cancels_a_running_update(fixture: PublisherFixture, monkeypatch: pytest.MonkeyPatch) -> None:
    started = False

    async def never_ending_update() -> None:
        nonlocal started
        started = True
        await fixture.hass.loop.create_future()

    monkeypatch.setattr(fixture.publisher, "async_update", never_ending_update)
    fixture.publisher.start()
    await fixture.hass.async_block_till_done(wait_background_tasks=False)
    # Let the background task start
    for _ in range(3):
        await fixture.hass.async_block_till_done(wait_background_tasks=False)

    # A refresh while an update runs does not start a second one
    for listener in fixture.energy_coordinator.listeners:
        listener()

    await fixture.publisher.async_stop()
    assert started


@pytest.mark.integration
async def test_failed_update_is_logged_and_does_not_raise(
    fixture: PublisherFixture, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    async def failing_get_devices_daily_energy(target_date: date) -> dict[int, list[EnergyRecord]]:
        raise RuntimeError("Voltalis is down")

    monkeypatch.setattr(fixture.provider, "get_devices_daily_energy", failing_get_devices_daily_energy)

    fixture.publisher.start()
    await fixture.hass.async_block_till_done(wait_background_tasks=True)

    assert "Voltalis energy statistics update failed" in caplog.text
    assert await fixture.get_statistics(SYSTEM_ENERGY) == []
    await fixture.publisher.async_stop()


@pytest.mark.integration
@pytest.mark.parametrize(
    "error,level",
    [(VoltalisConnectionException("down"), logging.INFO), (VoltalisAuthenticationException("no"), logging.ERROR)],
)
async def test_a_voltalis_error_is_not_an_unexpected_error(
    fixture: PublisherFixture,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    error: Exception,
    level: int,
) -> None:
    """Regression: an outage after midnight was logged as an error, with a stack trace."""

    monkeypatch.setattr(fixture.provider, "get_devices_daily_energy", AsyncMock(side_effect=error))
    caplog.set_level(logging.INFO)
    fixture.publisher.start()
    await fixture.hass.async_block_till_done(wait_background_tasks=True)
    await fixture.publisher.async_stop()
    records = [record for record in caplog.records if "statistics update failed" in record.getMessage()]
    assert [(record.levelno, record.exc_info) for record in records] == [(level, None)]


@pytest.mark.integration
async def test_a_site_without_any_record_imports_its_history_once(
    fixture: PublisherFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Regression: a new installation requested a whole year at every update."""

    fixture.publisher.HISTORY_DAYS = 10
    get_energy = AsyncMock(return_value={})
    monkeypatch.setattr(fixture.provider, "get_devices_daily_energy", get_energy)
    await fixture.publisher.async_update()
    assert get_energy.await_count == 10
    await fixture.publisher.async_update()
    assert get_energy.await_count == 11


@pytest.mark.integration
async def test_a_new_series_gets_the_history_without_duplicating_the_others(fixture: PublisherFixture) -> None:
    yesterday = TODAY - timedelta(days=1)
    fixture.publisher.HISTORY_DAYS = 2
    fixture.given_api_records({1: [record(yesterday, 8, 10.0)]})
    fixture.given_today_records({1: [record(TODAY, 8, 20.0)]})
    await fixture.publisher.async_update()

    # Device 2 appears: Voltalis has its history too
    fixture.given_api_records({1: [record(yesterday, 8, 10.0)], 2: [record(yesterday, 9, 7.0)]})
    fixture.given_today_records({1: [record(TODAY, 8, 20.0), record(TODAY, 9, 1.0)], 2: [record(TODAY, 9, 3.0)]})
    await fixture.publisher.async_update()

    assert await fixture.get_statistics("voltalis:site_2_device_energy_daily") == [
        (hour(yesterday, 9), 7.0, 7.0),
        (hour(TODAY, 9), 3.0, 10.0),
    ]
    # The existing series only got the new hour
    assert await fixture.get_statistics(DEVICE_1_ENERGY) == [
        (hour(yesterday, 8), 10.0, 10.0),
        (hour(TODAY, 8), 20.0, 30.0),
        (hour(TODAY, 9), 1.0, 31.0),
    ]


@pytest.mark.integration
async def test_statistic_names_use_the_statistic_labels(fixture: PublisherFixture) -> None:
    fixture.publisher.HISTORY_DAYS = 0
    fixture.given_today_records({1: [record(TODAY, 8, 20.0)]})

    await fixture.publisher.async_update()
    await async_wait_recording_done(fixture.hass)

    metadata = await get_instance(fixture.hass).async_add_executor_job(
        partial(get_metadata, fixture.hass, statistic_ids={SYSTEM_ENERGY, SYSTEM_COST})
    )
    # Not the entity name, which mentions the one-hour delay
    assert metadata[SYSTEM_ENERGY][1]["name"] == "Voltalis energy"
    assert metadata[SYSTEM_COST][1]["name"] == "Voltalis energy cost"


@pytest.mark.integration
async def test_last_hour_of_yesterday_waits_for_the_publish_delay(fixture: PublisherFixture) -> None:
    """Regression: at 00:05, yesterday's 23:00 was published 5 minutes after it ended, then never corrected."""
    yesterday = TODAY - timedelta(days=1)
    fixture.publisher.HISTORY_DAYS = 0

    # Last update, yesterday at 23:05
    fixture.date_provider.now = hour(yesterday, 23).replace(minute=5)
    fixture.given_today_records({1: [record(yesterday, 21, 1.0)]})
    await fixture.publisher.async_update()

    fixture.given_api_records({1: [record(yesterday, 21, 1.0), record(yesterday, 22, 2.0), record(yesterday, 23, 3.0)]})

    # 00:05: 23:00 ended 5 minutes ago
    fixture.date_provider.now = hour(TODAY, 0).replace(minute=5)
    fixture.given_today_records({})
    await fixture.publisher.async_update()
    assert [row[0] for row in await fixture.get_statistics(SYSTEM_ENERGY)] == [hour(yesterday, 21), hour(yesterday, 22)]

    # 01:05: 23:00 ended more than an hour ago
    fixture.date_provider.now = hour(TODAY, 1).replace(minute=5)
    await fixture.publisher.async_update()
    assert await fixture.get_statistics(SYSTEM_ENERGY) == [
        (hour(yesterday, 21), 1.0, 1.0),
        (hour(yesterday, 22), 2.0, 3.0),
        (hour(yesterday, 23), 3.0, 6.0),
    ]


@pytest.mark.integration
async def test_no_contract_fetches_nothing(fixture: PublisherFixture, monkeypatch: pytest.MonkeyPatch) -> None:
    """Regression: with no contract, every update imported a year of history for nothing."""
    calls: list[date] = []

    async def counting_get_devices_daily_energy(target_date: date) -> dict[int, list[EnergyRecord]]:
        calls.append(target_date)
        return {}

    monkeypatch.setattr(fixture.provider, "get_devices_daily_energy", counting_get_devices_daily_energy)
    fixture.contract_coordinator.data = {}
    fixture.given_today_records({1: [record(TODAY, 8, 1.0)]})

    await fixture.publisher.async_update()

    assert calls == []


@pytest.mark.integration
async def test_a_failed_history_import_runs_again(fixture: PublisherFixture, monkeypatch: pytest.MonkeyPatch) -> None:
    """Regression: a failed import marked the new series as imported, so it never got its history."""
    yesterday = TODAY - timedelta(days=1)
    fixture.publisher.HISTORY_DAYS = 2
    fixture.given_api_records({1: [record(yesterday, 8, 10.0)]})
    fixture.given_today_records({1: [record(TODAY, 8, 20.0)]})
    await fixture.publisher.async_update()

    # Device 2 appears while Voltalis is down
    fixture.given_today_records({1: [record(TODAY, 8, 20.0)], 2: [record(TODAY, 9, 3.0)]})
    working_get_devices_daily_energy = fixture.provider.get_devices_daily_energy

    async def failing_get_devices_daily_energy(target_date: date) -> dict[int, list[EnergyRecord]]:
        raise RuntimeError("Voltalis is down")

    monkeypatch.setattr(fixture.provider, "get_devices_daily_energy", failing_get_devices_daily_energy)
    with pytest.raises(RuntimeError):
        await fixture.publisher.async_update()

    # Voltalis is back
    monkeypatch.setattr(fixture.provider, "get_devices_daily_energy", working_get_devices_daily_energy)
    fixture.given_api_records({1: [record(yesterday, 8, 10.0)], 2: [record(yesterday, 9, 7.0)]})
    await fixture.publisher.async_update()

    assert await fixture.get_statistics("voltalis:site_2_device_energy_daily") == [
        (hour(yesterday, 9), 7.0, 7.0),
        (hour(TODAY, 9), 3.0, 10.0),
    ]
