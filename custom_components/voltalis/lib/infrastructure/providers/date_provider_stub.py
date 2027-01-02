from datetime import datetime, tzinfo

from custom_components.voltalis.lib.domain.shared.providers.date_provider import DateProvider


class DateProviderStub(DateProvider):
    """Stub date provider."""

    DEFAULT_NOW = datetime.now().replace(microsecond=0)

    now: datetime = DEFAULT_NOW
    time_zone: tzinfo | None = None  # None: the time zone of the system

    def get_now(self, tz: tzinfo | None = None) -> datetime:
        """Get the current date and time."""
        if tz is None:
            return self.now
        now = self.now if self.now.tzinfo else self.now.replace(tzinfo=self.time_zone)
        return now.astimezone(tz)

    def to_local(self, moment: datetime) -> datetime:
        """Convert an aware date and time to the naive local time."""
        return moment.astimezone(self.time_zone).replace(tzinfo=None)
