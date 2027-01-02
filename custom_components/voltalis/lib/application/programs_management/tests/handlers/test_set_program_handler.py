import pytest

from custom_components.voltalis.lib.application.programs_management.tests.programs_management_fixture import (
    ProgramsManagementFixture,
)
from custom_components.voltalis.lib.domain.programs_management.programs.program_builder import (
    ProgramBuilder,
)
from custom_components.voltalis.lib.domain.programs_management.programs.program_enum import ProgramTypeEnum
from custom_components.voltalis.lib.domain.shared.exceptions import VoltalisConnectionException


@pytest.mark.unit
async def test_set_program_disables_old_and_enables_new(
    fixture: ProgramsManagementFixture,
) -> None:
    """Test set program handler toggles old and new programs."""

    # Given
    old_program = (
        ProgramBuilder().with_id(1).with_type(ProgramTypeEnum.DEFAULT).with_name("Default").with_enabled(True).build()
    )
    new_program = (
        ProgramBuilder().with_id(2).with_type(ProgramTypeEnum.USER).with_name("User").with_enabled(False).build()
    )
    fixture.given_programs([old_program, new_program])

    # When
    await fixture.set_program_handler.handle(new_program=new_program, enabled_programs=[old_program])

    # Then
    fixture.then_programs_should_be(
        {
            1: ProgramBuilder()
            .with_id(1)
            .with_type(ProgramTypeEnum.DEFAULT)
            .with_name("Default")
            .with_enabled(False)
            .build(),
            2: ProgramBuilder().with_id(2).with_type(ProgramTypeEnum.USER).with_name("User").with_enabled(True).build(),
        }
    )


@pytest.mark.unit
async def test_set_program_allows_new_only(
    fixture: ProgramsManagementFixture,
) -> None:
    """Test set program handler enables new program when no program is enabled."""

    # Given
    new_program = (
        ProgramBuilder().with_id(2).with_type(ProgramTypeEnum.USER).with_name("User").with_enabled(False).build()
    )
    fixture.given_programs([new_program])

    # When
    await fixture.set_program_handler.handle(new_program=new_program, enabled_programs=[])

    # Then
    fixture.then_programs_should_be(
        {
            2: ProgramBuilder().with_id(2).with_type(ProgramTypeEnum.USER).with_name("User").with_enabled(True).build(),
        }
    )


@pytest.mark.unit
@pytest.mark.parametrize(
    "new_program_id,expected_enabled_ids",
    [
        (3, [3]),
        (1, [1]),  # Already enabled, with another one
        (None, []),
    ],
)
async def test_set_program_disables_every_other_program(
    fixture: ProgramsManagementFixture,
    new_program_id: int | None,
    expected_enabled_ids: list[int],
) -> None:
    """Test set program handler leaves no other program enabled, even when several were."""

    # Given
    programs = {
        program_id: ProgramBuilder().with_id(program_id).with_enabled(program_id in [1, 2]).build()
        for program_id in [1, 2, 3]
    }
    fixture.given_programs(list(programs.values()))

    # When
    await fixture.set_program_handler.handle(
        new_program=programs[new_program_id] if new_program_id else None,
        enabled_programs=[programs[1], programs[2]],
    )

    # Then
    fixture.then_programs_should_be(
        {
            program_id: ProgramBuilder().with_id(program_id).with_enabled(program_id in expected_enabled_ids).build()
            for program_id in [1, 2, 3]
        }
    )


@pytest.mark.unit
@pytest.mark.parametrize("unreachable_program_id", [1, 2])
async def test_set_program_can_be_tried_again_after_a_failure(
    fixture: ProgramsManagementFixture,
    unreachable_program_id: int,
) -> None:
    """Test a failed change is not taken for a done one: the same programs are used for the second try."""

    # Given
    programs = {
        program_id: ProgramBuilder().with_id(program_id).with_enabled(program_id == 1).build() for program_id in [1, 2]
    }
    fixture.given_programs(list(programs.values()))

    async def set_program() -> None:
        await fixture.set_program_handler.handle(
            new_program=programs[2],
            enabled_programs=[program for program in programs.values() if program.enabled],
        )

    # When
    fixture.given_unreachable_programs({unreachable_program_id})
    with pytest.raises(VoltalisConnectionException):
        await set_program()
    fixture.given_unreachable_programs(set())
    await set_program()

    # Then
    fixture.then_programs_should_be(
        {
            program_id: ProgramBuilder().with_id(program_id).with_enabled(program_id == 2).build()
            for program_id in [1, 2]
        }
    )


@pytest.mark.unit
async def test_set_program_twice_before_the_next_refresh(fixture: ProgramsManagementFixture) -> None:
    """Test the program enabled by the first change is disabled by the second one, without reading them again."""

    # Given
    programs = {
        program_id: ProgramBuilder().with_id(program_id).with_enabled(program_id == 1).build()
        for program_id in [1, 2, 3]
    }
    fixture.given_programs([program.model_copy() for program in programs.values()])

    # When
    for new_program_id in [2, 3]:
        await fixture.set_program_handler.handle(
            new_program=programs[new_program_id],
            enabled_programs=[program for program in programs.values() if program.enabled],
        )

    # Then
    fixture.then_programs_should_be(
        {
            program_id: ProgramBuilder().with_id(program_id).with_enabled(program_id == 3).build()
            for program_id in [1, 2, 3]
        }
    )


@pytest.fixture
def fixture() -> ProgramsManagementFixture:
    return ProgramsManagementFixture()
