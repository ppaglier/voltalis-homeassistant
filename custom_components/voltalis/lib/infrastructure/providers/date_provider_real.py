from collections.abc import Callable
from datetime import datetime, tzinfo

from custom_components.voltalis.lib.domain.shared.providers.date_provider import DateProvider


class DateProviderReal(DateProvider):
    """Real date provider."""

    def __init__(self, *, get_time_zone: Callable[[], tzinfo]) -> None:
        # Read at every call: the time zone can change while the provider is used
        self.__get_time_zone = get_time_zone

    def get_now(self, tz: tzinfo | None = None) -> datetime:
        """Get the current date and time."""
        if tz is not None:
            return datetime.now(tz).replace(microsecond=0)
        return datetime.now(self.__get_time_zone()).replace(tzinfo=None, microsecond=0)

    def to_local(self, moment: datetime) -> datetime:
        """Convert an aware date and time to the naive local time."""
        return moment.astimezone(self.__get_time_zone()).replace(tzinfo=None)
