import asyncio
import logging
from datetime import timedelta
from typing import cast

from homeassistant.components import persistent_notification
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed, ConfigEntryNotReady
from homeassistant.helpers import device_registry, entity_registry
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.recorder import DATA_INSTANCE
from homeassistant.helpers.translation import async_get_translations
from pydantic import SecretStr

from custom_components.voltalis.apps.home_assistant.coordinators.base import BaseVoltalisCoordinator
from custom_components.voltalis.apps.home_assistant.coordinators.device import VoltalisDeviceCoordinator
from custom_components.voltalis.apps.home_assistant.coordinators.device_daily_energy import (
    VoltalisDeviceEnergyDailyCoordinator,
)
from custom_components.voltalis.apps.home_assistant.coordinators.device_health import VoltalisDeviceHealthCoordinator
from custom_components.voltalis.apps.home_assistant.coordinators.energy_contract import (
    VoltalisEnergyContractCoordinator,
)
from custom_components.voltalis.apps.home_assistant.coordinators.live_power import VoltalisLivePowerCoordinator
from custom_components.voltalis.apps.home_assistant.coordinators.program import VoltalisProgramCoordinator
from custom_components.voltalis.apps.home_assistant.entities.config_entry_data import (
    VoltalisConfigEntry,
    VoltalisConfigEntryData,
)
from custom_components.voltalis.apps.home_assistant.migrations import energy_migration
from custom_components.voltalis.apps.home_assistant.stats_publishers.energy_statistics import (
    VoltalisEnergyStatisticsPublisher,
)
from custom_components.voltalis.const import (
    CONF_CLIMATE_MAX_TEMP,
    CONF_CLIMATE_MIN_TEMP,
    CONF_DEFAULT_AWAY_TEMP,
    CONF_DEFAULT_COMFORT_TEMP,
    CONF_DEFAULT_ECO_TEMP,
    CONF_DEFAULT_TEMP,
    CONF_DEFAULT_WATER_HEATER_TEMP,
    CONF_LOG_LEVEL,
    DEFAULT_AWAY_TEMP,
    DEFAULT_CLIMATE_MAX_TEMP,
    DEFAULT_CLIMATE_MIN_TEMP,
    DEFAULT_COMFORT_TEMP,
    DEFAULT_ECO_TEMP,
    DEFAULT_LOG_LEVEL,
    DEFAULT_TEMP,
    DEFAULT_WATER_HEATER_TEMP,
    DOMAIN,
    VOLTALIS_API_BASE_URL,
    LogLevelEnum,
)
from custom_components.voltalis.lib.domain.shared.exceptions import VoltalisAuthenticationException
from custom_components.voltalis.lib.domain.shared.providers.http_client import HttpClientException
from custom_components.voltalis.lib.infrastructure.providers.date_provider_real import DateProviderReal
from custom_components.voltalis.lib.infrastructure.providers.voltalis_client_aiohttp import VoltalisClientAiohttp
from custom_components.voltalis.lib.infrastructure.providers.voltalis_provider_voltalis_api import (
    VoltalisProviderVoltalisApi,
)
from custom_components.voltalis.lib.voltalis_module import VoltalisModule, VoltalisModuleConfig


