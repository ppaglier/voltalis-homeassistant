import logging

from homeassistant.const import EVENT_LOGGING_CHANGED
from homeassistant.core import Event, HomeAssistant, callback

from custom_components.voltalis.apps.home_assistant.entities.config_entry_data import VoltalisConfigEntry
from custom_components.voltalis.const import CONF_LOG_LEVEL, DEFAULT_LOG_LEVEL, INTEGRATION_LOGGER_NAME, LogLevelEnum

LOG_LEVEL_MAPPING = {
    LogLevelEnum.DEBUG: logging.DEBUG,
    LogLevelEnum.INFO: logging.INFO,
    LogLevelEnum.WARNING: logging.WARNING,
    LogLevelEnum.ERROR: logging.ERROR,
    LogLevelEnum.CRITICAL: logging.CRITICAL,
}


def setup_entry_logger(*, hass: HomeAssistant, entry: VoltalisConfigEntry) -> logging.Logger:
    """
    Return the logger of an entry, at the level of its own log_level option.
    Every log of an entry must go through it: a logger shared by the entries (such as getLogger(__name__)) has a
    single level.

    The integration never sets the level of the parent logger. If it has one, it comes from Home Assistant (the logger
    integration in YAML, its set_level action or the "Enable debug logging" button) and replaces the option.
    """

    parent_logger = logging.getLogger(INTEGRATION_LOGGER_NAME)
    logger = parent_logger.getChild(entry.entry_id)
    option_level = LOG_LEVEL_MAPPING.get(entry.options.get(CONF_LOG_LEVEL, DEFAULT_LOG_LEVEL), logging.INFO)

    @callback
    def apply_level(_event: Event | None = None) -> None:
        # NOTSET: the level of the parent applies
        logger.setLevel(option_level if parent_logger.level == logging.NOTSET else logging.NOTSET)

    apply_level()
    entry.async_on_unload(hass.bus.async_listen(EVENT_LOGGING_CHANGED, apply_level))
    return logger
