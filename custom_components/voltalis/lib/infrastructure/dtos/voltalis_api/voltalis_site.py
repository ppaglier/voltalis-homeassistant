from typing import Annotated

from pydantic import Field, field_validator

from custom_components.voltalis.lib.domain.shared.custom_model import CustomModel


class VoltalisSiteDto(CustomModel):
    """Class to represent a Voltalis site as returned by /api/account/me"""

    id: str
    name: str | None = None
    address: str | None = None
    postal_code: Annotated[str | None, Field(alias="postalCode")] = None
    city: str | None = None
    default: bool = False

    @field_validator("id", mode="before")
    @classmethod
    def _id_to_str(cls, value: object) -> str:
        if value is None:
            raise ValueError("A site must have an id")
        return str(value)

    @property
    def label(self) -> str:
        """Human readable label of the site (sites may share the same address, so the id is always included)."""

        if self.name:
            base = self.name
        else:
            parts = [part for part in (self.address, self.city) if part]
            base = ", ".join(parts) if parts else "Voltalis"
        return f"{base} (#{self.id})"
