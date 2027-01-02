"""E2E tests for the Voltalis button platform."""

import asyncio
import gc
from collections.abc import AsyncGenerator
from datetime import timedelta
from unittest.mock import AsyncMock

import pytest
from freezegun.api import FrozenDateTimeFactory
from homeassistant.components.button.const import DOMAIN as BUTTON_DOMAIN
from homeassistant.components.button.const import SERVICE_PRESS
from homeassistant.const import STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import entity_registry
from homeassistant.util import dt as dt_util
from pytest_homeassistant.common import async_fire_time_changed

from custom_components.voltalis.apps.home_assistant.tests.home_assistant_fixture import HomeAssistantFixture
from custom_components.voltalis.lib.domain.shared.exceptions import VoltalisConnectionException
from custom_components.voltalis.lib.infrastructure.providers.voltalis_provider_voltalis_api import (
    VoltalisProviderVoltalisApi,
)

BUTTON = "button.voltalis_pause_load_shedding_6_h"
CAPTURE_BUTTON = "button.voltalis_record_load_shedding_data"
SENSOR = "sensor.voltalis_load_shedding_pause_available_from"


def _get_stop_count(fixture: HomeAssistantFixture) -> int:
    paths = fixture.voltalis_server.get_requested_paths()
    return sum(path.endswith("/consumption/stopmodulation") for path in paths)


def _get_remaining_time(fixture: HomeAssistantFixture) -> timedelta:
    available_at = dt_util.parse_datetime(fixture.get_entity_state(SENSOR).state, raise_on_error=True)
    return available_at - dt_util.utcnow()


async def _async_set_log_level(fixture: HomeAssistantFixture, log_level: str) -> None:
    entry = fixture.get_config_entry()
    options_result = await fixture.hass.config_entries.options.async_init(entry.entry_id)
    await fixture.hass.config_entries.options.async_configure(
        options_result["flow_id"], user_input={**entry.options, "log_level": log_level}
    )
    await fixture.hass.async_block_till_done(True)


@pytest.mark.e2e
async def test_capture_button_only_exists_at_debug_level(fixture: HomeAssistantFixture) -> None:
    """The button follows the log level option of the entry, and leaves nothing behind."""

    ent_reg = entity_registry.async_get(fixture.hass)
    assert ent_reg.async_get(CAPTURE_BUTTON) is None

    await _async_set_log_level(fixture, "debug")
    assert fixture.get_entity_state(CAPTURE_BUTTON).state != STATE_UNAVAILABLE
    assert fixture.get_entity_state(BUTTON).state != STATE_UNAVAILABLE

    await _async_set_log_level(fixture, "info")
    assert fixture.hass.states.get(CAPTURE_BUTTON) is None
    assert ent_reg.async_get(CAPTURE_BUTTON) is None
    assert fixture.get_entity_state(BUTTON).state != STATE_UNAVAILABLE


@pytest.mark.e2e
async def test_button_stops_load_shedding_once_per_cooldown(fixture: HomeAssistantFixture) -> None:
    """The button is then unavailable, and sends nothing to Voltalis. The sensor gives the date of the next press."""

    assert fixture.get_entity_state(SENSOR).state == STATE_UNKNOWN

    await fixture.async_call_service(BUTTON_DOMAIN, SERVICE_PRESS, BUTTON)

    assert _get_stop_count(fixture) == 1
    assert timedelta(hours=11, minutes=59) < _get_remaining_time(fixture) <= timedelta(hours=12)

    assert fixture.get_entity_state(BUTTON).state == STATE_UNAVAILABLE

    await fixture.async_call_service(BUTTON_DOMAIN, SERVICE_PRESS, BUTTON)
    assert _get_stop_count(fixture) == 1


@pytest.mark.e2e
async def test_button_is_enabled_again_after_the_cooldown(
    fixture: HomeAssistantFixture, freezer: FrozenDateTimeFactory
) -> None:
    """The button becomes available on time, on its own."""

    await fixture.async_call_service(BUTTON_DOMAIN, SERVICE_PRESS, BUTTON)

    freezer.tick(timedelta(hours=12, seconds=1))
    async_fire_time_changed(fixture.hass)
    await fixture.hass.async_block_till_done(True)
    assert fixture.get_entity_state(BUTTON).state != STATE_UNAVAILABLE

    await fixture.async_call_service(BUTTON_DOMAIN, SERVICE_PRESS, BUTTON)
    assert _get_stop_count(fixture) == 2


@pytest.mark.e2e
async def test_simultaneous_presses_stop_once(fixture: HomeAssistantFixture) -> None:
    """Presses sent before the button becomes unavailable are refused, except the first one."""

    results = await asyncio.gather(
        *(fixture.async_call_service(BUTTON_DOMAIN, SERVICE_PRESS, BUTTON) for _ in range(2)),
        return_exceptions=True,
    )

    errors = [result for result in results if result is not None]
    assert len(errors) == 1
    assert isinstance(errors[0], ServiceValidationError)
    assert errors[0].translation_key == "stop_load_shedding_too_early"
    assert _get_stop_count(fixture) == 1


