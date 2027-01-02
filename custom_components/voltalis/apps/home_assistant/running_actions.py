import asyncio
from collections.abc import Coroutine
from typing import Any

from homeassistant.core import HomeAssistant


class RunningActions:
    """
    Run actions until their end, even if their caller is cancelled: an automation that restarts cancels its running
    action, although Voltalis may already have applied it. The unload waits for them, so that their result is stored.
    """

    def __init__(self, hass: HomeAssistant) -> None:
        self._hass = hass
        self._tasks: set[asyncio.Task[Any]] = set()

    async def async_run[T](self, action: Coroutine[Any, Any, T]) -> T:
        """Run an action until its end. Its result or its error goes to the caller, if it is still there."""

        task = self._hass.async_create_task(action)
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)
        # Read the error of an action whose caller is gone, else asyncio logs it as never retrieved
        task.add_done_callback(lambda done: done.cancelled() or done.exception())
        # Unlike asyncio.shield, asyncio.wait does not log this error either
        await asyncio.wait({task})
        return task.result()

    async def async_wait(self) -> None:
        """Wait for the end of the running actions."""

        if self._tasks:
            await asyncio.wait(set(self._tasks))
