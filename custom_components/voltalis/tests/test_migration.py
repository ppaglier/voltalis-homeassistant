"""E2E tests for the migration of entities created by version 0.6.x."""

from collections.abc import AsyncGenerator

import pytest
from homeassistant.config_entries import ConfigEntryDisabler, ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry, entity_registry, issue_registry
from pytest_homeassistant.common import MockConfigEntry

from custom_components.voltalis.apps.home_assistant.tests.home_assistant_fixture import HomeAssistantFixture
from custom_components.voltalis.const import DOMAIN
from custom_components.voltalis.lib.domain.energy_contracts.energy_contract_builder import EnergyContractBuilder
from custom_components.voltalis.lib.domain.energy_contracts.energy_contract_enum import EnergyContractTypeEnum

# Site ID returned by the mock server at login; the contract's subscriber ID is 1
SITE_ID = "1"
OLD_PRICE_ENTITY_ID = "sensor.contract_kwh_current_cost"


async def async_setup_with_old_price_sensor(
    fixture: HomeAssistantFixture, contract_type: EnergyContractTypeEnum
) -> entity_registry.RegistryEntry:
    """Set up the integration with the kWh price sensor of version 0.6.x already registered."""
    fixture.voltalis_server.given_energy_contracts(
        [EnergyContractBuilder().with_id(1).with_subscriber_id(1).with_type(contract_type).build()]
    )
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id="test@example.com",
        data={"username": "test@example.com", "password": "secret"},
    )
    entry.add_to_hass(fixture.hass)
    ent_reg = entity_registry.async_get(fixture.hass)
    ent_reg.async_get_or_create(
        "sensor",
        DOMAIN,
        "1_energy_contract_kwh_current_cost",
        config_entry=entry,
        suggested_object_id="contract_kwh_current_cost",
    )

    assert await fixture.hass.config_entries.async_setup(entry.entry_id)
    await fixture.hass.async_block_till_done()

    migrated = ent_reg.async_get(OLD_PRICE_ENTITY_ID)
    assert migrated is not None
    return migrated


@pytest.mark.e2e
async def test_base_contract_price_sensor_keeps_its_entity(fixture: HomeAssistantFixture) -> None:
    """Regression: a base contract's price sensor was migrated to an ID no entity provides."""

    migrated = await async_setup_with_old_price_sensor(fixture, EnergyContractTypeEnum.BASE)

    assert migrated.unique_id == f"{SITE_ID}_energy_contract_kwh_price"
    state = fixture.hass.states.get(OLD_PRICE_ENTITY_ID)
    assert state is not None
    assert state.state != "unavailable"


@pytest.mark.e2e
async def test_peak_off_peak_contract_price_sensor_becomes_the_current_price(fixture: HomeAssistantFixture) -> None:
    migrated = await async_setup_with_old_price_sensor(fixture, EnergyContractTypeEnum.PEAK_OFF_PEAK)

    assert migrated.unique_id == f"{SITE_ID}_energy_contract_kwh_current_price"
    state = fixture.hass.states.get(OLD_PRICE_ENTITY_ID)
    assert state is not None
    assert state.state != "unavailable"


# We can't use the module-level because of the hass fixture scope
pytestmark = [pytest.mark.asyncio(loop_scope="function"), pytest.mark.enable_socket]


# We can't use the module-level because of the hass fixture scope
@pytest.mark.e2e
async def test_legacy_entry_stores_its_site_and_unique_id(fixture: HomeAssistantFixture) -> None:
    """An entry created before multi-site support gets the account default site and the new unique ID, once."""

    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id="test@example.com",
        title="test@example.com",
        data={"username": "test@example.com", "password": "secret"},
    )
    entry.add_to_hass(fixture.hass)

    assert await fixture.hass.config_entries.async_setup(entry.entry_id)
    await fixture.hass.async_block_till_done()

    assert entry.data == {"username": "test@example.com", "password": "secret", "site_id": SITE_ID}
    assert entry.unique_id == f"test@example.com_{SITE_ID}"
    assert entry.title == f"test@example.com ({SITE_ID})"
    # The entities keep their unique IDs (they already started with the site ID)
    ent_reg = entity_registry.async_get(fixture.hass)
    entities = entity_registry.async_entries_for_config_entry(ent_reg, entry.entry_id)
    assert entities
    assert all(entity.unique_id.startswith(f"{SITE_ID}_") for entity in entities)