class VoltalisHomeAssistantModule(VoltalisModule):
    """Home Assistant composition root: builds the Voltalis module, coordinators and publishers."""

    PLATFORMS = [
        Platform.SENSOR,
        Platform.SELECT,
        Platform.CLIMATE,
        Platform.WATER_HEATER,
        Platform.SWITCH,
    ]

    def __init__(self) -> None:
        """
        We can't do anything in the constructor,
        as we need to initialize the module asynchronously in async_setup_entry.
        """
        self.energy_statistics_publisher: VoltalisEnergyStatisticsPublisher | None = None
        self.__backfill_task: asyncio.Task[None] | None = None
        self.__backfill_notification_id = "voltalis_statistics_backfill"

    async def async_setup_entry(
        self,
        *,
        hass: HomeAssistant,
        entry: VoltalisConfigEntry,
        backfill_statistics: bool = False,
    ) -> bool:
        """Initialize the module. used in async_setup_entry"""

        # Initialize the module
        self._voltalis_client = VoltalisClientAiohttp(
            session=async_get_clientsession(hass),
            base_url=VOLTALIS_API_BASE_URL,
        )

        # Parent of every module logger (custom_components.voltalis.*), so the log_level option applies everywhere
        logger = logging.getLogger("custom_components.voltalis")

        log_level: LogLevelEnum = entry.options.get(CONF_LOG_LEVEL, DEFAULT_LOG_LEVEL)
        log_level_mapping = {
            LogLevelEnum.DEBUG: logging.DEBUG,
            LogLevelEnum.INFO: logging.INFO,
            LogLevelEnum.WARNING: logging.WARNING,
            LogLevelEnum.ERROR: logging.ERROR,
            LogLevelEnum.CRITICAL: logging.CRITICAL,
        }
        logger.setLevel(log_level_mapping.get(log_level, logging.INFO))

        super().__init__(
            # Providers
            date_provider=DateProviderReal(),
            logger=logger,
            voltalis_provider=VoltalisProviderVoltalisApi(http_client=self._voltalis_client),
            config=VoltalisModuleConfig(
                climate_min_temp=entry.options.get(CONF_CLIMATE_MIN_TEMP, DEFAULT_CLIMATE_MIN_TEMP),
                climate_max_temp=entry.options.get(CONF_CLIMATE_MAX_TEMP, DEFAULT_CLIMATE_MAX_TEMP),
                default_temperature=entry.options.get(CONF_DEFAULT_TEMP, DEFAULT_TEMP),
                default_away_temp=entry.options.get(CONF_DEFAULT_AWAY_TEMP, DEFAULT_AWAY_TEMP),
                default_eco_temp=entry.options.get(CONF_DEFAULT_ECO_TEMP, DEFAULT_ECO_TEMP),
                default_comfort_temp=entry.options.get(CONF_DEFAULT_COMFORT_TEMP, DEFAULT_COMFORT_TEMP),
                default_water_heater_temp=entry.options.get(CONF_DEFAULT_WATER_HEATER_TEMP, DEFAULT_WATER_HEATER_TEMP),
            ),
        )

        self.setup_handlers()

        # Initialize the Home Assistant specific setup
        self.hass = hass
        self.entry = entry

        self.hass.data.setdefault(DOMAIN, {})

        username = self.entry.data["username"]
        password = SecretStr(self.entry.data["password"])

        try:
            await self._voltalis_client.login(
                username=username,
                password=password,
            )
        except VoltalisAuthenticationException as err:
            # Home Assistant starts the reauth flow for us
            raise ConfigEntryAuthFailed("Invalid Voltalis credentials") from err
        except (HttpClientException, TimeoutError) as err:
            # Home Assistant retries the setup later
            raise ConfigEntryNotReady("Unable to connect to the Voltalis API") from err

        # ✅ store config entry data with reference to the module and coordinators
        self.entry.runtime_data = VoltalisConfigEntryData(
            voltalis_home_assistant_module=self,
            site_id=cast(str, self._voltalis_client.storage["site_id"]),
        )

        await self.__load_coordinators()

        # Migrate old devices & entities to new structure if needed
        await energy_migration.migrate(home_assistant_module=self)

        # forward setup to sensor platform
        await self.hass.config_entries.async_forward_entry_setups(self.entry, self.PLATFORMS)

        # Cleanup devices without entities to prevent shadow devices after initial setup
        self.cleanup_empty_devices()

        await self.__load_publishers(backfill_statistics=backfill_statistics)

        return True

    async def async_unload_entry(self) -> bool:
        """Unload the module."""

        await self.__cancel_backfill_task()
        self.__unload_publishers()

        # Unload platforms FIRST before closing the client session
        unload_ok = await self.hass.config_entries.async_unload_platforms(self.entry, self.PLATFORMS)

        # Then unload coordinators
        await self.__unload_coordinators()

        # Finally, close the client session
        try:
            await self._voltalis_client.logout()
        except RuntimeError:
            # Session might already be closed, this is acceptable during cleanup
            pass

        return unload_ok

    async def __load_coordinators(self) -> None:
        """Set up all coordinators."""

        self.device_coordinator = VoltalisDeviceCoordinator(entry=self.entry)
        self.device_health_coordinator = VoltalisDeviceHealthCoordinator(entry=self.entry)
        self.device_energy_daily_coordinator = VoltalisDeviceEnergyDailyCoordinator(entry=self.entry)
        self.live_power_coordinator = VoltalisLivePowerCoordinator(entry=self.entry)
        self.energy_contract_coordinator = VoltalisEnergyContractCoordinator(entry=self.entry)
        self.programs_coordinator = VoltalisProgramCoordinator(entry=self.entry)

        # Do first refresh for regular coordinators
        arr: list[BaseVoltalisCoordinator] = [
            self.device_coordinator,
            self.device_health_coordinator,
            self.device_energy_daily_coordinator,
            self.live_power_coordinator,
            self.energy_contract_coordinator,
            self.programs_coordinator,
        ]

        await asyncio.gather(*(coordinator.async_config_entry_first_refresh() for coordinator in arr))

        # For energy, start time-based scheduling after initial refresh
        self.device_energy_daily_coordinator.start_time_tracking()
        self.live_power_coordinator.start_time_tracking()

    async def __unload_coordinators(self) -> None:
        """Unload all coordinators."""

        # Stop time tracking for energy coordinators
        self.device_energy_daily_coordinator.stop_time_tracking()
        self.live_power_coordinator.stop_time_tracking()

    async def __load_publishers(self, *, backfill_statistics: bool) -> None:
        """Set up all publishers."""

        if DATA_INSTANCE not in self.hass.data:
            return

        self.energy_statistics_publisher = VoltalisEnergyStatisticsPublisher(
            hass=self.hass,
            entry_id=self.entry.entry_id,
            site_id=self.entry.runtime_data.site_id,
            logger=self.logger,
            device_consumption_coordinator=self.device_energy_daily_coordinator,
            energy_contract_coordinator=self.energy_contract_coordinator,
            daily_consumption_handler=self.get_devices_daily_energy_handler,
        )
        await self.energy_statistics_publisher.async_publish()
        self.energy_statistics_publisher.start_time_tracking()
        if backfill_statistics:
            notification_title, notification_message = await self.__get_backfill_notification_text()
            persistent_notification.async_create(
                self.hass,
                notification_message,
                title=notification_title,
                notification_id=self.__backfill_notification_id,
            )
            self.__backfill_task = self.hass.async_create_task(self.__async_backfill_statistics())

    async def __get_backfill_notification_text(self) -> tuple[str, str]:
        """Return the localized backfill notification text."""
        translations = await async_get_translations(
            self.hass,
            self.hass.config.language,
            "notification",
            integrations=[DOMAIN],
        )
        return (
            translations.get(
                f"component.{DOMAIN}.notification.statistics_backfill.title",
                "Voltalis statistics synchronization",
            ),
            translations.get(
                f"component.{DOMAIN}.notification.statistics_backfill.message",
                "Voltalis is retrieving historical statistics in the background, for up to one year. "
                "This notification will be removed when synchronization is complete.",
            ),
        )

    async def __async_backfill_statistics(self) -> None:
        """Backfill a year of statistics without delaying integration setup."""
        try:
            if self.energy_statistics_publisher is None:
                return

            current_date = self.date_provider.get_now().date()
            await self.energy_statistics_publisher.async_backfill(
                [current_date - timedelta(days=days_ago) for days_ago in range(365, 0, -1)],
            )
        except asyncio.CancelledError:
            raise
        except Exception:
            self.logger.exception("Voltalis statistics backfill failed")
        finally:
            persistent_notification.async_dismiss(self.hass, self.__backfill_notification_id)

    async def __cancel_backfill_task(self) -> None:
        """Cancel and await a running statistics backfill."""
        if self.__backfill_task is None:
            return

        self.__backfill_task.cancel()
        try:
            await self.__backfill_task
        except asyncio.CancelledError:
            pass
        self.__backfill_task = None

    def __unload_publishers(self) -> None:
        """Unload all publishers."""

        if self.energy_statistics_publisher is not None:
            self.energy_statistics_publisher.stop_time_tracking()
            self.energy_statistics_publisher = None

    def cleanup_empty_devices(self) -> None:
        """Cleanup devices with no entities to prevent shadow devices"""

        dev_reg = device_registry.async_get(self.hass)
        ent_reg = entity_registry.async_get(self.hass)

        devices = device_registry.async_entries_for_config_entry(dev_reg, self.entry.entry_id)
        for device in devices:
            # Check if there are any entities linked to this device (including disabled entities)
            entities = entity_registry.async_entries_for_device(
                ent_reg,
                device.id,
                include_disabled_entities=True,
            )
            if not entities:
                dev_reg.async_remove_device(device.id)
