from datetime import UTC, datetime

from custom_components.voltalis.lib.domain.load_shedding.stop_modulation_rules import (
    STOP_MODULATION_COOLDOWN,
    STOP_MODULATION_RETRY_DELAY,
)
from custom_components.voltalis.lib.domain.shared.exceptions import (
    VoltalisException,
    VoltalisStopModulationCooldownException,
    VoltalisStopModulationException,
)
from custom_components.voltalis.lib.domain.shared.providers.date_provider import DateProvider
from custom_components.voltalis.lib.domain.shared.providers.voltalis_provider import VoltalisProvider


class StopModulationHandler:
    """Handler to stop the load shedding, at most once per cooldown."""

    def __init__(
        self,
        *,
        date_provider: DateProvider,
        voltalis_provider: VoltalisProvider,
    ):
        self.__date_provider = date_provider
        self.__voltalis_provider = voltalis_provider

    async def handle(self, *, available_at: datetime | None) -> datetime:
        """
        Stop the load shedding and return the date from which it can be stopped again.
        available_at is the date returned (or raised) by the previous call, None if there was none.
        """

        if available_at is not None and self.__date_provider.get_now(UTC) < available_at:
            raise VoltalisStopModulationCooldownException(
                "The load shedding cannot be stopped again yet", available_at=available_at
            )

        try:
            await self.__voltalis_provider.stop_modulation()
        except VoltalisException as err:
            raise VoltalisStopModulationException(
                "The load shedding could not be stopped",
                available_at=self.__date_provider.get_now(UTC) + STOP_MODULATION_RETRY_DELAY,
            ) from err

        return self.__date_provider.get_now(UTC) + STOP_MODULATION_COOLDOWN
