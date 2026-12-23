from datetime import datetime

from homeassistant.components.button import ButtonEntity
from homeassistant.core import CALLBACK_TYPE, callback
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers.event import async_track_point_in_utc_time
from homeassistant.util import dt as dt_util
from propcache.api import cached_property

from custom_components.voltalis.apps.home_assistant.entities.base_entities.voltalis_system_entity import (
    VoltalisSystemEntity,
)
from custom_components.voltalis.apps.home_assistant.entities.config_entry_data import VoltalisConfigEntry
from custom_components.voltalis.const import DOMAIN
from custom_components.voltalis.lib.domain.shared.exceptions import (
    VoltalisStopModulationCooldownException,
    VoltalisStopModulationException,
)


class VoltalisSystemStopLoadSheddingButton(VoltalisSystemEntity, ButtonEntity):  # pyright: ignore[reportIncompatibleVariableOverride]
    """
    Button that stops the load shedding, like "Annuler une modulation en cours" in MyVoltalis.
    It is unavailable (greyed out) until the load shedding can be stopped again.
    """

    _attr_translation_key = "system_stop_load_shedding"
    _attr_icon = "mdi:transmission-tower-off"

    def __init__(self, entry: VoltalisConfigEntry) -> None:
        """Initialize the button entity."""

        # The button reads no data: the coordinator only tells whether Voltalis is reachable
        super().__init__(entry, entry.runtime_data.voltalis_home_assistant_module.programs_coordinator)
        self._cancel_timer: CALLBACK_TYPE | None = None

    async def async_added_to_hass(self) -> None:
        """Follow the date from which the button can be used again."""

        await super().async_added_to_hass()
        self.async_on_remove(self._voltalis_module.stop_modulation_manager.async_add_listener(self._handle_update))
        self.async_on_remove(self._async_cancel_timer)
        self._async_start_timer()

    @cached_property
    def available(self) -> bool:  # pyright: ignore[reportIncompatibleMethodOverride]
        """Return if the button can be used."""

        available_at = self._voltalis_module.stop_modulation_manager.available_at
        is_blocked = available_at is not None and dt_util.utcnow() < available_at
        return super().available and not is_blocked

    @callback
    def _handle_update(self) -> None:
        self._async_start_timer()
        self._async_write_availability()

    @callback
    def _async_write_availability(self, _now: datetime | None = None) -> None:
        self.__dict__.pop("available", None)
        self.async_write_ha_state()

    @callback
    def _async_start_timer(self) -> None:
        """Enable the button again on time, without waiting for the next refresh of the coordinator."""

        self._async_cancel_timer()
        available_at = self._voltalis_module.stop_modulation_manager.available_at
        if available_at is not None and dt_util.utcnow() < available_at:
            self._cancel_timer = async_track_point_in_utc_time(self.hass, self._async_write_availability, available_at)

    @callback
    def _async_cancel_timer(self) -> None:
        if self._cancel_timer is not None:
            self._cancel_timer()
            self._cancel_timer = None

    async def async_press(self) -> None:
        """Stop the load shedding."""

        # Home Assistant ignores a press on an unavailable button: the early press error only happens when several
        # presses are sent at the same time
        try:
            await self._voltalis_module.stop_modulation_manager.async_stop_modulation()
        except VoltalisStopModulationException as err:
            is_too_early = isinstance(err, VoltalisStopModulationCooldownException)
            error_type = ServiceValidationError if is_too_early else HomeAssistantError
            raise error_type(
                translation_domain=DOMAIN,
                translation_key="stop_load_shedding_too_early" if is_too_early else "stop_load_shedding_failed",
                translation_placeholders={
                    "available_at": dt_util.as_local(err.available_at).strftime("%Y-%m-%d %H:%M"),
                },
            ) from err
