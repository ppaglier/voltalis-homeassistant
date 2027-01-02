import logging
from abc import abstractmethod
from datetime import timedelta
from typing import TypeVar

from homeassistant.config_entries import ConfigEntryState
from homeassistant.helpers.update_coordinator import (
    DataUpdateCoordinator,
    UpdateFailed,
    UpdateFailedUnreachable,
)

from custom_components.voltalis.apps.home_assistant.entities.config_entry_data import VoltalisConfigEntry
from custom_components.voltalis.const import DOMAIN
from custom_components.voltalis.lib.domain.shared.exceptions import (
    VoltalisAuthenticationException,
    VoltalisConnectionException,
    VoltalisException,
)

TData = TypeVar("TData")


class BaseVoltalisCoordinator(DataUpdateCoordinator[TData]):
    """Base class for Voltalis coordinators with shared error handling."""

    def __init__(
        self,
        name: str,
        *,
        entry: VoltalisConfigEntry,
        update_interval: timedelta | None = None,
        retry_interval: timedelta | None = None,
    ) -> None:
        """
        Initialize the coordinator.
        retry_interval replaces update_interval after a failure, for a long interval.
        """

        voltalis_module = entry.runtime_data.voltalis_home_assistant_module
        super().__init__(
            hass=voltalis_module.hass,
            logger=voltalis_module.logger,
            name=name,
            update_interval=update_interval,
        )
        self._voltalis_module = voltalis_module
        self.__retry_interval = retry_interval
        self.__logged_errors: set[type[Exception]] = set()  # Kinds of errors already logged during this outage

    def __can_start_reauth(self) -> bool:
        """
        Tell whether the credentials that were refused are still in use.
        A login can be refused during the unload, or even once the entry is loaded again with new credentials:
        the reauth flow would then reload the entry for nothing.
        """

        return not self._shutdown_requested and self._voltalis_module.entry.state in (
            ConfigEntryState.SETUP_IN_PROGRESS,
            ConfigEntryState.LOADED,
        )

    def _handle_update_error(self, err: Exception) -> UpdateFailed:
        if isinstance(err, VoltalisAuthenticationException) and self.__can_start_reauth():
            # Also during an outage that started with another error. Home Assistant keeps a single flow, even if every
            # coordinator gets the error
            self._voltalis_module.entry.async_start_reauth(self.hass)

        # Each kind of error is logged once per outage: another one can hide behind the first
        is_logged = type(err) in self.__logged_errors
        self.__logged_errors.add(type(err))

        if isinstance(err, VoltalisAuthenticationException):
            error = UpdateFailed(
                f"Authentication failed: {err}", translation_domain=DOMAIN, translation_key="invalid_credentials"
            )
        else:
            # The Voltalis API cannot be reached: Home Assistant logs it at info level. Only the first time of an
            # outage: the energy and live power coordinators then try again sooner, once
            is_new_outage = isinstance(err, VoltalisConnectionException) and not is_logged
            error_type = UpdateFailedUnreachable if is_new_outage else UpdateFailed
            error = error_type(
                f"Voltalis error: {err}",
                translation_domain=DOMAIN,
                translation_key="update_failed",
                translation_placeholders={"error": str(err)},
            )

        if is_logged:
            return error
        if not isinstance(err, VoltalisException):
            self.logger.exception("Unexpected error while updating Voltalis data")
        elif not self.last_update_success:
            # Home Assistant logs the first error of an outage and its end, but not the other errors
            level = logging.INFO if isinstance(err, VoltalisConnectionException) else logging.ERROR
            self.logger.log(level, "Error fetching %s data: %s", self.name, error)
        return error

    @abstractmethod
    async def _get_data(self) -> TData:
        """Fetch updated data from the Voltalis API."""
        raise NotImplementedError()

    async def _async_update_data(self) -> TData:
        """Fetch updated data from the Voltalis API."""

        try:
            result = await self._get_data()

            self.__logged_errors.clear()
            return result
        except Exception as err:
            error = self._handle_update_error(err)
            # Without data, the entry is not set up yet: Home Assistant has its own delays to retry the setup
            if self.__retry_interval is not None and self.data is not None:
                error.retry_after = self.__retry_interval.total_seconds()
            raise error from err
