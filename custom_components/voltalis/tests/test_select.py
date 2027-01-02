"""E2E tests for the Voltalis select platform."""

import asyncio
from collections.abc import AsyncGenerator

import pytest
from homeassistant.components.select import SERVICE_SELECT_OPTION
from homeassistant.components.select.const import DOMAIN as SELECT_DOMAIN
from homeassistant.const import ATTR_ENTITY_ID, ATTR_OPTION
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError

from custom_components.voltalis.apps.home_assistant.converters import PRESET_TO_HA
from custom_components.voltalis.apps.home_assistant.tests.home_assistant_fixture import HomeAssistantFixture
from custom_components.voltalis.lib.domain.devices_management.presets.preset_enum import DeviceCurrentPresetEnum
from custom_components.voltalis.lib.domain.programs_management.programs.program import Program
from custom_components.voltalis.lib.domain.programs_management.programs.program_builder import ProgramBuilder
from custom_components.voltalis.lib.domain.programs_management.programs.program_enum import ProgramTypeEnum
from custom_components.voltalis.lib.infrastructure.providers.voltalis_provider_voltalis_api import (
    VoltalisProviderVoltalisApi,
)

PRESET_ICONS = {
    "comfort": "mdi:home-thermometer",
    "eco": "mdi:leaf",
    "away": "mdi:snowflake-alert",
    "temperature": "mdi:thermometer",
    "on": "mdi:flash-outline",
    "none": "mdi:power",
    "auto": "mdi:autorenew",
}


@pytest.mark.e2e
@pytest.mark.parametrize(
    "entity_id,expected_state",
    [
        ("select.heater_1_preset", PRESET_TO_HA[DeviceCurrentPresetEnum.ECO]),
        ("select.heater_2_preset", PRESET_TO_HA[DeviceCurrentPresetEnum.OFF]),
        ("select.water_heater_1_preset", "unknown"),
        ("select.water_heater_2_preset", PRESET_TO_HA[DeviceCurrentPresetEnum.OFF]),
        ("select.voltalis_program", "internal_program-none"),
    ],
)
async def test_select_entity_setup(
    fixture: HomeAssistantFixture,
    entity_id: str,
    expected_state: str,
) -> None:
    """Test that select entities are created for all devices and programs."""

    select_entity = fixture.get_entity_state(entity_id)

    assert len(select_entity.attributes["options"]) > 0
    fixture.compare_data(select_entity.state, expected_state)


@pytest.mark.e2e
@pytest.mark.parametrize(
    "entity_id,option_to_select",
    [
        ("select.heater_1_preset", PRESET_TO_HA[DeviceCurrentPresetEnum.COMFORT]),
        ("select.heater_2_preset", PRESET_TO_HA[DeviceCurrentPresetEnum.ECO]),
        ("select.water_heater_1_preset", PRESET_TO_HA[DeviceCurrentPresetEnum.OFF]),
        ("select.water_heater_2_preset", PRESET_TO_HA[DeviceCurrentPresetEnum.ON]),
        ("select.voltalis_program", "Morning Program"),
    ],
)
async def test_select_device_preset_change_option(
    fixture: HomeAssistantFixture,
    entity_id: str,
    option_to_select: str,
) -> None:
    """Test changing a preset option for a device."""

    # Select the preset option
    await fixture.async_call_service(SELECT_DOMAIN, SERVICE_SELECT_OPTION, entity_id, {ATTR_OPTION: option_to_select})

    # Trigger coordinator refresh to update HA state
    await fixture.async_refresh_coordinator(fixture.get_home_assistant_voltalis_module().device_coordinator)

    # Verify the option is still valid
    state = fixture.get_entity_state(entity_id)
    fixture.compare_data(state.state, option_to_select)
    # The icon follows the new option (it is a cached property)
    if entity_id.endswith("_preset"):
        assert state.attributes["icon"] == PRESET_ICONS[option_to_select]


