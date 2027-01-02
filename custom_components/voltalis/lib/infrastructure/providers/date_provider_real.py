from datetime import datetime, tzinfo

from custom_components.voltalis.lib.domain.shared.providers.date_provider import DateProvider


class DateProviderReal(DateProvider):
    """Real date provider."""

    def __init__(self, *, time_zone: tzinfo) -> None:
        self.__time_zone = time_zone

    def get_now(self, tz: tzinfo | None = None) -> datetime:
        """Get the current date and time."""
        if tz is not None:
            return datetime.now(tz).replace(microsecond=0)
        return datetime.now(self.__time_zone).replace(tzinfo=None, microsecond=0)
