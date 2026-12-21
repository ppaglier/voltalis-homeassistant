from homeassistant.components.select import SelectEntity
from homeassistant.core import callback
from propcache.api import cached_property

from custom_components.voltalis.apps.home_assistant.entities.base_entities.voltalis_system_entity import (
    VoltalisSystemEntity,
)
from custom_components.voltalis.apps.home_assistant.entities.config_entry_data import VoltalisConfigEntry
from custom_components.voltalis.lib.domain.programs_management.programs.program import Program


class VoltalisSystemProgramSelect(VoltalisSystemEntity, SelectEntity):  # pyright: ignore[reportIncompatibleVariableOverride]
    """Select entity for Voltalis system programs."""

    _attr_translation_key = "system_program"
    _attr_icon = "mdi:calendar-clock"

    __none_program_option = "internal_program-none"

    def __init__(self, entry: VoltalisConfigEntry) -> None:
        """Initialize the program select entity."""

        super().__init__(entry, entry.runtime_data.voltalis_home_assistant_module.programs_coordinator)

    # ------------------------------------------------------------------
    # Availability handling
    # ------------------------------------------------------------------
    @cached_property
    def available(self) -> bool:  # pyright: ignore[reportIncompatibleMethodOverride]
        """Return if entity is available."""
        data = self.coordinator.data
        return data is not None and self.coordinator.last_update_success

    @property
    def __programs(self) -> dict[str, Program | None]:
        """Get the available programs mapped by their name."""
        data = self._voltalis_module.programs_coordinator.data
        if data is None:
            return {}

        programs: dict[str, Program | None] = {
            self.__none_program_option: None,
        }
        for program in data.values():
            if program.name not in programs:
                programs[program.name] = program

        return programs

    def _get_program_by_name(self, name: str) -> Program | None:
        """Get a program by its name."""
        if name == self.__none_program_option:
            return None

        return self.__programs.get(name, None)

    @property
    def _current_program(self) -> Program | None:
        """Get the currently selected program."""
        if self.current_option is None:
            return None
        return self._get_program_by_name(self.current_option)

    @cached_property
    def options(self) -> list[str]:
        """Return the list of available program options."""
        return list(self.__programs.keys())

    @callback
    def _handle_coordinator_update(self) -> None:
        """Handle updated data from the coordinator."""

        enabled_programs = [program for program in self.__programs.values() if program and program.enabled]
        if len(enabled_programs) > 0:
            if len(enabled_programs) > 1:
                self._voltalis_module.logger.warning("More than one program is enabled (%s)", enabled_programs)
            self._attr_current_option = enabled_programs[0].name
        else:
            self._attr_current_option = self.__none_program_option
        # The base class invalidates cached properties (availability, options), then writes the state
        super()._handle_coordinator_update()

    async def async_select_option(self, option: str) -> None:
        """Change the selected program mode."""

        old_program = self._current_program
        new_program = self._get_program_by_name(option)

        if old_program and new_program and old_program.id == new_program.id:
            return

        await self._voltalis_module.set_program_handler.handle(
            new_program=new_program,
            old_program=old_program,
        )

        self._attr_current_option = new_program.name if new_program else self.__none_program_option
        await self.coordinator.async_request_refresh()