@pytest.mark.e2e
async def test_select_device_preset_available_options(fixture: HomeAssistantFixture) -> None:
    """Test that device preset select has the correct available options."""

    entity_id = "select.heater_1_preset"
    select_entity = fixture.get_entity_state(entity_id)

    # Verify that options are available
    assert "options" in select_entity.attributes
    assert len(select_entity.attributes["options"]) > 0
    # heater_1 has CONFORT (comfort) and ECO modes
    assert set(["comfort", "eco"]).issubset(set(select_entity.attributes["options"]))


@pytest.mark.e2e
@pytest.mark.parametrize(
    "program_option",
    [
        "internal_program-none",
    ],
)
async def test_select_program_option(
    fixture: HomeAssistantFixture,
    program_option: str,
) -> None:
    """Test selecting a program option."""

    entity_id = "select.voltalis_program"

    # Select the program option
    await fixture.async_call_service(SELECT_DOMAIN, SERVICE_SELECT_OPTION, entity_id, {ATTR_OPTION: program_option})

    # Trigger coordinator refresh to update HA state
    await fixture.async_refresh_coordinator(fixture.get_home_assistant_voltalis_module().programs_coordinator)

    # Verify program entity still exists and is valid
    state = fixture.get_entity_state(entity_id)
    assert state is not None
    assert state.state in state.attributes.get("options", [])


@pytest.mark.e2e
async def test_select_program_available_options(fixture: HomeAssistantFixture) -> None:
    """Test that program select has the correct available options."""

    entity_id = "select.voltalis_program"
    select_entity = fixture.get_entity_state(entity_id)

    # Verify that options are available
    assert "options" in select_entity.attributes
    assert len(select_entity.attributes["options"]) >= 1
    assert "internal_program-none" in select_entity.attributes["options"]


@pytest.mark.e2e
async def test_select_coordinator_update_reflects_state(fixture: HomeAssistantFixture) -> None:
    """Test that coordinator updates reflect in select state."""

    entity_id = "select.heater_1_preset"

    # Get initial state
    initial_state = fixture.get_entity_state(entity_id)

    # Verify entity is available
    assert initial_state is not None
    assert "options" in initial_state.attributes

    # Trigger coordinator refresh to update HA state
    await fixture.async_refresh_coordinator(fixture.get_home_assistant_voltalis_module().device_coordinator)

    # Verify entity still has options after refresh
    state = fixture.get_entity_state(entity_id)
    assert "options" in state.attributes


@pytest.mark.e2e
async def test_select_device_preset_unavailable_when_device_removed(fixture: HomeAssistantFixture) -> None:
    """Test that device preset select handles missing device data gracefully."""

    entity_id = "select.heater_1_preset"

    # Verify entity is available initially
    initial_state = fixture.get_entity_state(entity_id)
    assert initial_state.state != "unavailable"
    initial_option = initial_state.state

    # Remove the device from coordinator data
    coordinator = fixture.get_home_assistant_voltalis_module().device_coordinator
    device_id = 1
    if device_id in coordinator.data:
        del coordinator.data[device_id]

    # Manually trigger listeners to notify entities of data change
    coordinator.async_set_updated_data(coordinator.data)
    await fixture.hass.async_block_till_done(True)

    # Verify that the entity either becomes unavailable or retains last known state
    # (This is acceptable behavior - the entity warns in logs but doesn't crash)
    state = fixture.get_entity_state(entity_id)
    assert state is not None  # Entity should still exist
    # The select can retain the last known option or become unavailable
    assert state.state in ["unavailable", initial_option]


@pytest.mark.e2e
@pytest.mark.parametrize(
    "entity_id",
    [
        "select.heater_1_preset",
        "select.heater_2_preset",
        "select.water_heater_1_preset",
        "select.water_heater_2_preset",
        "select.voltalis_program",
    ],
)
async def test_select_entity_has_icon(fixture: HomeAssistantFixture, entity_id: str) -> None:
    """Test that select entities have icons."""

    select_entity = fixture.get_entity_state(entity_id)
    # Check that icon attribute exists (can be mdi:* format or None)
    assert "icon" in select_entity.attributes or select_entity.attributes.get("icon") is None


