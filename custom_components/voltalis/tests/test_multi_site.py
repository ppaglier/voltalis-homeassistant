"""E2E tests for accounts that manage several Voltalis sites."""

from collections.abc import AsyncGenerator

import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry, entity_registry
from pytest_homeassistant.common import MockConfigEntry

from custom_components.voltalis.apps.home_assistant.tests.home_assistant_fixture import HomeAssistantFixture
from custom_components.voltalis.const import DOMAIN


def add_site_entry(fixture: HomeAssistantFixture, site_id: str) -> MockConfigEntry:
    """Add the config entry of one site of the test account, as the config flow creates it."""

    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id=f"test@example.com_{site_id}",
        title=f"test@example.com ({site_id})",
        data={"username": "test@example.com", "password": "secret", "site_id": site_id},
    )
    entry.add_to_hass(fixture.hass)
    return entry


async def async_setup_entries(fixture: HomeAssistantFixture, *entries: MockConfigEntry) -> None:
    # Setting up one entry sets up the integration, which sets up every entry of the domain
    await fixture.hass.config_entries.async_setup(entries[0].entry_id)
    await fixture.hass.async_block_till_done()


def get_system_device(fixture: HomeAssistantFixture, site_id: str) -> device_registry.DeviceEntry:
    device = device_registry.async_get(fixture.hass).async_get_device(identifiers={(DOMAIN, f"{site_id}_system")})
    assert device is not None
    return device


@pytest.mark.e2e
async def test_entry_on_a_non_default_site_only_requests_that_site(fixture: HomeAssistantFixture) -> None:
    """An entry on a site that is not the account default site reads and names everything with that site."""

    fixture.voltalis_server.given_login_ok(other_site_ids=["2"])
    entry = add_site_entry(fixture, "2")

    await async_setup_entries(fixture, entry)

    assert entry.state is ConfigEntryState.LOADED
    assert fixture.voltalis_server.get_requested_site_ids() == {"2"}

    ent_reg = entity_registry.async_get(fixture.hass)
    entities = entity_registry.async_entries_for_config_entry(ent_reg, entry.entry_id)
    assert entities
    assert all(entity.unique_id.startswith("2_") for entity in entities)
    assert get_system_device(fixture, "2").name == "Voltalis (2)"


@pytest.mark.e2e
async def test_two_sites_of_one_account_do_not_collide(fixture: HomeAssistantFixture) -> None:
    """Two sites of one account get their own devices, unique IDs and site-wide entity IDs."""

    fixture.voltalis_server.given_login_ok(other_site_ids=["2"])
    entry_1 = add_site_entry(fixture, "1")
    entry_2 = add_site_entry(fixture, "2")

    await async_setup_entries(fixture, entry_1, entry_2)

    assert entry_1.state is ConfigEntryState.LOADED
    assert entry_2.state is ConfigEntryState.LOADED
    assert fixture.voltalis_server.get_requested_site_ids() == {"1", "2"}

    ent_reg = entity_registry.async_get(fixture.hass)
    unique_ids_1 = {e.unique_id for e in entity_registry.async_entries_for_config_entry(ent_reg, entry_1.entry_id)}
    unique_ids_2 = {e.unique_id for e in entity_registry.async_entries_for_config_entry(ent_reg, entry_2.entry_id)}
    assert unique_ids_1 and unique_ids_2
    assert not unique_ids_1 & unique_ids_2

    # The site-wide entities are told apart by the site id in their device name and entity ID, not by a "_2" suffix
    assert get_system_device(fixture, "1").name == "Voltalis (1)"
    assert get_system_device(fixture, "2").name == "Voltalis (2)"
    for site_id in ("1", "2"):
        for entity_id in (
            f"sensor.voltalis_{site_id}_live_power",
            f"sensor.voltalis_{site_id}_daily_energy",
            f"select.voltalis_{site_id}_program",
        ):
            assert ent_reg.async_get(entity_id) is not None, entity_id


@pytest.mark.e2e
async def test_single_site_account_keeps_the_voltalis_names(fixture: HomeAssistantFixture) -> None:
    """With a single site, the system device and its entity IDs keep the names they had before multi-site support."""

    entry = add_site_entry(fixture, "1")

    await async_setup_entries(fixture, entry)

    assert get_system_device(fixture, "1").name == "Voltalis"
    ent_reg = entity_registry.async_get(fixture.hass)
    for entity_id in ("sensor.voltalis_live_power", "sensor.voltalis_daily_energy", "select.voltalis_program"):
        assert ent_reg.async_get(entity_id) is not None, entity_id


# We can't use the module-level because of the hass fixture scope
pytestmark = [pytest.mark.asyncio(loop_scope="function"), pytest.mark.enable_socket]


@pytest.fixture(scope="function")
async def fixture_all() -> AsyncGenerator[HomeAssistantFixture, None]:
    """
    Before all tests, start the server.
    Then after all tests, stop the server.
    """
    fixture = HomeAssistantFixture()
    await fixture.async_before_all()
    yield fixture
    await fixture.async_after_all()


@pytest.fixture(scope="function")
async def fixture(
    fixture_all: HomeAssistantFixture,
    hass: HomeAssistant,
    monkeypatch: pytest.MonkeyPatch,
) -> AsyncGenerator[HomeAssistantFixture, None]:
    """Before each test, set up the mock server without configuring any entry."""
    await fixture_all.async_before_each()
    fixture_all.setup_before_test(hass=hass, monkeypatch=monkeypatch)
    fixture_all.init_provider_with_data()
    yield fixture_all
