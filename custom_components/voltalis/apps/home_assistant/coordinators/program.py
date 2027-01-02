from datetime import timedelta

from custom_components.voltalis.apps.home_assistant.coordinators.base import BaseVoltalisCoordinator
from custom_components.voltalis.apps.home_assistant.entities.config_entry_data import VoltalisConfigEntry
from custom_components.voltalis.lib.domain.programs_management.programs.program import Program


class VoltalisProgramCoordinator(BaseVoltalisCoordinator[dict[int, Program]]):
    """Coordinator to fetch programs from Voltalis API."""

    def __init__(
        self,
        *,
        entry: VoltalisConfigEntry,
    ) -> None:
        super().__init__(
            "Voltalis Program",
            entry=entry,
            update_interval=timedelta(minutes=1),
        )
        self.__enabled_program_ids: set[int] = set()  # Track the enabled programs for one-shot logging

    async def _get_data(self) -> dict[int, Program]:
        """Fetch updated data from the Voltalis API."""

        # Fetch programs
        result = await self._voltalis_module.get_programs_handler.handle()
        self.__log_multiple_enabled_programs(result)
        return result

    def __log_multiple_enabled_programs(self, programs: dict[int, Program]) -> None:
        """Warn when several programs are enabled, once until they change."""

        enabled_programs = [program for program in programs.values() if program.enabled]
        enabled_program_ids = {program.id for program in enabled_programs}
        if len(enabled_programs) > 1 and enabled_program_ids != self.__enabled_program_ids:
            self.logger.warning("More than one program is enabled (%s)", enabled_programs)
        self.__enabled_program_ids = enabled_program_ids
