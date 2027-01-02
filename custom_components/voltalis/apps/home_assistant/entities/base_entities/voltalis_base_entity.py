from typing import Any

from homeassistant.helpers.update_coordinator import CoordinatorEntity
from propcache.api import cached_property

from custom_components.voltalis.apps.home_assistant.coordinators.base import BaseVoltalisCoordinator
from custom_components.voltalis.apps.home_assistant.entities.config_entry_data import VoltalisConfigEntry


class VoltalisBaseEntity(CoordinatorEntity[BaseVoltalisCoordinator[dict[int, Any]]]):
    """Base class for all Voltalis entities."""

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
