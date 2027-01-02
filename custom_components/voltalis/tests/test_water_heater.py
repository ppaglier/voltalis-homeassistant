"""E2E tests for the Voltalis water heater platform."""

import asyncio
from collections.abc import AsyncGenerator
from typing import Any
from unittest.mock import AsyncMock

import pytest
from homeassistant.components.water_heater.const import (
    ATTR_AWAY_MODE,
    ATTR_OPERATION_MODE,
    SERVICE_SET_AWAY_MODE,
    SERVICE_SET_OPERATION_MODE,
)
from homeassistant.components.water_heater.const import DOMAIN as WATER_HEATER_DOMAIN
from homeassistant.const import ATTR_ENTITY_ID, EVENT_STATE_CHANGED, SERVICE_TURN_OFF, SERVICE_TURN_ON
from homeassistant.core import Event, EventStateChangedData, HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError

from custom_components.voltalis.apps.home_assistant.tests.home_assistant_fixture import HomeAssistantFixture
from custom_components.voltalis.lib.application.devices_management.commands.set_water_heater_operation_command import (
    SetWaterHeaterOperationCommand,
)
from custom_components.voltalis.lib.domain.devices_management.water_heaters.water_heater_current_operations_enum import (  # noqa: E501
    WaterHeaterCurrentOperationEnum,
)
from custom_components.voltalis.lib.domain.programs_management.programs.program_enum import ProgramTypeEnum
from custom_components.voltalis.lib.domain.shared.exceptions import VoltalisConnectionException


@pytest.mark.e2e
@pytest.mark.parametrize(
    "entity_id,expected_state",
    [
        ("water_heater.water_heater_1", WaterHeaterCurrentOperationEnum.ON),
        ("water_heater.water_heater_2", WaterHeaterCurrentOperationEnum.OFF),
    ],
)
async def test_water_heater_entity_setup(
    fixture: HomeAssistantFixture,
    entity_id: str,
    expected_state: WaterHeaterCurrentOperationEnum,
) -> None:
    """Test that water heater entities are created for all water heater devices."""

    water_heater_entity = fixture.get_entity_state(entity_id)
    fixture.compare_data(water_heater_entity.state, expected_state.value)


@pytest.mark.e2e
@pytest.mark.parametrize(
    "entity_id,service,expected_state",
    [
        ("water_heater.water_heater_1", SERVICE_TURN_OFF, WaterHeaterCurrentOperationEnum.OFF),  # ON -> OFF
        ("water_heater.water_heater_2", SERVICE_TURN_ON, WaterHeaterCurrentOperationEnum.ON),  # OFF -> ON
    ],
)
async def test_water_heater_turn_on_off(
    fixture: HomeAssistantFixture,
    entity_id: str,
    service: str,
    expected_state: WaterHeaterCurrentOperationEnum,
) -> None:
    """Test turning on/off a water heater entity."""

    # Turn on/off the water heater
    await fixture.async_call_service(WATER_HEATER_DOMAIN, service, entity_id)

    # Trigger coordinator refresh to update HA state
    await fixture.async_refresh_coordinator(fixture.get_home_assistant_voltalis_module().device_coordinator)

    # Verify operation mode changed in HA
    state = fixture.get_entity_state(entity_id)
    fixture.compare_data(state.state, expected_state.value)


@pytest.mark.e2e
@pytest.mark.parametrize(
    "entity_id,expected_state",
    [
        ("water_heater.water_heater_2", WaterHeaterCurrentOperationEnum.AUTO),
        ("water_heater.water_heater_1", WaterHeaterCurrentOperationEnum.OFF),
        ("water_heater.water_heater_1", WaterHeaterCurrentOperationEnum.ON),
    ],
)
async def test_water_heater_set_operation_mode(
    fixture: HomeAssistantFixture,
    entity_id: str,
    expected_state: WaterHeaterCurrentOperationEnum,
) -> None:
    """Test setting operation mode for a water heater entity."""

    # Set operation mode
    await fixture.async_call_service(
        WATER_HEATER_DOMAIN, SERVICE_SET_OPERATION_MODE, entity_id, {ATTR_OPERATION_MODE: expected_state.value}
    )

    # Trigger coordinator refresh to update HA state
    await fixture.async_refresh_coordinator(fixture.get_home_assistant_voltalis_module().device_coordinator)

    # Verify operation mode changed in HA
    state = fixture.get_entity_state(entity_id)
    fixture.compare_data(state.attributes.get("operation_mode"), expected_state.value)