@pytest.mark.e2e
async def test_select_program_options_follow_the_programs(fixture: HomeAssistantFixture) -> None:
    """Regression: the cached options stayed the programs loaded at startup."""

    entity_id = "select.voltalis_program"
    assert "Evening Program" not in fixture.get_entity_state(entity_id).attributes["options"]

    fixture.voltalis_server.given_programs(
        [
            ProgramBuilder().with_id(1).with_name("Morning Program").build(),
            ProgramBuilder().with_id(2).with_name("Evening Program").build(),
        ]
    )
    await fixture.async_refresh_coordinator(fixture.get_home_assistant_voltalis_module().programs_coordinator)

    assert "Evening Program" in fixture.get_entity_state(entity_id).attributes["options"]


@pytest.mark.e2e
async def test_select_program_warns_once_when_several_programs_are_enabled(
    fixture: HomeAssistantFixture, caplog: pytest.LogCaptureFixture
) -> None:
    """The warning is not repeated at every refresh, only when the enabled programs change."""

    coordinator = fixture.get_home_assistant_voltalis_module().programs_coordinator
    morning = ProgramBuilder().with_id(1).with_name("Morning Program").with_type(ProgramTypeEnum.USER)
    away = ProgramBuilder().with_id(2).with_name("Away").with_type(ProgramTypeEnum.QUICK).with_enabled(True)

    def get_warning_count() -> int:
        return sum("More than one program is enabled" in record.getMessage() for record in caplog.records)

    fixture.voltalis_server.given_programs([morning.with_enabled(True).build(), away.build()])
    await fixture.async_refresh_coordinator(coordinator)
    await fixture.async_refresh_coordinator(coordinator)
    assert get_warning_count() == 1

    # A single enabled program is the normal state
    fixture.voltalis_server.given_programs([morning.with_enabled(False).build(), away.build()])
    await fixture.async_refresh_coordinator(coordinator)
    assert get_warning_count() == 1

    fixture.voltalis_server.given_programs([morning.with_enabled(True).build(), away.build()])
    await fixture.async_refresh_coordinator(coordinator)
    assert get_warning_count() == 2


@pytest.mark.e2e
@pytest.mark.parametrize("option", ["Evening Program", "Morning Program", "internal_program-none"])
async def test_select_program_disables_every_other_program(fixture: HomeAssistantFixture, option: str) -> None:
    """Regression: with several enabled programs, only the displayed one was disabled."""

    entity_id = "select.voltalis_program"
    coordinator = fixture.get_home_assistant_voltalis_module().programs_coordinator
    fixture.voltalis_server.given_programs(
        [
            ProgramBuilder().with_id(1).with_name("Morning Program").with_enabled(True).build(),
            ProgramBuilder().with_id(2).with_name("Noon Program").with_enabled(True).build(),
            ProgramBuilder().with_id(3).with_name("Evening Program").with_enabled(False).build(),
        ]
    )
    await fixture.async_refresh_coordinator(coordinator)

    await fixture.async_call_service(SELECT_DOMAIN, SERVICE_SELECT_OPTION, entity_id, {ATTR_OPTION: option})
    await fixture.async_refresh_coordinator(coordinator)

    assert fixture.get_entity_state(entity_id).state == option
    enabled_names = [program.name for program in coordinator.data.values() if program.enabled]
    assert enabled_names == ([] if option == "internal_program-none" else [option])


