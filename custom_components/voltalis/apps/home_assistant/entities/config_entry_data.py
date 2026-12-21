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
        has_several_sites: bool = False,
    ) -> None:
        self.voltalis_home_assistant_module = voltalis_home_assistant_module
        self.site_id = site_id
        # The account manages several sites: names that would be the same on every site include the site id
        self.has_several_sites = has_several_sites


VoltalisConfigEntry = config_entries.ConfigEntry[VoltalisConfigEntryData]


def get_system_device_name(*, site_id: str, has_several_sites: bool) -> str:
    """Name of the device that holds the site-wide entities, with the site id when the account has several sites."""
    return f"Voltalis ({site_id})" if has_several_sites else "Voltalis"


def get_default_entry_title(*, username: str, site_id: str) -> str:
    """Default title of a config entry: one entry per site, so the site id tells apart the sites of an account."""
    return f"{username} ({site_id})"
