import time
from collections.abc import Generator
from datetime import UTC, datetime, timedelta, timezone, tzinfo
from typing import TypeAlias

import pytest

from custom_components.voltalis.lib.infrastructure.providers.date_provider_real import DateProviderReal
from custom_components.voltalis.lib.infrastructure.providers.date_provider_stub import DateProviderStub
from custom_components.voltalis.tests.utils.base_fixture import BaseFixture


@pytest.mark.integration
def test_get_now(fixture: "DateProviderFixture") -> None:
    """Test get now."""

    # Arrange
    now = datetime(2021, 1, 1) if fixture.provider_type == DateProviderStub else datetime.now().replace(microsecond=0)
    fixture.given_now(now)

    # Act
    result = fixture.provider.get_now()

    # Assert
    assert type(result) is type(now)
    assert abs((now - result).total_seconds()) <= 1


@pytest.mark.integration
def test_get_now_multiple(fixture: "DateProviderFixture") -> None:
    """Test get now multiple times."""

    # Arrange
    now = datetime(2021, 1, 1) if fixture.provider_type == DateProviderStub else datetime.now().replace(microsecond=0)
    fixture.given_now(now)

    # Act
    result1 = fixture.provider.get_now()
    time.sleep(1)  # Wait 1 second to be sure that the time has changed
    result2 = fixture.provider.get_now()

    # Assert
    if fixture.provider_type == DateProviderStub:
        assert result1 == result2
    else:
        assert result1 != result2


@pytest.mark.integration
def test_get_now_with_timezone(fixture: "DateProviderFixture") -> None:
    """Test get now with timezone."""

    # Arrange
    now = datetime(2021, 1, 1) if fixture.provider_type == DateProviderStub else datetime.now().replace(microsecond=0)
    fixture.given_now(now)

    # Act
    result = fixture.provider.get_now(tz=UTC)

    # Assert
    expected_result = now.astimezone(UTC)
    assert type(result) is type(expected_result)
    assert abs((expected_result - result).total_seconds()) <= 1


@pytest.mark.integration
def test_get_now_in_the_local_time_zone(fixture: "DateProviderFixture") -> None:
    """Test get now without timezone returns the naive time of the local time zone, not of the system one."""

    # Arrange
    time_zone = timezone(timedelta(hours=14))
    now = (
        datetime(2021, 1, 1)
        if fixture.provider_type == DateProviderStub
        else datetime.now(time_zone).replace(tzinfo=None, microsecond=0)
    )
    fixture.given_time_zone(time_zone)
    fixture.given_now(now)

    # Act
    result = fixture.provider.get_now()

    # Assert
    assert result.tzinfo is None
    assert abs((now - result).total_seconds()) <= 1


@pytest.mark.integration
def test_to_local(fixture: "DateProviderFixture") -> None:
    """Test to local returns the naive time of the local time zone."""

    # Arrange
    fixture.given_time_zone(timezone(timedelta(hours=14)))

    # Act
    result = fixture.provider.to_local(datetime(2021, 1, 1, 12, 0, tzinfo=UTC))

    # Assert
    assert result.tzinfo is None
    assert result == datetime(2021, 1, 2, 2, 0)


class DateProviderFixture(BaseFixture):
    """DateProvider fixture."""

    # Define the type of the providers to test
    TestedProvidersType: TypeAlias = DateProviderStub | DateProviderReal

    # Define the tested providers
    TESTED_PROVIDERS = [
        DateProviderStub,
        DateProviderReal,
    ]

    def __init__(
        self,
        *,
        provider_type: type[TestedProvidersType],
    ) -> None:
        self.provider_type = provider_type
        self.provider = self.__get_provider(provider_type=self.provider_type)

    def before_each(self) -> None:
        if isinstance(self.provider, DateProviderStub):
            self.provider.now = DateProviderStub.DEFAULT_NOW
            self.provider.time_zone = None

        if isinstance(self.provider, DateProviderReal):
            self.provider = self.__get_provider(provider_type=self.provider_type)

    def __get_provider(self, *, provider_type: type[TestedProvidersType]) -> TestedProvidersType:
        """Get the provider depends on the provider type."""

        # Initialize the in-memory provider
        if provider_type == DateProviderStub:
            return DateProviderStub()

        # Initialize the voltalis-api provider
        if provider_type == DateProviderReal:
            system_time_zone = datetime.now().astimezone().tzinfo
            assert system_time_zone is not None
            return DateProviderReal(get_time_zone=lambda: system_time_zone)

        raise ValueError("Unknown provider type")

    # --------------------------------------
    # Arrange
    # --------------------------------------
    def given_now(self, now: datetime) -> None:
        """Set existing devices in the provider."""
        if isinstance(self.provider, DateProviderStub):
            self.provider.now = now
            return

        if isinstance(self.provider, DateProviderReal):
            return

        raise ValueError("Unknown provider type")

    def given_time_zone(self, time_zone: tzinfo) -> None:
        """Set the local time zone of the provider."""
        if isinstance(self.provider, DateProviderStub):
            self.provider.time_zone = time_zone
            return

        if isinstance(self.provider, DateProviderReal):
            self.provider = DateProviderReal(get_time_zone=lambda: time_zone)
            return

        raise ValueError("Unknown provider type")


@pytest.fixture(scope="module", params=DateProviderFixture.TESTED_PROVIDERS)
def fixture_all(request: pytest.FixtureRequest) -> Generator[DateProviderFixture, None]:
    """
    Before all tests, start the server.
    Then after all tests, stop the server.
    """
    fixture = DateProviderFixture(provider_type=request.param)
    yield fixture


@pytest.fixture(scope="function")
def fixture(fixture_all: DateProviderFixture) -> Generator[DateProviderFixture, None]:
    """Before each test, initialize the collection."""
    fixture_all.before_each()
    yield fixture_all