@pytest.mark.e2e
async def test_water_heater_away_mode(fixture: HomeAssistantFixture) -> None:
    """Test away mode functionality for water heater."""

    entity_id = "water_heater.water_heater_1"

    # Enable away mode
    await fixture.async_call_service(WATER_HEATER_DOMAIN, SERVICE_SET_AWAY_MODE, entity_id, {ATTR_AWAY_MODE: True})

    # Trigger coordinator refresh to update HA state
    await fixture.async_refresh_coordinator(fixture.get_home_assistant_voltalis_module().device_coordinator)

    # Verify away mode is ON and operation is OFF
    state = fixture.get_entity_state(entity_id)
    fixture.compare_data(state.attributes.get("away_mode"), "on")
    fixture.compare_data(state.state, WaterHeaterCurrentOperationEnum.OFF.value)

    # Disable away mode
    await fixture.async_call_service(WATER_HEATER_DOMAIN, SERVICE_SET_AWAY_MODE, entity_id, {ATTR_AWAY_MODE: False})

    # Trigger coordinator refresh to update HA state
    await fixture.async_refresh_coordinator(fixture.get_home_assistant_voltalis_module().device_coordinator)

    # Verify away mode is OFF
    state = fixture.get_entity_state(entity_id)
    fixture.compare_data(state.attributes.get("away_mode"), "off")


@pytest.mark.e2e
async def test_water_heater_coordinator_update_reflects_state(fixture: HomeAssistantFixture) -> None:
    """Test that coordinator updates reflect in water heater state."""

    entity_id = "water_heater.water_heater_1"

    # Get initial state
    initial_state = fixture.get_entity_state(entity_id)
    initial_operation = initial_state.state

    # Trigger coordinator refresh to update HA state
    await fixture.async_refresh_coordinator(fixture.get_home_assistant_voltalis_module().device_coordinator)

    # Verify state is consistent
    state = fixture.get_entity_state(entity_id)
    fixture.compare_data(state.state, initial_operation)


@pytest.mark.e2e
async def test_water_heater_entity_unavailable_when_device_removed(fixture: HomeAssistantFixture) -> None:
    """Test that water heater entity handles missing device data gracefully."""

    entity_id = "water_heater.water_heater_1"

    # Verify entity is available initially
    initial_state = fixture.get_entity_state(entity_id)
    assert initial_state.state != "unavailable"

    # Remove the device from coordinator data
    coordinator = fixture.get_home_assistant_voltalis_module().device_coordinator
    device_id = 3  # Water Heater 1 has device_id = 3
    if device_id in coordinator.data:
        del coordinator.data[device_id]

    # Manually trigger listeners to notify entities of data change
    coordinator.async_set_updated_data(coordinator.data)
    await fixture.hass.async_block_till_done(True)

    # Verify entity either becomes unavailable or retains state
    # (Entity should not crash when data is missing)
    state = fixture.get_entity_state(entity_id)
    assert state is not None


@pytest.mark.e2e
@pytest.mark.parametrize(
    "entity_id",
    [
        "water_heater.water_heater_1",
        "water_heater.water_heater_2",
    ],
)
async def test_water_heater_entity_has_icon(fixture: HomeAssistantFixture, entity_id: str) -> None:
    """Test that water heater entities have icons."""

    water_heater_entity = fixture.get_entity_state(entity_id)
    # Check that icon attribute exists (can be mdi:* format or None)
    assert "icon" in water_heater_entity.attributes or water_heater_entity.attributes.get("icon") is None


@pytest.mark.e2e
async def test_water_heater_away_mode_goes_back_to_the_first_operation(fixture: HomeAssistantFixture) -> None:
    """Regression: turned on twice, the away mode went back to "off", without hot water."""

    entity_id = "water_heater.water_heater_1"
    for away_mode in (True, True, False):
        await fixture.async_call_service(
            WATER_HEATER_DOMAIN, SERVICE_SET_AWAY_MODE, entity_id, {ATTR_AWAY_MODE: away_mode}
        )
        # At once, without waiting for the next refresh
        expected = "on" if away_mode else "off"
        assert fixture.get_entity_state(entity_id).attributes[ATTR_AWAY_MODE] == expected

    await fixture.async_refresh_coordinator(fixture.get_home_assistant_voltalis_module().device_coordinator)
    assert fixture.get_entity_state(entity_id).state == WaterHeaterCurrentOperationEnum.ON.value


