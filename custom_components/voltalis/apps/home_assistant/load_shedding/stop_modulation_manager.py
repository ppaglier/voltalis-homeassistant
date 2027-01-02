import asyncio
from collections.abc import Callable
from datetime import datetime
from typing import TypedDict

from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from custom_components.voltalis.apps.home_assistant.run_to_completion import async_run_to_completion
from custom_components.voltalis.const import DOMAIN
from custom_components.voltalis.lib.application.load_shedding.handlers.stop_modulation_handler import (
    StopModulationHandler,
)
from custom_components.voltalis.lib.domain.shared.exceptions import (
    VoltalisStopModulationCooldownException,
    VoltalisStopModulationException,
)


class StopModulationStorage(TypedDict):
    """Content of the storage file."""

    available_at: str | None


class StopModulationManager:
    """
    Stop the load shedding of a site, and keep the date from which it can be stopped again.
    The date is shared by the button and the sensor. It is stored by site and written at once, so neither a restart nor
    a reload nor removing and adding the entry again gives an extra stop.
    """

    STORAGE_VERSION = 1

    def __init__(self, *, hass: HomeAssistant, site_id: str, handler: StopModulationHandler) -> None:
        self._hass = hass
        self._handler = handler
        self._store: Store[StopModulationStorage] = Store(
            hass, self.STORAGE_VERSION, f"{DOMAIN}.{site_id}.stop_modulation"
        )
        self._lock = asyncio.Lock()
        self._listeners: list[CALLBACK_TYPE] = []
        self.available_at: datetime | None = None

    async def async_load(self) -> None:
        """Load the stored date. Must be called before the entities are created."""

        stored = await self._store.async_load()
        if stored and stored["available_at"]:
            self.available_at = dt_util.parse_datetime(stored["available_at"])

    async def async_stop_modulation(self) -> None:
        """Stop the load shedding. Raise VoltalisStopModulationException if it is too early, or if it failed."""

        # The date of a request that was sent must be stored, whatever happens to the caller
        await async_run_to_completion(self._hass, self._async_stop_modulation())

    async def _async_stop_modulation(self) -> None:
        # Two presses at the same time must not both pass the cooldown check
        async with self._lock:
            try:
                available_at = await self._handler.handle(available_at=self.available_at)
            except VoltalisStopModulationCooldownException:
                raise
            except VoltalisStopModulationException as err:
                await self._async_set_available_at(err.available_at)
                raise
            await self._async_set_available_at(available_at)

    async def async_wait_for_running_stop(self) -> None:
        """Wait until a running stop has stored its date. Without it, a reload would allow another stop at once."""

        async with self._lock:
            pass

    @callback
    def async_add_listener(self, listener: CALLBACK_TYPE) -> Callable[[], None]:
        """Call the listener each time the date changes. Return a function that removes it."""

        self._listeners.append(listener)
        return lambda: self._listeners.remove(listener)

    async def _async_set_available_at(self, available_at: datetime) -> None:
        self.available_at = available_at
        for listener in self._listeners:
            listener()
        await self._store.async_save({"available_at": available_at.isoformat()})
