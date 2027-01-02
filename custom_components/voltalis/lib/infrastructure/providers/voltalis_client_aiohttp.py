import asyncio
from logging import Logger
from typing import Any, TypedDict

from aiohttp import ClientSession, ClientTimeout
from pydantic import SecretStr, ValidationError

from custom_components.voltalis.lib.domain.shared.exceptions import (
    VoltalisAuthenticationException,
    VoltalisException,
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
    # A server that does not answer must not hold the unload of the entry
    LOGOUT_TIMEOUT = ClientTimeout(total=10)
    # The default one of aiohttp (5 minutes) is longer than the interval between two refreshes
    REQUEST_TIMEOUT = ClientTimeout(total=60)
    # In seconds. Refused credentials are not sent again at each refresh, which could lock the account. They are after
    # this delay, in case Voltalis refused them by mistake
    REFUSED_LOGIN_DELAY = 15 * 60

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
        logger: Logger,
    ) -> None:
        super().__init__(session=session, base_url=base_url)

        # Setup storage
        self.__storage = VoltalisClientAiohttp.Storage(
            username=None,
            password=None,
            auth_token=None,
            site_id=None,
        )

        # Lets a login see that a logout happened while it was waiting for its answer
        self.__logout_count = 0

        # Requests refused at the same time share a single login, and its failure
        self.__login_lock = asyncio.Lock()
        self.__failed_login_count = 0
        self.__login_error: Exception | None = None
        # Until then, the stored credentials are not sent again (time of the event loop)
        self.__refused_until = 0.0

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
        except HttpClientException as err:
            # Logged at debug level only: the caller logs the error, once per outage
            self.__logger.debug("Error while getting access token: %s", err)
            if err.response and err.response.status == 401:
                raise VoltalisAuthenticationException("Invalid username or password") from err
            raise err

        token = response.data.get("token") if isinstance(response.data, dict) else None
        if not isinstance(token, str) or not token:
            raise HttpClientException("The Voltalis login answer has no token")
        return SecretStr(token)

    async def get_sites(self, *, can_retry: bool = True) -> list[VoltalisSiteDto]:
        """Get all the sites of the logged account, the default site first."""

        response: HttpClientResponse[dict] = await self.send_request(
            url="/api/account/me",
            method="GET",
            can_retry=can_retry,
        )
        data = response.data
        sites: list[VoltalisSiteDto] = []
        try:
            if "defaultSite" not in data and "otherSites" not in data:
                # Not an account without any site: the answer is not the expected one
                raise TypeError("No site key in the answer")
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
        # Called by the login: a new login after a 401 would call it again, endlessly
        sites = await self.get_sites(can_retry=False)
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
            raise VoltalisSiteNotFoundException(f"Site {site_id} is no longer available on this Voltalis account.")
        return sites

    async def login(self, *, username: str, password: SecretStr, site_id: str | None = None) -> None:
        """
        Execute Voltalis login.
        If site_id is not provided, the default site of the account is used.
        The given site_id is not checked against the account sites: see check_site.
        """

        self.__logger.info("Voltalis login in progress...")
        logout_count = self.__logout_count
        token = await self.get_access_token(
            username=username,
            password=password,
        )
        if self.__logout_count != logout_count:
            raise HttpClientException("The Voltalis client was logged out during the login")
        self.__login_error = None
        # Store login data for refreshing token later (maybe hash credentials?)
        self.__storage["username"] = username
        self.__storage["password"] = password

        self.__storage["auth_token"] = token
        self.__storage["site_id"] = site_id if site_id is not None else await self.__get_default_site_id()

        self.__logger.info("Voltalis login successful")

    async def logout(self) -> None:
        self.__logout_count += 1
        if self.__storage["auth_token"] is None:
            return

        self.__logger.info("Voltalis logout in progress...")
        # Forgotten first: a request still running must not log in again
        self.__storage["username"] = None
        self.__storage["password"] = None
        try:
            await self.send_request(
                url="/auth/logout", method="DELETE", can_retry=False, timeout=VoltalisClientAiohttp.LOGOUT_TIMEOUT
            )
            self.__logger.info("Logout successful")
        finally:
            self.__storage["auth_token"] = None
            self.__storage["site_id"] = None

    async def __login_again(self, *, refused_token: SecretStr | None, failed_login_count: int) -> None:
        """
        Log in with the stored credentials, on the current site.
        refused_token is the token of the request that needs a new login (None if it had none), and failed_login_count
        the number of failed logins when it was sent.
        """

        async with self.__login_lock:
            current_token = self.__storage["auth_token"]
            if current_token is not None and current_token != refused_token:
                # Another request logged in while this one was waiting
                return
            username = self.__storage["username"]
            password = self.__storage["password"]
            if username is None or password is None:
                # Not an authentication error: the credentials are not wrong, the client was logged out
                raise HttpClientException("The Voltalis client is logged out")

            loop = asyncio.get_running_loop()
            is_refused = isinstance(self.__login_error, VoltalisAuthenticationException)
            if is_refused and loop.time() < self.__refused_until:
                raise VoltalisAuthenticationException(str(self.__login_error))
            if not is_refused and self.__failed_login_count != failed_login_count:
                # The login failed since this request was sent: do not send as many logins as running requests
                raise HttpClientException(f"The login failed: {self.__login_error}")

            try:
                await self.login(username=username, password=password, site_id=self.__storage["site_id"])
            except (HttpClientException, VoltalisException) as err:
                self.__failed_login_count += 1
                self.__login_error = err
                self.__refused_until = loop.time() + VoltalisClientAiohttp.REFUSED_LOGIN_DELAY
                raise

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
        kwargs.setdefault("timeout", VoltalisClientAiohttp.REQUEST_TIMEOUT)

        failed_login_count = self.__failed_login_count
        if self.__storage["auth_token"] is None and url != VoltalisClientAiohttp.LOGIN_ROUTE:
            await self.__login_again(refused_token=None, failed_login_count=failed_login_count)
        token = self.__storage["auth_token"]

        _headers = {
            **{
                "content-type": "application/json",
                "accept": "*/*",
            },
            **(headers or {}),
        }
        if token is not None:
            _headers["Authorization"] = f"Bearer {token.get_secret_value()}"

        _url = url
        if self.__storage["site_id"] is not None:
            _url = url.format(site_id=self.__storage["site_id"])

        try:
            response: HttpClientResponse[TData] = await super().send_request(
                url=_url,
                method=method,
                body=body,
                query_params=query_params,
                headers=_headers,
                **kwargs,
            )
        except HttpClientException as ex:
            if ex.response is None or ex.response.status != 401 or not can_retry:
                raise ex

            # Not a problem: the token expires regularly
            self.__logger.info("Authentication failed (401), retrying with new login...")
            # An authentication error is not caught: the user has to give new credentials
            await self.__login_again(refused_token=token, failed_login_count=failed_login_count)
            # Built again from the start, to send the new token
            return await self.send_request(
                url=url,
                method=method,
                body=body,
                query_params=query_params,
                headers=headers,
                can_retry=False,
                **kwargs,
            )

        return response