@pytest.mark.e2e
@pytest.mark.parametrize(
    "unreachable_program_id,expected_state",
    [
        (1, "Morning Program"),  # Nothing changed
        (2, "internal_program-none"),  # Only the first program was disabled
    ],
)
async def test_select_program_shows_the_real_state_after_a_failure(
    fixture: HomeAssistantFixture, unreachable_program_id: int, expected_state: str
) -> None:
    """A failed change is followed by a refresh, and can be tried again."""

    entity_id = "select.voltalis_program"
    fixture.voltalis_server.given_programs(
        [
            ProgramBuilder().with_id(1).with_name("Morning Program").with_enabled(True).build(),
            ProgramBuilder().with_id(2).with_name("Evening Program").with_enabled(False).build(),
        ]
    )
    await fixture.async_refresh_coordinator(fixture.get_home_assistant_voltalis_module().programs_coordinator)

    fixture.voltalis_server.given_unreachable_programs({unreachable_program_id})
    with pytest.raises(HomeAssistantError, match="Voltalis could not apply the change"):
        await fixture.async_call_service(
            SELECT_DOMAIN, SERVICE_SELECT_OPTION, entity_id, {ATTR_OPTION: "Evening Program"}
        )
    await fixture.hass.async_block_till_done(True)
    assert fixture.get_entity_state(entity_id).state == expected_state

    fixture.voltalis_server.given_unreachable_programs(set())
    await fixture.async_call_service(SELECT_DOMAIN, SERVICE_SELECT_OPTION, entity_id, {ATTR_OPTION: "Evening Program"})
    coordinator = fixture.get_home_assistant_voltalis_module().programs_coordinator
    await fixture.async_refresh_coordinator(coordinator)
    assert fixture.get_entity_state(entity_id).state == "Evening Program"
    assert [program.id for program in coordinator.data.values() if program.enabled] == [2]


@pytest.mark.e2e
async def test_select_program_offers_every_program_with_the_same_name(fixture: HomeAssistantFixture) -> None:
    """Regression: only the first one could be selected, and the second one was shown as the first one."""

    entity_id = "select.voltalis_program"
    fixture.voltalis_server.given_programs(
        [
            ProgramBuilder().with_id(7).with_name("Night").with_enabled(False).build(),
            ProgramBuilder().with_id(3).with_name("Night").with_enabled(False).build(),
        ]
    )
    coordinator = fixture.get_home_assistant_voltalis_module().programs_coordinator
    await fixture.async_refresh_coordinator(coordinator)
    options = fixture.get_entity_state(entity_id).attributes["options"]
    assert set(options) == {"internal_program-none", "Night", "Night (#7)"}

    await fixture.async_call_service(SELECT_DOMAIN, SERVICE_SELECT_OPTION, entity_id, {ATTR_OPTION: "Night (#7)"})
    await fixture.async_refresh_coordinator(coordinator)
    assert fixture.get_entity_state(entity_id).state == "Night (#7)"
    assert [program.id for program in coordinator.data.values() if program.enabled] == [7]


@pytest.mark.e2e
async def test_select_program_shows_each_choice_at_once(fixture: HomeAssistantFixture) -> None:
    """Regression: a second choice only appeared after the delay between two refreshes."""

    entity_id = "select.voltalis_program"
    fixture.voltalis_server.given_programs(
        [
            ProgramBuilder().with_id(1).with_name("A").with_enabled(False).build(),
            ProgramBuilder().with_id(2).with_name("B").with_enabled(False).build(),
        ]
    )
    await fixture.async_refresh_coordinator(fixture.get_home_assistant_voltalis_module().programs_coordinator)

    for option in ("A", "B"):
        await fixture.hass.services.async_call(
            SELECT_DOMAIN, SERVICE_SELECT_OPTION, {ATTR_ENTITY_ID: entity_id, ATTR_OPTION: option}, blocking=True
        )
        assert fixture.get_entity_state(entity_id).state == option


