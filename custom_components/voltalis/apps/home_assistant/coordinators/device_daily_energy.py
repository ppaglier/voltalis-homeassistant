from datetime import UTC, datetime, timedelta
from typing import Callable

from homeassistant.core import callback
from homeassistant.helpers.event import async_track_time_change

from custom_components.voltalis.apps.home_assistant.coordinators.base import BaseVoltalisCoordinator
from custom_components.voltalis.apps.home_assistant.entities.config_entry_data import VoltalisConfigEntry
from custom_components.voltalis.lib.domain.devices_management.energy.device_energy import DeviceEnergy


class VoltalisDeviceEnergyDailyCoordinator(BaseVoltalisCoordinator[dict[int, DeviceEnergy]]):
    """Coordinator to manage the daily energy of devices."""

    # Minutes offset after the hour to launch the update (e.g., 5 = HH:05)
    MINUTE_OFFSET = 5

    def __init__(
        self,
        *,
        entry: VoltalisConfigEntry,
    ) -> None:
        # No automatic update_interval - updates only triggered by time tracker
        super().__init__(
            "Voltalis Device Daily Energy Coordinator",
            entry=entry,
        )

        self.__stop_time_tracking: Callable[[], None] | None = None

    def start_time_tracking(self) -> None:
        """Start tracking time to trigger updates at specific minutes."""
        if self.__stop_time_tracking:
            return
        # Schedule updates every hour at MINUTE_OFFSET minutes (e.g., HH:05)
        self.__stop_time_tracking = async_track_time_change(
            self.hass,
            self.__scheduled_update,
            minute=VoltalisDeviceEnergyDailyCoordinator.MINUTE_OFFSET,
            second=0,
        )

    def stop_time_tracking(self) -> None:
        """Stop the time tracking."""
        if not self.__stop_time_tracking:
            return

        self.__stop_time_tracking()
        self.__stop_time_tracking = None

    @callback
    def __scheduled_update(self, scheduled_at: datetime) -> None:
        """Triggered by time tracker at the scheduled time."""
        # Request a refresh (will call _async_update_data)
        self.hass.async_create_task(self.async_request_refresh())

    async def _get_data(self) -> dict[int, DeviceEnergy]:
        """Fetch updated data from the Voltalis API."""

        # In UTC, so that the hour is not read too early when the clocks change
        date_provider = self._voltalis_module.date_provider
        target_time = date_provider.to_local(date_provider.get_now(UTC) - timedelta(hours=1))
        data = await self._voltalis_module.get_devices_daily_energy_handler.handle(
            target_date=target_time.date(),
            target_time=target_time.time(),
        )
        return data