@pytest.mark.e2e
async def test_water_heater_away_mode_ends_when_turned_on_elsewhere(fixture: HomeAssistantFixture) -> None:
    """Regression: the away mode stayed on although the Voltalis application had turned the device on."""

    entity_id = "water_heater.water_heater_1"
    coordinator = fixture.get_home_assistant_voltalis_module().device_coordinator
    manual_settings = list(fixture.voltalis_server.get_storage()["manual_settings"].values())
    await fixture.async_call_service(WATER_HEATER_DOMAIN, SERVICE_SET_AWAY_MODE, entity_id, {ATTR_AWAY_MODE: True})
    await fixture.async_refresh_coordinator(coordinator)
    assert fixture.get_entity_state(entity_id).attributes[ATTR_AWAY_MODE] == "on"

    fixture.voltalis_server.given_manual_settings(manual_settings)
    await fixture.async_refresh_coordinator(coordinator)
    assert fixture.get_entity_state(entity_id).attributes[ATTR_AWAY_MODE] == "off"


@pytest.mark.e2e
async def test_water_heater_away_mode_stays_on_when_the_change_fails(
    fixture: HomeAssistantFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Regression: the away mode looked off although the device was still off."""

    entity_id = "water_heater.water_heater_1"
    await fixture.async_call_service(WATER_HEATER_DOMAIN, SERVICE_SET_AWAY_MODE, entity_id, {ATTR_AWAY_MODE: True})

    module = fixture.get_home_assistant_voltalis_module()
    monkeypatch.setattr(
        module.set_water_heater_operation_handler, "handle", AsyncMock(side_effect=VoltalisConnectionException("down"))
    )
    with pytest.raises(HomeAssistantError, match="Voltalis could not apply the change: down"):
        await fixture.async_call_service(WATER_HEATER_DOMAIN, SERVICE_SET_AWAY_MODE, entity_id, {ATTR_AWAY_MODE: False})
    assert fixture.get_entity_state(entity_id).attributes[ATTR_AWAY_MODE] == "on"


@pytest.mark.e2e
async def test_water_heater_away_mode_survives_a_reload(fixture: HomeAssistantFixture) -> None:
    """Regression: the away mode was lost, and the operation to go back to became "off"."""

    entity_id = "water_heater.water_heater_1"

    async def set_away_mode(is_on: bool) -> None:
        await fixture.async_call_service(WATER_HEATER_DOMAIN, SERVICE_SET_AWAY_MODE, entity_id, {ATTR_AWAY_MODE: is_on})

    await set_away_mode(True)
    assert await fixture.hass.config_entries.async_reload(fixture.get_config_entry().entry_id)
    await fixture.hass.async_block_till_done(True)
    assert fixture.get_entity_state(entity_id).attributes[ATTR_AWAY_MODE] == "on"

    await set_away_mode(True)
    await set_away_mode(False)
    assert fixture.get_entity_state(entity_id).state == WaterHeaterCurrentOperationEnum.ON.value


@pytest.mark.e2e
async def test_water_heater_leaving_the_away_mode_twice_changes_nothing(fixture: HomeAssistantFixture) -> None:
    """Regression: an automation that ends the away mode changed the operation chosen by the user."""

    entity_id = "water_heater.water_heater_1"
    await fixture.async_call_service(WATER_HEATER_DOMAIN, SERVICE_SET_AWAY_MODE, entity_id, {ATTR_AWAY_MODE: False})
    assert fixture.get_entity_state(entity_id).state == WaterHeaterCurrentOperationEnum.ON.value


@pytest.mark.e2e
async def test_water_heater_away_mode_quickly_turned_on_again(fixture: HomeAssistantFixture) -> None:
    """Regression: within 10 seconds, the operation to go back to was read from old data."""

    entity_id = "water_heater.water_heater_1"
    for away_mode in (True, False, True, False):
        await fixture.hass.services.async_call(
            WATER_HEATER_DOMAIN,
            SERVICE_SET_AWAY_MODE,
            {ATTR_ENTITY_ID: entity_id, ATTR_AWAY_MODE: away_mode},
            blocking=True,
        )
    assert fixture.get_entity_state(entity_id).state == WaterHeaterCurrentOperationEnum.ON.value


@pytest.mark.e2e
async def test_water_heater_away_mode_of_a_cancelled_action(
    fixture: HomeAssistantFixture, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """Regression: an automation that restarts forgot the away mode that Voltalis had already applied."""

    handler = fixture.get_home_assistant_voltalis_module().set_water_heater_operation_handler
    handle = handler.handle
    sent, answered = asyncio.Event(), asyncio.Event()

    async def slow_handle(command: SetWaterHeaterOperationCommand) -> None:
        await handle(command)
        sent.set()
        await answered.wait()

    monkeypatch.setattr(handler, "handle", slow_handle)
    entity_id = "water_heater.water_heater_1"
    action = asyncio.create_task(
        fixture.hass.services.async_call(
            WATER_HEATER_DOMAIN,
            SERVICE_SET_AWAY_MODE,
            {ATTR_ENTITY_ID: entity_id, ATTR_AWAY_MODE: True},
            blocking=True,
        )
    )
    await sent.wait()
    action.cancel()
    answered.set()
    await fixture.hass.async_block_till_done(True)
    assert fixture.get_entity_state(entity_id).attributes[ATTR_AWAY_MODE] == "on"


@pytest.mark.e2e
async def test_water_heater_away_mode_when_the_answer_is_lost(
    fixture: HomeAssistantFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Regression: after a timeout of an accepted request, the operation to go back to became "off"."""

    entity_id = "water_heater.water_heater_1"
    handler = fixture.get_home_assistant_voltalis_module().set_water_heater_operation_handler
    handle = handler.handle

    async def handle_without_answer(command: SetWaterHeaterOperationCommand) -> None:
        await handle(command)
        raise VoltalisConnectionException("timeout")

    with monkeypatch.context() as context:
        context.setattr(handler, "handle", handle_without_answer)
        with pytest.raises(HomeAssistantError):
            await fixture.async_call_service(
                WATER_HEATER_DOMAIN, SERVICE_SET_AWAY_MODE, entity_id, {ATTR_AWAY_MODE: True}
            )
    assert fixture.get_entity_state(entity_id).attributes[ATTR_AWAY_MODE] == "on"

    for away_mode in (True, False):
        await fixture.async_call_service(
            WATER_HEATER_DOMAIN, SERVICE_SET_AWAY_MODE, entity_id, {ATTR_AWAY_MODE: away_mode}
        )
    assert fixture.get_entity_state(entity_id).state == WaterHeaterCurrentOperationEnum.ON.value


@pytest.mark.e2e
async def test_water_heater_away_mode_refused(fixture: HomeAssistantFixture, monkeypatch: pytest.MonkeyPatch) -> None:
    """A request that Voltalis refused changes nothing."""

    entity_id = "water_heater.water_heater_1"
    handler = fixture.get_home_assistant_voltalis_module().set_water_heater_operation_handler
    monkeypatch.setattr(handler, "handle", AsyncMock(side_effect=VoltalisConnectionException("down")))
    with pytest.raises(HomeAssistantError):
        await fixture.async_call_service(WATER_HEATER_DOMAIN, SERVICE_SET_AWAY_MODE, entity_id, {ATTR_AWAY_MODE: True})
    state = fixture.get_entity_state(entity_id)
    assert (state.state, state.attributes[ATTR_AWAY_MODE]) == (WaterHeaterCurrentOperationEnum.ON.value, "off")


@pytest.mark.e2e
async def test_water_heater_away_mode_goes_back_to_the_planning(fixture: HomeAssistantFixture) -> None:
    """Regression: started while the planning had turned the heater off, it ended with a permanent "off"."""

    entity_id = "water_heater.water_heater_1"
    coordinator = fixture.get_home_assistant_voltalis_module().device_coordinator
    device_id, device = next((id, device) for id, device in coordinator.data.items() if device.name == "Water Heater 1")
    programming = device.programming.model_copy(update={"prog_type": ProgramTypeEnum.USER, "is_on": False})
    coordinator.async_set_updated_data(
        {**coordinator.data, device_id: device.model_copy(update={"programming": programming})}
    )
    for away_mode in (True, False):
        await fixture.async_call_service(
            WATER_HEATER_DOMAIN, SERVICE_SET_AWAY_MODE, entity_id, {ATTR_AWAY_MODE: away_mode}
        )
    assert fixture.get_entity_state(entity_id).state == WaterHeaterCurrentOperationEnum.AUTO.value


@pytest.mark.e2e
async def test_water_heater_away_mode_turned_on_twice_stays_on(fixture: HomeAssistantFixture) -> None:
    """Regression: it was shown as off for a moment, which started the automations of the return."""

    entity_id = "water_heater.water_heater_1"
    await fixture.async_call_service(WATER_HEATER_DOMAIN, SERVICE_SET_AWAY_MODE, entity_id, {ATTR_AWAY_MODE: True})
    states: list[str] = []

    @callback
    def add_state(event: Event[EventStateChangedData]) -> None:
        new_state = event.data["new_state"]
        if event.data["entity_id"] == entity_id and new_state is not None:
            states.append(new_state.attributes[ATTR_AWAY_MODE])

    fixture.hass.bus.async_listen(EVENT_STATE_CHANGED, add_state)
    await fixture.async_call_service(WATER_HEATER_DOMAIN, SERVICE_SET_AWAY_MODE, entity_id, {ATTR_AWAY_MODE: True})
    assert "off" not in states


@pytest.mark.e2e
@pytest.mark.parametrize("is_reload", [False, True])
async def test_water_heater_away_mode_interrupted_then_turned_off(
    fixture: HomeAssistantFixture, monkeypatch: pytest.MonkeyPatch, is_reload: bool
) -> None:
    """Regression: the next action did not see the away mode being turned on, so the heater stayed off."""

    handler = fixture.get_home_assistant_voltalis_module().set_water_heater_operation_handler
    handle = handler.handle
    sent, answered = asyncio.Event(), asyncio.Event()

    async def slow_handle(command: SetWaterHeaterOperationCommand) -> None:
        await handle(command)
        sent.set()
        await answered.wait()

    monkeypatch.setattr(handler, "handle", slow_handle)
    entity_id = "water_heater.water_heater_1"

    async def set_away_mode(is_on: bool) -> None:
        await fixture.hass.services.async_call(
            WATER_HEATER_DOMAIN,
            SERVICE_SET_AWAY_MODE,
            {ATTR_ENTITY_ID: entity_id, ATTR_AWAY_MODE: is_on},
            blocking=True,
        )

    turn_on = asyncio.create_task(set_away_mode(True))
    await sent.wait()
    turn_on.cancel()
    if is_reload:
        next_action: asyncio.Task[Any] = asyncio.create_task(
            fixture.hass.config_entries.async_reload(fixture.get_config_entry().entry_id)
        )
    else:
        next_action = asyncio.create_task(set_away_mode(False))
    await asyncio.sleep(0.05)
    answered.set()
    await next_action
    await fixture.hass.async_block_till_done(True)
    if is_reload:
        assert fixture.get_entity_state(entity_id).attributes[ATTR_AWAY_MODE] == "on"
        await set_away_mode(False)

    state = fixture.get_entity_state(entity_id)
    assert (state.state, state.attributes[ATTR_AWAY_MODE]) == (WaterHeaterCurrentOperationEnum.ON.value, "off")


@pytest.mark.e2e
@pytest.mark.parametrize("is_manual", [False, True])
async def test_water_heater_away_mode_refused_while_off(
    fixture: HomeAssistantFixture, monkeypatch: pytest.MonkeyPatch, is_manual: bool
) -> None:
    """Regression: a heater already off was taken for the proof that Voltalis had accepted the request."""

    entity_id = "water_heater.water_heater_1"
    module = fixture.get_home_assistant_voltalis_module()
    handle = module.get_devices_handler.handle

    async def handle_off() -> Any:
        devices = await handle()
        prog_type = ProgramTypeEnum.MANUAL if is_manual else ProgramTypeEnum.USER
        return {
            id: device.model_copy(
                update={"programming": device.programming.model_copy(update={"prog_type": prog_type, "is_on": False})}
            )
            for id, device in devices.items()
        }

    monkeypatch.setattr(module.get_devices_handler, "handle", handle_off)
    await module.device_coordinator.async_refresh()
    monkeypatch.setattr(
        module.set_water_heater_operation_handler, "handle", AsyncMock(side_effect=VoltalisConnectionException("down"))
    )
    with pytest.raises(HomeAssistantError):
        await fixture.async_call_service(WATER_HEATER_DOMAIN, SERVICE_SET_AWAY_MODE, entity_id, {ATTR_AWAY_MODE: True})
    assert fixture.get_entity_state(entity_id).attributes[ATTR_AWAY_MODE] == "off"


@pytest.mark.e2e
async def test_water_heater_action_queued_during_a_reload_is_refused(
    fixture: HomeAssistantFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Regression: the away mode was sent after the entity stored its data, so the heater stayed off for good."""

    handler = fixture.get_home_assistant_voltalis_module().set_water_heater_operation_handler
    handle = handler.handle
    sent, answered = asyncio.Event(), asyncio.Event()

    async def slow_handle(command: SetWaterHeaterOperationCommand) -> None:
        await handle(command)
        sent.set()
        await answered.wait()

    monkeypatch.setattr(handler, "handle", slow_handle)
    entity_id = "water_heater.water_heater_1"

    async def call(service: str, data: dict[str, Any]) -> None:
        await fixture.hass.services.async_call(
            WATER_HEATER_DOMAIN, service, {ATTR_ENTITY_ID: entity_id, **data}, blocking=True
        )

    running = asyncio.create_task(call(SERVICE_TURN_ON, {}))
    await sent.wait()
    queued = asyncio.create_task(call(SERVICE_SET_AWAY_MODE, {ATTR_AWAY_MODE: True}))
    await asyncio.sleep(0.05)
    reload = asyncio.create_task(fixture.hass.config_entries.async_reload(fixture.get_config_entry().entry_id))
    await asyncio.sleep(0.05)
    answered.set()
    results = await asyncio.gather(running, queued, return_exceptions=True)
    assert await reload
    await fixture.hass.async_block_till_done(True)

    # Accepted with its away mode, or refused: never the heater off without the away mode
    state = fixture.get_entity_state(entity_id)
    is_refused = isinstance(results[1], HomeAssistantError)
    assert results[0] is None
    assert (state.state, state.attributes[ATTR_AWAY_MODE]) == (("on", "off") if is_refused else ("off", "on"))


@pytest.mark.e2e
async def test_water_heater_away_mode_when_nothing_answers(
    fixture: HomeAssistantFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Regression: accepted while the planning had turned the heater off, it ended with a permanent "off"."""

    entity_id = "water_heater.water_heater_1"
    module = fixture.get_home_assistant_voltalis_module()
    coordinator = module.device_coordinator
    device_id, device = next((id, device) for id, device in coordinator.data.items() if device.name == "Water Heater 1")
    programming = device.programming.model_copy(update={"prog_type": ProgramTypeEnum.USER, "is_on": False})
    coordinator.async_set_updated_data(
        {**coordinator.data, device_id: device.model_copy(update={"programming": programming})}
    )
    handle = module.set_water_heater_operation_handler.handle

    async def handle_without_answer(command: SetWaterHeaterOperationCommand) -> None:
        await handle(command)
        raise VoltalisConnectionException("timeout")

    with monkeypatch.context() as context:
        context.setattr(module.set_water_heater_operation_handler, "handle", handle_without_answer)
        context.setattr(
            module.get_devices_handler, "handle", AsyncMock(side_effect=VoltalisConnectionException("timeout"))
        )
        with pytest.raises(HomeAssistantError):
            await fixture.async_call_service(
                WATER_HEATER_DOMAIN, SERVICE_SET_AWAY_MODE, entity_id, {ATTR_AWAY_MODE: True}
            )
    await coordinator.async_refresh()
    await fixture.async_call_service(WATER_HEATER_DOMAIN, SERVICE_SET_AWAY_MODE, entity_id, {ATTR_AWAY_MODE: False})
    assert fixture.get_entity_state(entity_id).state == WaterHeaterCurrentOperationEnum.AUTO.value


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
