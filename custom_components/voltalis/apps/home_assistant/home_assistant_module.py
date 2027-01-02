import asyncio
import logging
from collections.abc import Callable
from typing import cast

from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import EVENT_LOGGING_CHANGED, Platform
from homeassistant.core import Event, HassJob, HomeAssistant, callback
from homeassistant.exceptions import ConfigEntryAuthFailed, ConfigEntryError, ConfigEntryNotReady
from homeassistant.helpers import device_registry, entity_registry, issue_registry
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.recorder import DATA_INSTANCE
from homeassistant.util import dt as dt_util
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
    get_default_entry_title,
)
from custom_components.voltalis.apps.home_assistant.load_shedding.stop_modulation_manager import (
    StopModulationManager,
)
from custom_components.voltalis.apps.home_assistant.migrations import energy_migration
from custom_components.voltalis.apps.home_assistant.running_actions import RunningActions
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
    CONF_SITE_ID,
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
from custom_components.voltalis.lib.domain.energy_contracts.energy_contract_enum import EnergyContractTypeEnum
from custom_components.voltalis.lib.domain.shared.exceptions import (
    VoltalisAuthenticationException,
    VoltalisException,
    VoltalisSiteNotFoundException,
    VoltalisValidationException,
)
from custom_components.voltalis.lib.domain.shared.providers.http_client import HttpClientException
from custom_components.voltalis.lib.infrastructure.providers.date_provider_real import DateProviderReal
from custom_components.voltalis.lib.infrastructure.providers.voltalis_client_aiohttp import VoltalisClientAiohttp
from custom_components.voltalis.lib.infrastructure.providers.voltalis_provider_voltalis_api import (
    VoltalisProviderVoltalisApi,
)
from custom_components.voltalis.lib.voltalis_module import VoltalisModule, VoltalisModuleConfig


