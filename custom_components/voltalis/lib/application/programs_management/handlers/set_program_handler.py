from custom_components.voltalis.lib.domain.programs_management.programs.program import Program
from custom_components.voltalis.lib.domain.shared.providers.voltalis_provider import VoltalisProvider


class SetProgramHandler:
    """Handler to set the program."""

    def __init__(
        self,
        *,
        voltalis_provider: VoltalisProvider,
    ):
        self.__voltalis_provider = voltalis_provider

    async def handle(
        self,
        *,
        new_program: Program | None,
        enabled_programs: list[Program],
    ) -> None:
        """Handle the request to set the program: it becomes the only enabled one (None: no program is enabled)."""

        for program in enabled_programs:
            if new_program is None or program.id != new_program.id:
                program.enabled = False
                await self.__voltalis_provider.toggle_program(program)

        if new_program is not None and not new_program.enabled:
            new_program.enabled = True
            await self.__voltalis_provider.toggle_program(new_program)