@pytest.mark.e2e
async def test_upgrade_from_0_6_keeps_entity_ids_on_a_multi_site_account(fixture: HomeAssistantFixture) -> None:
    """
    Upgrading a 0.6.x entry of an account with several sites: the rc.1 migration renames the unique IDs, and the
    entities keep their entity IDs, even though new entities of such an account would get voltalis_<site_id>_ IDs.
    Only the system device name gets the site id.
    """

    fixture.voltalis_server.given_login_ok(other_site_ids=["2"])
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id="test@example.com",
        title="test@example.com",
        data={"username": "test@example.com", "password": "secret"},
    )
    entry.add_to_hass(fixture.hass)
    ent_reg = entity_registry.async_get(fixture.hass)
    # Unique IDs of version 0.6.x, with the entity IDs they had
    old_entities = {
        f"{SITE_ID}_daily_consumption": ("sensor", "voltalis_daily_energy"),
        f"{SITE_ID}_live_consumption": ("sensor", "voltalis_live_consumption"),
        f"{SITE_ID}_programs_program_select": ("select", "voltalis_program"),
    }
    for unique_id, (platform, object_id) in old_entities.items():
        ent_reg.async_get_or_create(platform, DOMAIN, unique_id, config_entry=entry, suggested_object_id=object_id)

    assert await fixture.hass.config_entries.async_setup(entry.entry_id)
    await fixture.hass.async_block_till_done()

    for new_suffix, entity_id in (
        ("system_energy_daily", "sensor.voltalis_daily_energy"),
        ("system_live_power", "sensor.voltalis_live_consumption"),
        ("system_program", "select.voltalis_program"),
    ):
        platform = entity_id.split(".")[0]
        assert ent_reg.async_get_entity_id(platform, DOMAIN, f"{SITE_ID}_{new_suffix}") == entity_id
        state = fixture.hass.states.get(entity_id)
        assert state is not None and state.state != "unavailable", entity_id
    assert ent_reg.async_get("sensor.voltalis_1_daily_energy") is None

    system_device = device_registry.async_get(fixture.hass).async_get_device(
        identifiers={(DOMAIN, f"{SITE_ID}_system")}
    )
    assert system_device is not None and system_device.name == f"Voltalis ({SITE_ID})"


@pytest.mark.e2e
@pytest.mark.parametrize("has_duplicates", [False, True])
async def test_upgrade_keeps_the_devices_and_entities_without_site(
    fixture: HomeAssistantFixture, has_duplicates: bool
) -> None:
    """The first versions did not use the site. Duplicates come from an upgrade that was interrupted."""

    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id=f"test@example.com_{SITE_ID}",
        title=f"test@example.com ({SITE_ID})",
        data={"username": "test@example.com", "password": "secret", "site_id": SITE_ID},
    )
    entry.add_to_hass(fixture.hass)
    dev_reg = device_registry.async_get(fixture.hass)
    ent_reg = entity_registry.async_get(fixture.hass)
    # These IDs must differ from the one of the site
    contract = (
        EnergyContractBuilder()
        .with_id(1)
        .with_subscriber_id(100)
        .with_type(EnergyContractTypeEnum.PEAK_OFF_PEAK)
        .build()
    )
    fixture.voltalis_server.given_energy_contracts([contract])

    def create(prefix: str, entity_suffix: str, object_id: str) -> tuple[str, str]:
        device = dev_reg.async_get_or_create(config_entry_id=entry.entry_id, identifiers={(DOMAIN, prefix)})
        entity = ent_reg.async_get_or_create(
            "sensor",
            DOMAIN,
            f"{prefix}_{entity_suffix}",
            config_entry=entry,
            device_id=device.id,
            suggested_object_id=object_id,
        )
        return device.id, entity.entity_id

    heater_id, heater_entity_id = create("2", "device_connected", "old_heater")
    contract_id, contract_entity_id = create(f"{contract.subscriber_id}", "energy_contract_current_mode", "old_tariff")
    duplicate_ids: list[tuple[str, str]] = []
    if has_duplicates:
        duplicate_ids = [
            create(f"{SITE_ID}_2", "device_health_status", "new_heater"),
            create(f"{SITE_ID}_energy_contract", "current_tariff", "new_tariff"),
        ]

    assert await fixture.hass.config_entries.async_setup(entry.entry_id)
    await fixture.hass.async_block_till_done()

    for suffix, device_id in (("2", heater_id), ("energy_contract", contract_id)):
        device_entry = dev_reg.async_get_device_by_identifier((DOMAIN, f"{SITE_ID}_{suffix}"), entry.entry_id)
        assert device_entry is not None and device_entry.id == device_id
    for unique_id, entity_id in (
        (f"{SITE_ID}_2_device_health_status", heater_entity_id),
        (f"{SITE_ID}_energy_contract_current_tariff", contract_entity_id),
    ):
        assert ent_reg.async_get_entity_id("sensor", DOMAIN, unique_id) == entity_id
        assert fixture.hass.states.get(entity_id) is not None
    for device_id, entity_id in duplicate_ids:
        assert dev_reg.async_get(device_id) is None
        assert ent_reg.async_get(entity_id) is None