class VoltalisHomeAssistantModule(VoltalisModule):
    """Home Assistant composition root: builds the Voltalis module, coordinators and publishers."""

    # Parent of the logger of each entry. The integration never sets its level: if it has one, it was set in Home
    # Assistant (YAML, logger.set_level or "Enable debug logging") and replaces the option of every entry
    LOGGER = logging.getLogger("custom_components.voltalis")

    PLATFORMS = [
        Platform.SENSOR,
        Platform.SELECT,
        Platform.CLIMATE,
        Platform.WATER_HEATER,
        Platform.SWITCH,
        Platform.BUTTON,
    ]

    SITE_NOT_FOUND_ISSUE = "site_not_found"

    def __init__(self) -> None:
        """
        We can't do anything in the constructor,
        as we need to initialize the module asynchronously in async_setup_entry.
        """
        self.energy_statistics_publisher: VoltalisEnergyStatisticsPublisher | None = None
        self.__coordinators: list[BaseVoltalisCoordinator] = []
        self.__stop_time_trackings: list[Callable[[], None]] = []
        self.__are_platforms_loaded = False

    async def async_setup_entry(
        self,
        *,
        hass: HomeAssistant,
        entry: VoltalisConfigEntry,
    ) -> bool:
        """Initialize the module. used in async_setup_entry"""

        logger = self.__get_entry_logger(hass=hass, entry=entry)

        # Initialize the module
        self._voltalis_client = VoltalisClientAiohttp(
            session=async_get_clientsession(hass),
            base_url=VOLTALIS_API_BASE_URL,
            logger=logger,
        )

        super().__init__(
            # Providers
            # Home Assistant's time zone: the system one can differ (UTC in a container without TZ)
            date_provider=DateProviderReal(get_time_zone=dt_util.get_default_time_zone),
            logger=logger,
            voltalis_provider=VoltalisProviderVoltalisApi(http_client=self._voltalis_client, logger=logger),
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
        self.running_actions = RunningActions(self.hass)
        self.entry = entry
        # Home Assistant does not unload the entries when it stops. The next actions are not refused: an automation can
        # be triggered by the shutdown
        entry.async_on_unload(hass.async_add_shutdown_job(HassJob(self.running_actions.async_wait)))

        self.hass.data.setdefault(DOMAIN, {})

        # Home Assistant keeps the data of a failed setup: the diagnostics would show them after another failure
        if hasattr(entry, "runtime_data"):
            del entry.runtime_data

        try:
            await self.__async_load_entry()
        except BaseException:
            # Home Assistant does not unload an entry whose setup failed: leave no timer and no open session behind
            await self.__unload_publishers()
            if self.__are_platforms_loaded:
                await self.hass.config_entries.async_unload_platforms(self.entry, self.PLATFORMS)
            await self.__unload_coordinators()
            await self.__async_logout()
            raise

        return True

    async def __async_load_entry(self) -> None:
        """Log in, then load everything that depends on the site of the entry."""

        username = self.entry.data["username"]
        password = SecretStr(self.entry.data["password"])

        # Entries created before multi-site support have no site id: the account default site is used once,
        # then stored in the entry (see __store_legacy_entry_site)
        site_id: str | None = self.entry.data.get(CONF_SITE_ID)

        try:
            await self._voltalis_client.login(
                username=username,
                password=password,
                site_id=site_id,
            )
            current_site_id = cast(str, self._voltalis_client.storage["site_id"])
            # Also checks that a stored site is still on the account
            sites = await self._voltalis_client.check_site(current_site_id)
        except VoltalisAuthenticationException as err:
            # Home Assistant starts the reauth flow for us
            raise ConfigEntryAuthFailed(translation_domain=DOMAIN, translation_key="invalid_credentials") from err
        except (HttpClientException, TimeoutError) as err:
            # Home Assistant retries the setup later
            raise ConfigEntryNotReady(translation_domain=DOMAIN, translation_key="cannot_connect") from err
        except VoltalisValidationException as err:
            # The answer may be fixed on the Voltalis side: Home Assistant retries the setup later
            raise ConfigEntryNotReady(translation_domain=DOMAIN, translation_key="invalid_answer") from err
        except VoltalisSiteNotFoundException as err:
            # Retrying cannot help: the user has to remove the entry (or give back access to the site)
            self.__create_site_not_found_issue()
            raise ConfigEntryError(
                translation_domain=DOMAIN,
                translation_key="site_not_found" if site_id is not None else "no_sites",
                translation_placeholders={"site_id": site_id} if site_id is not None else None,
            ) from err

        self.delete_site_not_found_issue(hass=self.hass, entry=self.entry)

        # ✅ store config entry data with reference to the module and coordinators
        self.entry.runtime_data = VoltalisConfigEntryData(
            voltalis_home_assistant_module=self,
            site_id=current_site_id,
            has_several_sites=len(sites) > 1,
        )

        if site_id is None:
            self.__store_legacy_entry_site(site_id=self.entry.runtime_data.site_id)

        self.stop_modulation_manager = StopModulationManager(
            hass=self.hass,
            site_id=current_site_id,
            handler=self.stop_modulation_handler,
            running_actions=self.running_actions,
        )
        await self.stop_modulation_manager.async_load()

        await self.__load_coordinators()

        # Migrate old devices & entities to new structure if needed
        await energy_migration.migrate(home_assistant_module=self)

        # forward setup to sensor platform
        await self.hass.config_entries.async_forward_entry_setups(self.entry, self.PLATFORMS)
        self.__are_platforms_loaded = True

        # Cleanup devices without entities to prevent shadow devices after initial setup
        self.cleanup_empty_devices()

        self.__reload_on_new_contract_type()

        self.__load_publishers()

    @property
    def coordinators(self) -> list[BaseVoltalisCoordinator]:
        """Every coordinator, empty when the setup failed before they were created."""
        return self.__coordinators

    def __create_site_not_found_issue(self) -> None:
        """Show the missing site in the repairs: only the user can fix it."""

        issue_registry.async_create_issue(
            self.hass,
            DOMAIN,
            f"{self.SITE_NOT_FOUND_ISSUE}_{self.entry.entry_id}",
            is_fixable=False,
            severity=issue_registry.IssueSeverity.ERROR,
            translation_key=self.SITE_NOT_FOUND_ISSUE,
            translation_placeholders={"title": self.entry.title},
            # Hides the issue while the entry is disabled
            config_entry_id=self.entry.entry_id,
        )

    @classmethod
    def delete_site_not_found_issue(cls, *, hass: HomeAssistant, entry: VoltalisConfigEntry) -> None:
        """Remove the repair, if there is one: the site is back, or the entry was removed."""

        issue_registry.async_delete_issue(hass, DOMAIN, f"{cls.SITE_NOT_FOUND_ISSUE}_{entry.entry_id}")

    def __reload_on_new_contract_type(self) -> None:
        """
        Reload the entry when the contract sensors have to be created: the site gets its first contract, one of another
        type, or a new one after the user deleted the device of the previous one.
        """

        coordinator = self.energy_contract_coordinator

        def get_type() -> EnergyContractTypeEnum | None:
            return next((contract.type for contract in coordinator.data.values()), None)

        def is_device_deleted() -> bool:
            identifier = (DOMAIN, f"{self.entry.runtime_data.site_id}_energy_contract")
            registry = device_registry.async_get(self.hass)
            return registry.async_get_device_by_identifier(identifier, self.entry.entry_id) is None

        initial_type = get_type()

        @callback
        def reload_if_needed() -> None:
            # Without any contract, the sensors stay unavailable: the contract can come back
            current_type = get_type()
            if current_type is None or self.entry.state is not ConfigEntryState.LOADED:
                return
            if current_type != initial_type or is_device_deleted():
                self.hass.config_entries.async_schedule_reload(self.entry.entry_id)

        self.entry.async_on_unload(coordinator.async_add_listener(reload_if_needed))

    def can_remove_device(self, device: device_registry.DeviceEntry) -> bool:
        """
        Tell whether the user can delete a device: only if Voltalis no longer returns it.
        It is not deleted automatically, as it can also be missing because its data are invalid: the user would lose
        its settings.
        """

        site_id = self.entry.runtime_data.site_id
        used_identifiers = {f"{site_id}_{device_id}" for device_id in self.device_coordinator.data}
        used_identifiers.add(f"{site_id}_system")
        if self.energy_contract_coordinator.data:
            used_identifiers.add(f"{site_id}_energy_contract")
        return not any(domain == DOMAIN and value in used_identifiers for domain, value in device.identifiers)

    def __get_entry_logger(self, *, hass: HomeAssistant, entry: VoltalisConfigEntry) -> logging.Logger:
        """Return the logger of this entry only, at the level of its log_level option."""

        logger = self.LOGGER.getChild(entry.entry_id)
        log_level: LogLevelEnum = entry.options.get(CONF_LOG_LEVEL, DEFAULT_LOG_LEVEL)
        log_level_mapping = {
            LogLevelEnum.DEBUG: logging.DEBUG,
            LogLevelEnum.INFO: logging.INFO,
            LogLevelEnum.WARNING: logging.WARNING,
            LogLevelEnum.ERROR: logging.ERROR,
            LogLevelEnum.CRITICAL: logging.CRITICAL,
        }
        entry_level = log_level_mapping.get(log_level, logging.INFO)

        @callback
        def apply_level(_event: Event | None = None) -> None:
            # NOTSET: the level of the parent applies
            logger.setLevel(entry_level if self.LOGGER.level == logging.NOTSET else logging.NOTSET)

        apply_level()
        entry.async_on_unload(hass.bus.async_listen(EVENT_LOGGING_CHANGED, apply_level))
        return logger

    async def async_unload_entry(self) -> bool:
        """Unload the module."""

        await self.__unload_publishers()

        # The running actions first: the next setup reads what they store (away mode, date of the next stop)
        await self.running_actions.async_close()

        # Unload platforms before closing the client session
        unload_ok = await self.hass.config_entries.async_unload_platforms(self.entry, self.PLATFORMS)

        # Then unload coordinators
        await self.__unload_coordinators()

        # Finally, close the client session
        await self.__async_logout()

        return unload_ok

    async def __async_logout(self) -> None:
        try:
            await self._voltalis_client.logout()
        except (RuntimeError, TimeoutError, HttpClientException, VoltalisException) as err:
            # The session may be closed, or Voltalis unreachable: a failed logout must not prevent the unload
            self.logger.info("Voltalis logout failed: %s", err)

    async def __load_coordinators(self) -> None:
        """Set up all coordinators."""

        self.device_coordinator = VoltalisDeviceCoordinator(entry=self.entry)
        self.device_health_coordinator = VoltalisDeviceHealthCoordinator(entry=self.entry)
        self.device_energy_daily_coordinator = VoltalisDeviceEnergyDailyCoordinator(entry=self.entry)
        self.live_power_coordinator = VoltalisLivePowerCoordinator(entry=self.entry)
        self.energy_contract_coordinator = VoltalisEnergyContractCoordinator(entry=self.entry)
        self.programs_coordinator = VoltalisProgramCoordinator(entry=self.entry)

        # Do first refresh for regular coordinators
        self.__coordinators = [
            self.device_coordinator,
            self.device_health_coordinator,
            self.device_energy_daily_coordinator,
            self.live_power_coordinator,
            self.energy_contract_coordinator,
            self.programs_coordinator,
        ]

        # Wait for all of them, even if one fails: none may still be running when the setup is given up
        results = await asyncio.gather(
            *(coordinator.async_config_entry_first_refresh() for coordinator in self.__coordinators),
            return_exceptions=True,
        )
        for result in results:
            if isinstance(result, ConfigEntryNotReady) and not str(result):
                # Home Assistant shows this message, and logs it once however many times the setup is retried
                raise ConfigEntryNotReady(str(result.__cause__)) from result
            if isinstance(result, BaseException):
                raise result

        if self.entry.pref_disable_polling:
            # Like the coordinators with an interval. Home Assistant reloads the entry when this option changes
            return

        # For energy, start time-based scheduling after initial refresh
        for coordinator in (self.device_energy_daily_coordinator, self.live_power_coordinator):
            coordinator.start_time_tracking()
            self.__stop_time_trackings.append(coordinator.stop_time_tracking)

    async def __unload_coordinators(self) -> None:
        """Unload all coordinators."""

        # Stop time tracking for energy coordinators
        for stop_time_tracking in self.__stop_time_trackings:
            stop_time_tracking()
        self.__stop_time_trackings.clear()

        # No refresh may start once the client is logged out
        for coordinator in self.__coordinators:
            await coordinator.async_shutdown()

    def __load_publishers(self) -> None:
        """Set up all publishers."""

        if DATA_INSTANCE not in self.hass.data:
            return

        self.energy_statistics_publisher = VoltalisEnergyStatisticsPublisher(
            hass=self.hass,
            entry_id=self.entry.entry_id,
            site_id=self.entry.runtime_data.site_id,
            logger=self.logger,
            date_provider=self.date_provider,
            energy_coordinator=self.device_energy_daily_coordinator,
            energy_contract_coordinator=self.energy_contract_coordinator,
            daily_energy_handler=self.get_devices_daily_energy_handler,
        )
        self.energy_statistics_publisher.start()

    async def __unload_publishers(self) -> None:
        """Unload all publishers."""

        if self.energy_statistics_publisher is not None:
            await self.energy_statistics_publisher.async_stop()
            self.energy_statistics_publisher = None

    def __store_legacy_entry_site(self, *, site_id: str) -> None:
        """
        Store the site of an entry created before multi-site support, so it stays on this site even if the
        account default site changes, and give the entry the same unique ID and title as the entries added since.
        The integration has no update listener, so updating the entry does not reload it.
        """

        username = self.entry.data["username"]
        new_unique_id = f"{username}_{site_id}"

        unique_id_taken = any(
            other.unique_id == new_unique_id
            for other in self.hass.config_entries.async_entries(DOMAIN, include_ignore=True)
            if other.entry_id != self.entry.entry_id
        )
        if unique_id_taken:
            # Should not happen (the config flow does not offer a site that is already configured): keep the old
            # unique ID rather than having two entries with the same one
            self.logger.warning(
                "Another Voltalis entry already uses the unique ID of site %s, keeping the current unique ID",
                site_id,
            )

        # Rename the entry like the entries added since, unless the user changed its default title (the username)
        title = get_default_entry_title(username=username, site_id=site_id) if self.entry.title == username else None

        self.hass.config_entries.async_update_entry(
            self.entry,
            data={**self.entry.data, CONF_SITE_ID: site_id},
            unique_id=self.entry.unique_id if unique_id_taken else new_unique_id,
            title=title or self.entry.title,
        )
        self.logger.info("Voltalis entry linked to site %s", site_id)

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