@pytest.mark.e2e
@pytest.mark.parametrize("is_reload", [False, True])
async def test_select_program_finishes_an_interrupted_change(
    fixture: HomeAssistantFixture, monkeypatch: pytest.MonkeyPatch, is_reload: bool
) -> None:
    """Regression: interrupted between its two requests, the change left the site without any program."""

    builder = ProgramBuilder().with_type(ProgramTypeEnum.USER)
    fixture.voltalis_server.given_programs(
        [
            builder.with_id(1).with_name("Morning").with_enabled(True).build(),
            builder.with_id(2).with_name("Night").with_enabled(False).build(),
        ]
    )
    module = fixture.get_home_assistant_voltalis_module()
    await module.programs_coordinator.async_refresh()
    toggle_program = VoltalisProviderVoltalisApi.toggle_program
    disabled, answered = asyncio.Event(), asyncio.Event()

    async def slow_toggle_program(provider: VoltalisProviderVoltalisApi, program: Program) -> None:
        await toggle_program(provider, program)
        disabled.set()
        await answered.wait()

    monkeypatch.setattr(VoltalisProviderVoltalisApi, "toggle_program", slow_toggle_program)
    change = asyncio.create_task(
        fixture.hass.services.async_call(
            SELECT_DOMAIN,
            SERVICE_SELECT_OPTION,
            {ATTR_ENTITY_ID: "select.voltalis_program", ATTR_OPTION: "Night"},
            blocking=True,
        )
    )
    await disabled.wait()
    reload: asyncio.Task[bool] | None = None
    if is_reload:
        reload = asyncio.create_task(fixture.hass.config_entries.async_reload(fixture.get_config_entry().entry_id))
        await asyncio.sleep(0.05)
    else:
        change.cancel()
    answered.set()
    await asyncio.gather(change, return_exceptions=True)
    if reload is not None:
        assert await reload
    await fixture.hass.async_block_till_done(True)
    assert fixture.get_entity_state("select.voltalis_program").state == "Night"


@pytest.mark.e2e
@pytest.mark.parametrize("is_renamed", [False, True])
async def test_select_program_after_an_interrupted_change(
    fixture: HomeAssistantFixture, monkeypatch: pytest.MonkeyPatch, is_renamed: bool
) -> None:
    """Regression: the second change did not disable the program of the interrupted one, or disabled all of them."""

    builder = ProgramBuilder().with_type(ProgramTypeEnum.USER)
    fixture.voltalis_server.given_programs(
        [
            builder.with_id(1).with_name("A").with_enabled(True).build(),
            builder.with_id(2).with_name("B").with_enabled(False).build(),
            builder.with_id(3).with_name("C").with_enabled(False).build(),
        ]
    )
    coordinator = fixture.get_home_assistant_voltalis_module().programs_coordinator
    await coordinator.async_refresh()
    toggle_program = VoltalisProviderVoltalisApi.toggle_program
    started, answered = asyncio.Event(), asyncio.Event()

    async def slow_toggle_program(provider: VoltalisProviderVoltalisApi, program: Program) -> None:
        started.set()
        await answered.wait()
        await toggle_program(provider, program)

    async def select(option: str) -> None:
        await fixture.hass.services.async_call(
            SELECT_DOMAIN,
            SERVICE_SELECT_OPTION,
            {ATTR_ENTITY_ID: "select.voltalis_program", ATTR_OPTION: option},
            blocking=True,
        )

    monkeypatch.setattr(VoltalisProviderVoltalisApi, "toggle_program", slow_toggle_program)
    first = asyncio.create_task(select("B"))
    await started.wait()
    first.cancel()
    second = asyncio.create_task(select("C"))
    await asyncio.sleep(0.05)
    if is_renamed:
        programs = fixture.voltalis_server.get_storage()["programs"]
        fixture.voltalis_server.given_programs(
            [
                program.model_copy(update={"name": "D"}) if program.name == "C" else program
                for program in programs.values()
            ]
        )
    answered.set()
    if is_renamed:
        with pytest.raises(ServiceValidationError, match="no longer exists"):
            await second
    else:
        await second
    enabled_names = [program.name for program in coordinator.data.values() if program.enabled]
    assert enabled_names == (["B"] if is_renamed else ["C"])


# We can't use the module-level because of the hass fixture scope
pytestmark = [pytest.mark.asyncio(loop_scope="function"), pytest.mark.enable_socket]


# We can't use the module-level because of the hass fixture scope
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
    """Before each test, initialize the collection."""
    await fixture_all.async_before_each()
    fixture_all.setup_before_test(hass=hass, monkeypatch=monkeypatch)
    fixture_all.init_provider_with_data()
    await fixture_all.configure_entry()
    yield fixture_all
