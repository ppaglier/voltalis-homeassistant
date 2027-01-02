import asyncio
from collections.abc import Iterable

from homeassistant.components.select import SelectEntity
from homeassistant.core import callback
from homeassistant.exceptions import ServiceValidationError
from propcache.api import cached_property

from custom_components.voltalis.apps.home_assistant.entities.base_entities.voltalis_system_entity import (
    VoltalisSystemEntity,
)
from custom_components.voltalis.apps.home_assistant.entities.config_entry_data import VoltalisConfigEntry
from custom_components.voltalis.const import DOMAIN
from custom_components.voltalis.lib.domain.programs_management.programs.program import Program


class VoltalisSystemProgramSelect(VoltalisSystemEntity, SelectEntity):  # pyright: ignore[reportIncompatibleVariableOverride]
    """Select entity for Voltalis system programs."""

    _attr_translation_key = "system_program"
    _attr_icon = "mdi:calendar-clock"

    __none_program_option = "internal_program-none"

    def __init__(self, entry: VoltalisConfigEntry) -> None:
        """Initialize the program select entity."""

        super().__init__(entry, entry.runtime_data.voltalis_home_assistant_module.programs_coordinator)
        self.__change_lock = asyncio.Lock()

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
            programs[self.__get_option(program, data.values())] = program

        return programs

    @staticmethod
    def __get_option(program: Program, programs: Iterable[Program]) -> str:
        """Option of a program: its name, followed by its id if an older program already has this name."""

        first_id = min(other.id for other in programs if other.name == program.name)
        return program.name if program.id == first_id else f"{program.name} (#{program.id})"

    def _get_program_by_name(self, name: str) -> Program | None:
        """Get a program by its name."""
        if name == self.__none_program_option:
            return None

        return self.__programs.get(name, None)

    @cached_property
    def options(self) -> list[str]:
        """Return the list of available program options."""
        return list(self.__programs.keys())

    @callback
    def _handle_coordinator_update(self) -> None:
        """Handle updated data from the coordinator."""

        self._attr_current_option = next(
            (option for option, program in self.__programs.items() if program and program.enabled),
            self.__none_program_option,
        )
        # The base class invalidates cached properties (availability, options), then writes the state
        super()._handle_coordinator_update()

    async def async_select_option(self, option: str) -> None:
        """Change the selected program mode."""

        # Until its end: between its two requests, the site has no program at all
        await self._voltalis_module.running_actions.async_run(self.__async_select_option(option))

    async def __async_select_option(self, option: str) -> None:
        # A cancelled change goes on: the next one must know which program it enabled
        async with self.__change_lock:
            new_program = self._get_program_by_name(option)
            if new_program is None and option != self.__none_program_option:
                # Renamed or deleted at Voltalis during the wait: it must not be taken for "no program"
                raise ServiceValidationError(
                    translation_domain=DOMAIN,
                    translation_key="program_not_found",
                    translation_placeholders={"program": option},
                )
            async with self._async_voltalis_action():
                await self._voltalis_module.set_program_handler.handle(
                    new_program=new_program,
                    enabled_programs=[program for program in self.coordinator.data.values() if program.enabled],
                )
