import asyncio
from collections.abc import Mapping
from typing import Any, cast

import probatio
from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from pydantic import SecretStr

from custom_components.voltalis.apps.home_assistant.entities.config_entry_data import get_default_entry_title
from custom_components.voltalis.apps.home_assistant.home_assistant_module import VoltalisHomeAssistantModule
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
from custom_components.voltalis.lib.domain.shared.exceptions import (
    VoltalisAuthenticationException,
    VoltalisException,
    VoltalisSiteNotFoundException,
)
from custom_components.voltalis.lib.domain.shared.providers.http_client import HttpClientException
from custom_components.voltalis.lib.infrastructure.dtos.voltalis_api.voltalis_site import VoltalisSiteDto
from custom_components.voltalis.lib.infrastructure.providers.voltalis_client_aiohttp import VoltalisClientAiohttp

# The bounds also reject "nan" and infinity, which are valid floats
TEMPERATURE_VALIDATOR = probatio.All(probatio.Coerce(float), probatio.Range(min=0, max=100))


class VoltalisConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Config flow for Voltalis."""

    VERSION = 1

    class ConfigFlowError(HomeAssistantError):
        """Base error for Voltalis config flow."""

    class AuthError(ConfigFlowError):
        """Raised when authentication fails."""

    class ConnectionError(ConfigFlowError):
        """Raised when unable to connect to the Voltalis API."""

    def __init__(
        self,
        *,
        client: VoltalisClientAiohttp | None = None,
    ) -> None:
        self.__client = client

        # Data kept between the "user" step and the "site" step
        self.__username: str | None = None
        self.__password: SecretStr | None = None
        self.__available_sites: dict[str, VoltalisSiteDto] = {}

    def __get_username_input(self, input: dict | None) -> str | None:
        """Extract username from config entry data."""
        if input is None:
            return None
        username = input.get("username")
        if isinstance(username, str):
            return username
        return None

    def __get_password_input(self, input: dict | None) -> SecretStr | None:
        """Extract password from config entry data."""
        if input is None:
            return None

        password = input.get("password")
        if isinstance(password, SecretStr):
            return password
        elif isinstance(password, str):
            return SecretStr(password)
        return None

    def __get_schema(self, username: str | None = None) -> probatio.Schema:
        """Get the schema for the user input form."""

        return probatio.Schema(
            {
                probatio.Required("username", default=username or probatio.UNDEFINED): str,
                probatio.Required(probatio.Secret("password")): str,
            }
        )

    async def __get_client(self) -> VoltalisClientAiohttp:
        """Get or create the Voltalis client."""

        if self.__client is not None:
            return self.__client
        # Client can't be provided if the config flow is instantiated by Home Assistant so we create a new one here
        return VoltalisClientAiohttp(
            session=async_get_clientsession(self.hass),
            base_url=VOLTALIS_API_BASE_URL,
            logger=VoltalisHomeAssistantModule.LOGGER,
        )

    async def __validate_input(self, *, username: str | None, password: SecretStr | None) -> list[VoltalisSiteDto]:
        """Validate provided user input and return the sites of the account."""

        if not username or not password:
            raise self.ConfigFlowError("missing_fields")

        client = await self.__get_client()

        try:
            await client.login(
                username=username,
                password=password,
            )
            sites = await client.get_sites()
        except VoltalisAuthenticationException as err:
            raise self.AuthError("invalid_auth") from err
        except (HttpClientException, RuntimeError, TimeoutError, asyncio.TimeoutError) as err:
            raise self.ConnectionError("cannot_connect") from err
        except VoltalisSiteNotFoundException as err:
            raise self.ConfigFlowError("no_sites") from err
        except Exception as err:
            VoltalisHomeAssistantModule.LOGGER.exception("Unexpected error while checking the Voltalis account")
            raise self.ConfigFlowError("unknown") from err
        finally:
            await self.__async_logout(client)

        if not sites:
            raise self.ConfigFlowError("no_sites")

        return sites

    @staticmethod
    async def __async_logout(client: VoltalisClientAiohttp) -> None:
        """Close the session opened to check the account: the entry opens its own one."""

        try:
            await client.logout()
        except (RuntimeError, TimeoutError, HttpClientException, VoltalisException) as err:
            VoltalisHomeAssistantModule.LOGGER.debug("Voltalis logout failed: %s", err)

    async def __async_validate(
        self,
        *,
        username: str | None,
        password: SecretStr | None,
        errors: dict[str, str],
    ) -> list[VoltalisSiteDto]:
        """Validate the input and fill the errors dict. Return the sites of the account."""

        try:
            return await self.__validate_input(username=username, password=password)
        except self.AuthError:
            errors["base"] = "invalid_auth"
        except self.ConnectionError:
            errors["base"] = "cannot_connect"
        except self.ConfigFlowError as err:
            errors["base"] = str(err)
        except Exception:
            errors["base"] = "unknown"
        return []

    @staticmethod
    def __get_default_site_id(sites: list[VoltalisSiteDto]) -> str | None:
        return next((site.id for site in sites if site.default), sites[0].id if sites else None)

    def __get_configured_site_ids(
        self, *, username: str, sites: list[VoltalisSiteDto], ignored_entry_id: str | None = None
    ) -> set[str]:
        """
        Get the ids of the sites that are already configured, by this account or by another one.
        Unique IDs and statistic IDs start with the site id, so a site can only be added once.
        """

        default_site_id = self.__get_default_site_id(sites)

        configured: set[str] = set()
        for entry in self._async_current_entries(include_ignore=False):
            if entry.entry_id == ignored_entry_id:
                continue
            site_id = entry.data.get(CONF_SITE_ID)
            if site_id is None:
                # Entries created before multi-site support have no site id: they use the default site
                # of their account, known once the entry is loaded
                runtime_data = getattr(entry, "runtime_data", None)
                site_id = getattr(runtime_data, "site_id", None)
            if site_id is None and entry.data.get("username") == username:
                site_id = default_site_id
            if site_id is not None:
                configured.add(str(site_id))
        return configured

    def __create_site_entry(self, site: VoltalisSiteDto) -> config_entries.ConfigFlowResult:
        """Create the config entry for the given site."""

        username = cast(str, self.__username)
        return self.async_create_entry(
            title=get_default_entry_title(username=username, site_id=site.id),
            data={
                "username": username,
                "password": cast(SecretStr, self.__password).get_secret_value(),
                CONF_SITE_ID: site.id,
            },
        )

    async def async_step_user(self, user_input: dict | None = None) -> config_entries.ConfigFlowResult:
        """Handle the initial step of the config flow."""
        errors: dict[str, str] = {}

        username = self.__get_username_input(user_input)
        password = self.__get_password_input(user_input)

        if user_input is not None:
            sites = await self.__async_validate(username=username, password=password, errors=errors)

            if not errors:
                self.__username = username
                self.__password = password

                configured_site_ids = self.__get_configured_site_ids(username=cast(str, username), sites=sites)
                self.__available_sites = {site.id: site for site in sites if site.id not in configured_site_ids}

                if not self.__available_sites:
                    return self.async_abort(reason="already_configured")

                if len(sites) == 1:
                    return await self.async_step_site({CONF_SITE_ID: next(iter(self.__available_sites))})

                return await self.async_step_site()

        return self.async_show_form(step_id="user", data_schema=self.__get_schema(), errors=errors)

    async def async_step_site(self, user_input: dict | None = None) -> config_entries.ConfigFlowResult:
        """Let the user choose which site of the account to add."""

        if user_input is not None:
            site = self.__available_sites[str(user_input[CONF_SITE_ID])]

            await self.async_set_unique_id(f"{self.__username}_{site.id}")
            self._abort_if_unique_id_configured()

            return self.__create_site_entry(site)

        data_schema = probatio.Schema(
            {
                probatio.Required(CONF_SITE_ID): probatio.In(
                    {site_id: site.label for site_id, site in self.__available_sites.items()}
                ),
            }
        )
        return self.async_show_form(step_id="site", data_schema=data_schema)

    async def __async_step_update_credentials(
        self,
        *,
        step_id: str,
        success_reason: str,
        user_input: dict | None,
    ) -> config_entries.ConfigFlowResult:
        """Shared logic for the reconfigure and reauth steps: update credentials and keep the selected site."""
        errors: dict[str, str] = {}

        username = self.__get_username_input(user_input)
        password = self.__get_password_input(user_input)

        entry = self.hass.config_entries.async_get_entry(self.context["entry_id"])  # pyright: ignore[reportTypedDictNotRequiredAccess]
        if entry is None:
            # Removed while the form was open
            return self.async_abort(reason="entry_removed")

        if user_input is not None:
            sites = await self.__async_validate(username=username, password=password, errors=errors)

            site_id = entry.data.get(CONF_SITE_ID)
            if not errors and site_id is not None and all(site.id != str(site_id) for site in sites):
                errors["base"] = "site_not_found"

            # An entry created before multi-site support takes the default site of the account at its next setup
            if (
                not errors
                and site_id is None
                and self.__get_default_site_id(sites)
                in self.__get_configured_site_ids(
                    username=cast(str, username), sites=sites, ignored_entry_id=entry.entry_id
                )
            ):
                errors["base"] = "site_already_configured"

            if not errors:
                return self.async_update_reload_and_abort(
                    entry,
                    title=self.__get_updated_title(entry=entry, username=cast(str, username)),
                    data={
                        **entry.data,
                        "username": username,
                        "password": cast(SecretStr, password).get_secret_value(),
                    },
                    reason=success_reason,
                )

        return self.async_show_form(
            step_id=step_id,
            data_schema=self.__get_schema(username=entry.data["username"]),
            errors=errors,
        )

    def __get_updated_title(self, *, entry: config_entries.ConfigEntry, username: str) -> str:
        """Follow the new username in the title, unless the user renamed the entry."""

        old_username = entry.data["username"]
        site_id = entry.data.get(CONF_SITE_ID)
        if site_id is None:
            # Entries created before multi-site support: their default title is the username,
            # renamed with the site at their next setup
            return username if entry.title == old_username else entry.title

        if entry.title == get_default_entry_title(username=old_username, site_id=str(site_id)):
            return get_default_entry_title(username=username, site_id=str(site_id))
        return entry.title

    async def async_step_reconfigure(self, user_input: dict | None = None) -> config_entries.ConfigFlowResult:
        """Handle reconfiguration of an existing entry."""

        return await self.__async_step_update_credentials(
            step_id="reconfigure",
            success_reason="reconfigure_successful",
            user_input=user_input,
        )

    async def async_step_reauth(self, entry_data: Mapping[str, Any]) -> config_entries.ConfigFlowResult:
        """Handle a reauthentication flow.

        Triggered automatically when the existing credentials become invalid. Home Assistant gives the data of the
        entry: these credentials were just refused, so ask for new ones without trying them again.
        """

        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(self, user_input: dict | None = None) -> config_entries.ConfigFlowResult:
        """Ask for the new credentials. If they work, update the existing entry and abort with a success reason."""

        return await self.__async_step_update_credentials(
            step_id="reauth_confirm",
            success_reason="reauth_successful",
            user_input=user_input,
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: config_entries.ConfigEntry) -> config_entries.OptionsFlow:
        return VoltalisOptionsFlowHandler(config_entry)


class VoltalisOptionsFlowHandler(config_entries.OptionsFlowWithReload):
    """Options flow for Voltalis."""

    def __init__(self, config_entry: config_entries.ConfigEntry) -> None:
        self._config_entry = config_entry

    async def async_step_init(self, user_input: dict | None = None) -> config_entries.ConfigFlowResult:
        """Handle options flow."""
        errors: dict[str, str] = {}
        if user_input is not None and user_input[CONF_CLIMATE_MIN_TEMP] >= user_input[CONF_CLIMATE_MAX_TEMP]:
            errors["base"] = "invalid_temperature_range"

        if user_input is not None and not errors:
            return self.async_create_entry(title=f"{self.config_entry.title} config", data=user_input)

        # After an error, show again what the user typed
        values = {**self._config_entry.options, **(user_input or {})}
        data_schema = probatio.Schema(
            {
                # Log level option
                probatio.Optional(
                    CONF_LOG_LEVEL,
                    default=values.get(CONF_LOG_LEVEL, DEFAULT_LOG_LEVEL),
                ): probatio.In([option.value for option in LogLevelEnum]),
                # Climate control options
                probatio.Optional(
                    CONF_CLIMATE_MIN_TEMP,
                    default=values.get(CONF_CLIMATE_MIN_TEMP, DEFAULT_CLIMATE_MIN_TEMP),
                ): TEMPERATURE_VALIDATOR,
                probatio.Optional(
                    CONF_CLIMATE_MAX_TEMP,
                    default=values.get(CONF_CLIMATE_MAX_TEMP, DEFAULT_CLIMATE_MAX_TEMP),
                ): TEMPERATURE_VALIDATOR,
                # Default temperature options
                probatio.Optional(
                    CONF_DEFAULT_TEMP,
                    default=values.get(CONF_DEFAULT_TEMP, DEFAULT_TEMP),
                ): TEMPERATURE_VALIDATOR,
                probatio.Optional(
                    CONF_DEFAULT_AWAY_TEMP,
                    default=values.get(CONF_DEFAULT_AWAY_TEMP, DEFAULT_AWAY_TEMP),
                ): TEMPERATURE_VALIDATOR,
                probatio.Optional(
                    CONF_DEFAULT_ECO_TEMP,
                    default=values.get(CONF_DEFAULT_ECO_TEMP, DEFAULT_ECO_TEMP),
                ): TEMPERATURE_VALIDATOR,
                probatio.Optional(
                    CONF_DEFAULT_COMFORT_TEMP,
                    default=values.get(CONF_DEFAULT_COMFORT_TEMP, DEFAULT_COMFORT_TEMP),
                ): TEMPERATURE_VALIDATOR,
                probatio.Optional(
                    CONF_DEFAULT_WATER_HEATER_TEMP,
                    default=values.get(CONF_DEFAULT_WATER_HEATER_TEMP, DEFAULT_WATER_HEATER_TEMP),
                ): TEMPERATURE_VALIDATOR,
            }
        )

        return self.async_show_form(step_id="init", data_schema=data_schema, errors=errors)
