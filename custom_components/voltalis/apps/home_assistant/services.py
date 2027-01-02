import probatio
from homeassistant.components.climate.const import DOMAIN as CLIMATE_DOMAIN
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.service import async_register_platform_entity_service

from custom_components.voltalis.const import CLIMATE_BOOST_DURATION, CLIMATE_MAX_DURATION, DOMAIN

# The upper bound also rejects infinity, which can't be converted to an end date
DURATION_HOURS_VALIDATOR = probatio.All(
    probatio.Coerce(float),
    probatio.Range(min=0, min_included=False, max=CLIMATE_MAX_DURATION),
)


@callback
def async_setup_services(hass: HomeAssistant) -> None:
    """
    Register the service actions of the integration.
    Once, when the integration is set up: Home Assistant can then check the automations that use them, even when no
    entry is loaded.
    """

    async_register_platform_entity_service(
        hass,
        DOMAIN,
        "set_manual_mode",
        entity_domain=CLIMATE_DOMAIN,
        schema={
            probatio.Optional("preset_mode"): cv.string,
            probatio.Optional("temperature"): probatio.Coerce(float),
            probatio.Optional("duration_hours"): probatio.Any(None, DURATION_HOURS_VALIDATOR),
        },
        func="async_service_set_manual_mode",
    )

    async_register_platform_entity_service(
        hass,
        DOMAIN,
        "disable_manual_mode",
        entity_domain=CLIMATE_DOMAIN,
        schema=None,
        func="async_service_disable_manual_mode",
    )

    async_register_platform_entity_service(
        hass,
        DOMAIN,
        "set_quick_boost",
        entity_domain=CLIMATE_DOMAIN,
        schema={
            probatio.Optional("duration_hours", default=CLIMATE_BOOST_DURATION): DURATION_HOURS_VALIDATOR,
            probatio.Optional("temperature"): probatio.Coerce(float),
        },
        func="async_service_set_quick_boost",
    )
