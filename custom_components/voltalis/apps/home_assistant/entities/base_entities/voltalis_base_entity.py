from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from propcache.api import cached_property

from custom_components.voltalis.apps.home_assistant.coordinators.base import BaseVoltalisCoordinator
from custom_components.voltalis.apps.home_assistant.entities.config_entry_data import VoltalisConfigEntry
from custom_components.voltalis.const import DOMAIN
from custom_components.voltalis.lib.domain.shared.exceptions import VoltalisException, VoltalisManualSettingException


class VoltalisBaseEntity(CoordinatorEntity[BaseVoltalisCoordinator[dict[int, Any]]]):
    """Base class for all Voltalis entities."""

    # Translation used for the entity ID, when it must not follow the displayed name
    _object_id_translation_key: str | None = None

    def __init__(
        self,
        entry: VoltalisConfigEntry,
        coordinator: BaseVoltalisCoordinator[dict[int, Any]],
    ) -> None:
        """Initialize the base entity."""
        super().__init__(coordinator)
        self._voltalis_module = entry.runtime_data.voltalis_home_assistant_module
        self._entry = entry

        if not self._attr_translation_key:
            raise ValueError("Unique ID suffix must be defined in subclass.")

    async def async_added_to_hass(self) -> None:
        """Show the data that the coordinator already has, without waiting for its next update."""

        await super().async_added_to_hass()
        if self.coordinator.data is not None:
            self._handle_coordinator_update()

    @asynccontextmanager
    async def _async_voltalis_action(self, *, error_key: str = "action_failed") -> AsyncIterator[None]:
        """
        Run the handlers of an action: show their errors to the user, then refresh the data.
        The error key is the translation of their errors, for an action that changes nothing in Voltalis.
        """

        try:
            yield
        except VoltalisManualSettingException as err:
            raise HomeAssistantError(translation_domain=DOMAIN, translation_key="manual_setting_not_supported") from err
        except VoltalisException as err:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key=error_key,
                translation_placeholders={"error": str(err)},
            ) from err
        finally:
            # Also after a failure: Voltalis may have accepted the change, or a part of it.
            # At once (async_request_refresh can wait 10 seconds): the next action is built from these data
            # Until its end: a cancelled refresh makes every entity unavailable, and Home Assistant skips their actions
            if not self._voltalis_module.running_actions.is_closed:
                await self._voltalis_module.running_actions.async_run(self.coordinator.async_refresh())

    @property
    def suggested_object_id(self) -> str | None:
        """Return the end of the entity ID, in the language of Home Assistant."""

        if self._object_id_translation_key is not None:
            key = f"component.{DOMAIN}.entity.{self.platform_data.domain}.{self._object_id_translation_key}.name"
            if name := self.platform_data.object_id_platform_translations.get(key):
                return name
        return super().suggested_object_id

    @property
    def unique_internal_name(self) -> str:
        """Return a unique internal name for the entity."""
        raise NotImplementedError()

    # ------------------------------------------------------------------
    # Availability handling
    # ------------------------------------------------------------------
    def _is_available_from_data(self, data: Any) -> bool:
        """Check if entity is available based on entity data.
        This method should be implemented by subclasses.
        """
        raise NotImplementedError()

    def _handle_coordinator_update(self) -> None:
        """Handle updated data from the coordinator."""

        # Invalidate cached properties to ensure they are recalculated on the next access
        cls = self.__class__
        for attr_name in dir(cls):
            if isinstance(getattr(cls, attr_name, None), cached_property):
                self.__dict__.pop(attr_name, None)  # pyright: ignore[reportAttributeAccessIssue]

        super()._handle_coordinator_update()
