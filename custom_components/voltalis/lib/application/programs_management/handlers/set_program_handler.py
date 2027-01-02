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
                await self.__toggle_program(program, enabled=False)

        if new_program is not None and not new_program.enabled:
            await self.__toggle_program(new_program, enabled=True)

    async def __toggle_program(self, program: Program, *, enabled: bool) -> None:
        await self.__voltalis_provider.toggle_program(program.model_copy(update={"enabled": enabled}))
        # Only once Voltalis accepted the change: a failed one can then be tried again
        program.enabled = enabled
