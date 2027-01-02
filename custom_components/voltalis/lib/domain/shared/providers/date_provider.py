from abc import ABC, abstractmethod
from datetime import datetime, tzinfo


class DateProvider(ABC):
    """Interface for date provider."""

    @abstractmethod
    def get_now(self, tz: tzinfo | None = None) -> datetime:
        """Get the current date and time: in the given time zone, or as a naive local time without one."""
        ...

    @abstractmethod
    def to_local(self, moment: datetime) -> datetime:
        """Convert an aware date and time to the naive local time."""
        ...
