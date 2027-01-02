import asyncio
from collections.abc import Coroutine
from typing import Any

from homeassistant.core import HomeAssistant


async def async_run_to_completion[T](hass: HomeAssistant, action: Coroutine[Any, Any, T]) -> T:
    """
    Run an action until its end, even if its caller is cancelled: an automation that restarts cancels its running
    action, although Voltalis may already have applied it.
    """

    task = hass.async_create_task(action)
    # Read the error of an action whose caller is gone, else asyncio logs it as never retrieved
    task.add_done_callback(lambda done: done.cancelled() or done.exception())
    # Unlike asyncio.shield, asyncio.wait does not log this error either
    await asyncio.wait({task})
    return task.result()