@pytest.mark.e2e
async def test_setup_fails_when_the_site_is_no_longer_on_the_account(fixture: HomeAssistantFixture) -> None:
    """A site removed from the account must stop the setup with an error, not retry forever."""

    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id="test@example.com_2",
        title="test@example.com (2)",
        data={"username": "test@example.com", "password": "secret", "site_id": "2"},
    )
    entry.add_to_hass(fixture.hass)

    await fixture.hass.config_entries.async_setup(entry.entry_id)
    await fixture.hass.async_block_till_done()

    assert entry.state is ConfigEntryState.SETUP_ERROR
    assert entry.reason is not None and "Site 2 is no longer available" in entry.reason
    issue_id = f"site_not_found_{entry.entry_id}"
    issue = issue_registry.async_get(fixture.hass).async_get_issue(DOMAIN, issue_id)
    # Linked to the entry: Home Assistant hides it while the entry is disabled
    assert issue is not None and issue.config_entry_id == entry.entry_id


@pytest.mark.e2e
@pytest.mark.parametrize("is_removed", [True, False])
async def test_the_repair_of_a_missing_site_ends(fixture: HomeAssistantFixture, is_removed: bool) -> None:
    """The user removed the entry, or has access to the site again."""

    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id="test@example.com_2",
        title="test@example.com (2)",
        data={"username": "test@example.com", "password": "secret", "site_id": "2"},
    )
    entry.add_to_hass(fixture.hass)
    await fixture.hass.config_entries.async_setup(entry.entry_id)
    await fixture.hass.async_block_till_done()
    issues = issue_registry.async_get(fixture.hass)
    issue_id = f"site_not_found_{entry.entry_id}"
    assert issues.async_get_issue(DOMAIN, issue_id) is not None

    if is_removed:
        await fixture.hass.config_entries.async_remove(entry.entry_id)
    else:
        fixture.voltalis_server.given_login_ok(other_site_ids=["2"])
        await fixture.hass.config_entries.async_reload(entry.entry_id)
        assert entry.state is ConfigEntryState.LOADED
    await fixture.hass.async_block_till_done()

    assert issues.async_get_issue(DOMAIN, issue_id) is None


@pytest.mark.e2e
async def test_setup_fails_when_the_account_has_no_site(fixture: HomeAssistantFixture) -> None:
    """An entry created before multi-site support has no site of its own to name in the error."""

    fixture.voltalis_server.given_account_payload({"defaultSite": None, "otherSites": []})
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id="test@example.com",
        title="test@example.com",
        data={"username": "test@example.com", "password": "secret"},
    )
    entry.add_to_hass(fixture.hass)

    await fixture.hass.config_entries.async_setup(entry.entry_id)
    await fixture.hass.async_block_till_done()

    assert entry.state is ConfigEntryState.SETUP_ERROR
    assert entry.error_reason_translation_key == "no_sites"
    issues = issue_registry.async_get(fixture.hass)
    assert issues.async_get_issue(DOMAIN, f"site_not_found_{entry.entry_id}") is not None


@pytest.mark.e2e
async def test_setup_retries_when_the_account_sites_are_invalid(fixture: HomeAssistantFixture) -> None:
    """An invalid /api/account/me answer must leave the entry in retry, not crash the setup."""

    fixture.voltalis_server.given_account_payload({"defaultSite": {"name": "no id"}})
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id="test@example.com",
        title="test@example.com",
        data={"username": "test@example.com", "password": "secret"},
    )
    entry.add_to_hass(fixture.hass)

    await fixture.hass.config_entries.async_setup(entry.entry_id)
    await fixture.hass.async_block_till_done()

    assert entry.state is ConfigEntryState.SETUP_RETRY
    assert "site_id" not in entry.data


@pytest.mark.e2e
async def test_legacy_entry_keeps_a_title_set_by_the_user(fixture: HomeAssistantFixture) -> None:
    """The title of an older entry is only renamed if it is still the default one (the username)."""

    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id="test@example.com",
        title="My home",
        data={"username": "test@example.com", "password": "secret"},
    )
    entry.add_to_hass(fixture.hass)

    assert await fixture.hass.config_entries.async_setup(entry.entry_id)
    await fixture.hass.async_block_till_done()

    assert entry.data["site_id"] == SITE_ID
    assert entry.title == "My home"


@pytest.mark.e2e
async def test_legacy_entry_keeps_its_unique_id_when_taken(fixture: HomeAssistantFixture) -> None:
    """If another entry already has the new unique ID, the site is stored but the unique ID is kept."""

    MockConfigEntry(
        domain=DOMAIN,
        unique_id=f"test@example.com_{SITE_ID}",
        data={"username": "test@example.com", "password": "secret", "site_id": SITE_ID},
        disabled_by=ConfigEntryDisabler.USER,
    ).add_to_hass(fixture.hass)
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id="test@example.com",
        data={"username": "test@example.com", "password": "secret"},
    )
    entry.add_to_hass(fixture.hass)

    assert await fixture.hass.config_entries.async_setup(entry.entry_id)
    await fixture.hass.async_block_till_done()

    assert entry.data["site_id"] == SITE_ID
    assert entry.unique_id == "test@example.com"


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
    """Before each test, set up the mock server without configuring the entry."""
    await fixture_all.async_before_each()
    fixture_all.setup_before_test(hass=hass, monkeypatch=monkeypatch)
    fixture_all.init_provider_with_data()
    yield fixture_all
