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
    VoltalisValidationException,
)

TData = TypeVar("TData")


class BaseVoltalisCoordinator(DataUpdateCoordinator[TData]):
    """Base class for Voltalis coordinators with shared error handling & recovery logging."""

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
        self._was_unavailable = False  # Track previous availability state for one-shot logging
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

        self._was_unavailable = True
        # Each kind of error is logged once per outage: another one can hide behind the first
        if type(err) in self.__logged_errors:
            return UpdateFailed(
                "Voltalis API unavailable", translation_domain=DOMAIN, translation_key="api_unavailable"
            )
        self.__logged_errors.add(type(err))

        if self._voltalis_module.entry.state is ConfigEntryState.SETUP_IN_PROGRESS and isinstance(
            err, VoltalisException
        ):
            # Not logged here: each retry of the setup has new coordinators, and Home Assistant logs the reason once
            return UpdateFailed(
                f"Voltalis error: {err}",
                translation_domain=DOMAIN,
                translation_key="update_failed",
                translation_placeholders={"error": str(err)},
            )

        if isinstance(err, VoltalisAuthenticationException):
            self.logger.error("Voltalis authentication failed: %s", err)
            return UpdateFailed(
                "Authentication failed", translation_domain=DOMAIN, translation_key="invalid_credentials"
            )

        if isinstance(err, VoltalisConnectionException):
            # The Voltalis API cannot be reached: logged at info level (quality scale rule log-when-unavailable)
            self.logger.info("Voltalis connection error: %s", err)
            return UpdateFailedUnreachable(
                "Voltalis connection error", translation_domain=DOMAIN, translation_key="cannot_connect"
            )

        if isinstance(err, VoltalisValidationException):
            self.logger.error("Voltalis data validation error: %s", err)
            return UpdateFailed(
                "Voltalis data validation error", translation_domain=DOMAIN, translation_key="invalid_answer"
            )

        if isinstance(err, VoltalisException):
            self.logger.error("Voltalis API error: %s", err)
            return UpdateFailed(
                "Voltalis API error",
                translation_domain=DOMAIN,
                translation_key="update_failed",
                translation_placeholders={"error": str(err)},
            )

        self.logger.exception("Unexpected error while updating Voltalis data")
        return UpdateFailed(
            f"Unexpected error: {err}",
            translation_domain=DOMAIN,
            translation_key="update_failed",
            translation_placeholders={"error": str(err)},
        )

    @abstractmethod
    async def _get_data(self) -> TData:
        """Fetch updated data from the Voltalis API."""
        raise NotImplementedError()

    async def _async_update_data(self) -> TData:
        """Fetch updated data from the Voltalis API."""

        try:
            result = await self._get_data()

            if self._was_unavailable:
                self.logger.info("Voltalis API back online for %s", self.name)
                self._was_unavailable = False
                self.__logged_errors.clear()

            return result
        except Exception as err:
            error = self._handle_update_error(err)
            # Without data, the entry is not set up yet: Home Assistant has its own delays to retry the setup
            if self.__retry_interval is not None and self.data is not None:
                error.retry_after = self.__retry_interval.total_seconds()
            raise error from err
