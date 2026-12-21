import logging
from typing import Any, TypedDict

from aiohttp import ClientSession
from pydantic import SecretStr, ValidationError

from custom_components.voltalis.lib.domain.shared.exceptions import (
    VoltalisAuthenticationException,
    VoltalisSiteNotFoundException,
    VoltalisValidationException,
)
from custom_components.voltalis.lib.domain.shared.providers.http_client import (
    HttpClientException,
    HttpClientResponse,
    TData,
)
from custom_components.voltalis.lib.infrastructure.dtos.voltalis_api.voltalis_site import VoltalisSiteDto
from custom_components.voltalis.lib.infrastructure.providers.http_client_aiohttp import HttpClientAiohttp


class VoltalisClientAiohttp(HttpClientAiohttp):
    """
    Aiohttp client for Voltalis API.
    It implements authentication and token management.
    """

    LOGIN_ROUTE = "/auth/login"

    class Storage(TypedDict):
        """Dict that represent the storage of the client"""

        username: str | None
        password: SecretStr | None
        auth_token: SecretStr | None
        site_id: str | None

    def __init__(
        self,
        *,
        session: ClientSession,
        base_url: str,
    ) -> None:
        super().__init__(session=session, base_url=base_url)

        # Setup storage
        self.__storage = VoltalisClientAiohttp.Storage(
            username=None,
            password=None,
            auth_token=None,
            site_id=None,
        )

        # Configure logger
        logger = logging.getLogger(__name__)
        self.__logger = logger

    @property
    def storage(self) -> "VoltalisClientAiohttp.Storage":
        """Get the aiohttp storage."""
        return self.__storage

    async def get_access_token(
        self,
        *,
        username: str,
        password: SecretStr,
    ) -> SecretStr:
        """Get Voltalis access token."""

        payload = {
            "login": username,
            "password": password.get_secret_value(),
        }
        try:
            response: HttpClientResponse[dict] = await self.send_request(
                url=VoltalisClientAiohttp.LOGIN_ROUTE,
                method="POST",
                body=payload,
                can_retry=False,
            )
            return SecretStr(response.data["token"])
        except HttpClientException as err:
            self.__logger.error("Error while getting access token: %s", err)
            if err.response and err.response.status == 401:
                raise VoltalisAuthenticationException("Invalid username or password") from err
            raise err

    async def get_sites(self) -> list[VoltalisSiteDto]:
        """Get all the sites of the logged account, the default site first."""

        response: HttpClientResponse[dict] = await self.send_request(
            url="/api/account/me",
            method="GET",
        )
        data = response.data
        sites: list[VoltalisSiteDto] = []
        try:
            default_site = data.get("defaultSite")
            if default_site:
                sites.append(VoltalisSiteDto.model_validate({**default_site, "default": True}))
            for other_site in data.get("otherSites") or []:
                site = VoltalisSiteDto.model_validate({**other_site, "default": False})
                if all(existing.id != site.id for existing in sites):
                    sites.append(site)
        except (ValidationError, AttributeError, TypeError) as err:
            # The validation error holds the site addresses (personal data): only log where it failed, and do not
            # chain it, so tracebacks do not show it either
            locations = [error["loc"] for error in err.errors()] if isinstance(err, ValidationError) else []
            self.__logger.error("Error parsing the account sites (%s): %s", type(err).__name__, locations)
            raise VoltalisValidationException("Invalid account sites returned by the Voltalis API") from None
        return sites

    async def __get_default_site_id(self) -> str:
        sites = await self.get_sites()
        if not sites:
            raise VoltalisSiteNotFoundException("No site found for this Voltalis account")
        return sites[0].id

    async def check_site(self, site_id: str) -> list[VoltalisSiteDto]:
        """
        Return the sites of the logged account.
        Raise VoltalisSiteNotFoundException if the account no longer has the given site.
        """

        sites = await self.get_sites()
        if all(site.id != site_id for site in sites):
            raise VoltalisSiteNotFoundException(f"Site {site_id} is no longer available on this Voltalis account")
        return sites

    async def login(self, *, username: str, password: SecretStr, site_id: str | None = None) -> None:
        """
        Execute Voltalis login.
        If site_id is not provided, the default site of the account is used.
        The given site_id is not checked against the account sites: see check_site.
        """

        self.__logger.info("Voltalis login in progress...")
        token = await self.get_access_token(
            username=username,
            password=password,
        )
        # Store login data for refreshing token later (maybe hash credentials?)
        self.__storage["username"] = username
        self.__storage["password"] = password

        self.__storage["auth_token"] = token
        self.__storage["site_id"] = site_id if site_id is not None else await self.__get_default_site_id()

        self.__logger.info("Voltalis login successful")

    async def logout(self) -> None:
        if self.__storage["auth_token"] is None:
            return

        self.__logger.info("Voltalis logout in progress...")
        await self.send_request(url="/auth/logout", method="DELETE")
        self.__logger.info("Logout successful")

        self.__storage["username"] = None
        self.__storage["password"] = None

        self.__storage["auth_token"] = None
        self.__storage["site_id"] = None

    async def send_request(
        self,
        *,
        url: str,
        method: str,
        body: Any | None = None,
        query_params: dict[str, str] | None = None,
        headers: dict[str, str] | None = None,
        **kwargs: Any,
    ) -> HttpClientResponse[TData]:  # pyright: ignore[reportInvalidTypeVarUse]
        """Send http requests to Voltalis."""

        can_retry = kwargs.pop("can_retry", True)

        if self.__storage["auth_token"] is None and url != VoltalisClientAiohttp.LOGIN_ROUTE:
            await self.login(
                username=self.__storage["username"] or "",
                password=self.__storage["password"] or SecretStr(""),
                site_id=self.__storage["site_id"],
            )

        headers = {
            **{
                "content-type": "application/json",
                "accept": "*/*",
            },
            **(headers or {}),
        }
        if self.__storage["auth_token"] is not None:
            headers["Authorization"] = f"Bearer {self.__storage['auth_token'].get_secret_value()}"

        _url = url
        if self.__storage["site_id"] is not None:
            _url = url.format(site_id=self.__storage["site_id"])

        try:
            response: HttpClientResponse[TData] = await super().send_request(
                url=_url,
                method=method,
                body=body,
                query_params=query_params,
                headers=headers,
                **kwargs,
            )
        except HttpClientException as ex:
            if ex.response is None or ex.response.status != 401 or not can_retry:
                raise ex

            self.__logger.warning("Authentication failed (401), retrying with new login...")
            try:
                await self.login(
                    username=self.__storage["username"] or "",
                    password=self.__storage["password"] or SecretStr(""),
                    site_id=self.__storage["site_id"],
                )
            except Exception as login_ex:
                self.__logger.error("Re-login failed during retry after 401: %s", login_ex)
            response = await super().send_request(
                url=_url,
                method=method,
                body=body,
                query_params=query_params,
                headers=headers,
                **kwargs,
            )

        return response
