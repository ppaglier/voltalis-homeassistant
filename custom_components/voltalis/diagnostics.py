"""Diagnostics of the Voltalis integration, downloaded by the user to report an issue."""

from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.core import HomeAssistant

from custom_components.voltalis.apps.home_assistant.coordinators.base import BaseVoltalisCoordinator
from custom_components.voltalis.apps.home_assistant.entities.config_entry_data import VoltalisConfigEntry
from custom_components.voltalis.const import CONF_SITE_ID
from custom_components.voltalis.lib.domain.shared.exceptions import VoltalisException

# The file is often shared publicly. The title and the unique ID of the entry hold the username: never add them
TO_REDACT = {"username", "password", CONF_SITE_ID, "name", "subscriber_id", "company_name"}


async def async_get_config_entry_diagnostics(hass: HomeAssistant, entry: VoltalisConfigEntry) -> dict[str, Any]:
    """Return the diagnostics of a config entry."""

    diagnostics: dict[str, Any] = {
        "entry": {
            "state": entry.state.value,
            "data": dict(entry.data),
            "options": dict(entry.options),
        },
    }

    # Missing when the setup failed before the login, or when the entry is not loaded
    runtime_data = getattr(entry, "runtime_data", None)
    if runtime_data is not None:
        diagnostics["has_several_sites"] = runtime_data.has_several_sites
        diagnostics["coordinators"] = {
            coordinator.name: _get_coordinator_diagnostics(coordinator)
            for coordinator in runtime_data.voltalis_home_assistant_module.coordinators
        }

    return async_redact_data(diagnostics, TO_REDACT)


def _get_coordinator_diagnostics(coordinator: BaseVoltalisCoordinator[dict[int, Any]]) -> dict[str, Any]:
    return {
        "last_update_success": coordinator.last_update_success,
        "last_error": _get_error(coordinator.last_exception),
        "data": {str(key): value.model_dump(mode="json") for key, value in (coordinator.data or {}).items()},
    }


def _get_error(error: BaseException | None) -> str | None:
    """Describe the cause of a failed update. Only the messages of the library are known to hold no personal data."""

    if error is None:
        return None
    cause = error.__cause__ or error
    return f"{type(cause).__name__}: {cause}" if isinstance(cause, VoltalisException) else type(cause).__name__
