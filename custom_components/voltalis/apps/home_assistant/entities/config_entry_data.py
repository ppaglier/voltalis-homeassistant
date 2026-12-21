from typing import TYPE_CHECKING

from homeassistant import config_entries

# Prevent circular import for type checking
if TYPE_CHECKING:
    from custom_components.voltalis.apps.home_assistant.home_assistant_module import VoltalisHomeAssistantModule


class VoltalisConfigEntryData:
    """Config entry for the Voltalis data"""

    def __init__(
        self,
        *,
        voltalis_home_assistant_module: "VoltalisHomeAssistantModule",
        site_id: str,
    ) -> None:
        self.voltalis_home_assistant_module = voltalis_home_assistant_module
        self.site_id = site_id


VoltalisConfigEntry = config_entries.ConfigEntry[VoltalisConfigEntryData]


def get_default_entry_title(*, username: str, site_id: str) -> str:
    """Default title of a config entry: one entry per site, so the site id tells apart the sites of an account."""
    return f"{username} ({site_id})"