@pytest.mark.e2e
async def test_cooldown_survives_a_reload(fixture: HomeAssistantFixture) -> None:
    """Reloading the entry does not give an extra stop."""

    await fixture.async_call_service(BUTTON_DOMAIN, SERVICE_PRESS, BUTTON)
    available_at = fixture.get_entity_state(SENSOR).state

    assert await fixture.hass.config_entries.async_reload(fixture.get_config_entry().entry_id)
    await fixture.hass.async_block_till_done(True)

    assert fixture.get_entity_state(SENSOR).state == available_at
    assert fixture.get_entity_state(BUTTON).state == STATE_UNAVAILABLE
    await fixture.async_call_service(BUTTON_DOMAIN, SERVICE_PRESS, BUTTON)
    assert _get_stop_count(fixture) == 1


@pytest.mark.e2e
async def test_button_failure(fixture: HomeAssistantFixture) -> None:
    """A failed stop can only be tried again a few minutes later."""

    fixture.voltalis_server.given_stop_modulation(status_code=503)

    with pytest.raises(HomeAssistantError) as error:
        await fixture.async_call_service(BUTTON_DOMAIN, SERVICE_PRESS, BUTTON)

    assert error.value.translation_key == "stop_load_shedding_failed"
    assert timedelta(minutes=4) < _get_remaining_time(fixture) <= timedelta(minutes=5)

    assert fixture.get_entity_state(BUTTON).state == STATE_UNAVAILABLE
    await fixture.async_call_service(BUTTON_DOMAIN, SERVICE_PRESS, BUTTON)
    assert _get_stop_count(fixture) == 1


@pytest.mark.e2e
@pytest.mark.parametrize("is_reload", [False, True])
async def test_an_interrupted_press_still_counts(
    fixture: HomeAssistantFixture, monkeypatch: pytest.MonkeyPatch, is_reload: bool
) -> None:
    """Regression: a restarted automation or a reload forgot the stop already sent, so another one was possible."""

    module = fixture.get_home_assistant_voltalis_module()
    stop_sent = asyncio.Event()
    answer = asyncio.Event()

    async def slow_stop_modulation(_: VoltalisProviderVoltalisApi) -> None:
        stop_sent.set()
        await answer.wait()

    monkeypatch.setattr(VoltalisProviderVoltalisApi, "stop_modulation", slow_stop_modulation)
    press = fixture.hass.async_create_task(module.stop_modulation_manager.async_stop_modulation())
    await stop_sent.wait()

    if is_reload:
        reload = fixture.hass.async_create_task(
            fixture.hass.config_entries.async_reload(fixture.get_config_entry().entry_id)
        )
        await asyncio.sleep(0.05)
        answer.set()
        await press
        assert await reload
    else:
        press.cancel()
        answer.set()
    await fixture.hass.async_block_till_done(True)

    assert _get_remaining_time(fixture) > timedelta(hours=11)
    assert fixture.get_entity_state(BUTTON).state == STATE_UNAVAILABLE


@pytest.mark.e2e
async def test_an_interrupted_press_that_fails_is_not_an_unexpected_error(
    fixture: HomeAssistantFixture, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """The error of an action whose caller is gone is not logged with a stack trace."""

    sent, answered = asyncio.Event(), asyncio.Event()

    async def refuse(_: VoltalisProviderVoltalisApi) -> None:
        sent.set()
        await answered.wait()
        raise VoltalisConnectionException("down")

    monkeypatch.setattr(VoltalisProviderVoltalisApi, "stop_modulation", refuse)
    press = asyncio.create_task(
        fixture.get_home_assistant_voltalis_module().stop_modulation_manager.async_stop_modulation()
    )
    await sent.wait()
    press.cancel()
    answered.set()
    await fixture.hass.async_block_till_done(True)
    gc.collect()

    assert timedelta(0) < _get_remaining_time(fixture) <= timedelta(minutes=5)
    assert not [record for record in caplog.records if record.name in ("homeassistant", "asyncio") and record.exc_info]


@pytest.mark.e2e
@pytest.mark.parametrize("has_answer", [True, False])
async def test_capture_button_tells_when_it_failed(
    fixture: HomeAssistantFixture, monkeypatch: pytest.MonkeyPatch, has_answer: bool
) -> None:
    """Otherwise the user looks for data that are not in the logs."""

    await _async_set_log_level(fixture, "debug")
    capture = AsyncMock(side_effect=None if has_answer else VoltalisConnectionException("down"))
    monkeypatch.setattr(VoltalisProviderVoltalisApi, "capture_load_shedding", capture)

    if has_answer:
        await fixture.async_call_service(BUTTON_DOMAIN, SERVICE_PRESS, CAPTURE_BUTTON)
    else:
        with pytest.raises(HomeAssistantError) as error:
            await fixture.async_call_service(BUTTON_DOMAIN, SERVICE_PRESS, CAPTURE_BUTTON)
        assert error.value.translation_key == "capture_load_shedding_failed"
    capture.assert_awaited_once()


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
