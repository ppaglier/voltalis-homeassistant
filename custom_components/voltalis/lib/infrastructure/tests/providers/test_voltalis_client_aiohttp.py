import asyncio
import logging
import threading
from threading import Event, Thread, current_thread
from typing import AsyncGenerator
from unittest.mock import AsyncMock

import pytest
import pytest_asyncio
from aiohttp import ClientResponse, ClientSession, ClientTimeout
from pydantic import SecretStr

from custom_components.voltalis.lib.domain.shared.exceptions import (
    VoltalisAuthenticationException,
    VoltalisSiteNotFoundException,
    VoltalisValidationException,
)
from custom_components.voltalis.lib.domain.shared.providers.http_client import HttpClientException, HttpClientResponse
from custom_components.voltalis.lib.infrastructure.providers.voltalis_client_aiohttp import (
    VoltalisClientAiohttp,
)
from custom_components.voltalis.tests.utils.base_fixture import BaseFixture
from custom_components.voltalis.tests.utils.mock_http_server import MockHttpServer


@pytest.mark.integration
async def test_login_stores_token_and_site_id(fixture: "VoltalisClientFixture") -> None:
    """Test login stores token, site id, and credentials."""

    # Arrange
    fixture.given_login_ok(token="token-123", default_site_id="42")

    # Act
    await fixture.client.login(username="user", password=SecretStr("pass"))

    # Assert
    assert fixture.client.storage["username"] == "user"
    assert fixture.client.storage["password"] == SecretStr("pass")
    assert fixture.client.storage["auth_token"] == SecretStr("token-123")
    assert fixture.client.storage["site_id"] == "42"
    assert fixture.state["login_calls"] == 1
    assert fixture.state["me_calls"] == 1


@pytest.mark.integration
async def test_login_with_site_id_uses_given_site(fixture: "VoltalisClientFixture") -> None:
    """Test login with an explicit site id does not use the default site."""

    # Arrange
    fixture.given_login_ok(default_site_id="42", other_site_ids=["43"])

    # Act
    await fixture.client.login(username="user", password=SecretStr("pass"), site_id="43")

    # Assert
    assert fixture.client.storage["site_id"] == "43"
    assert fixture.state["me_calls"] == 0


@pytest.mark.integration
async def test_get_sites_returns_default_and_other_sites(fixture: "VoltalisClientFixture") -> None:
    """Test get_sites returns the default site first, then the other sites."""

    # Arrange
    fixture.given_login_ok(default_site_id="42", other_site_ids=["43", "44"])
    await fixture.client.login(username="user", password=SecretStr("pass"))

    # Act
    sites = await fixture.client.get_sites()

    # Assert
    assert [site.id for site in sites] == ["42", "43", "44"]
    assert [site.default for site in sites] == [True, False, False]
    assert sites[1].label == "1 rue de test, Paris (#43)"


@pytest.mark.integration
async def test_get_sites_invalid_payload_raises_validation_error(fixture: "VoltalisClientFixture") -> None:
    """Test that an invalid site in /api/account/me raises a VoltalisValidationException."""

    # Arrange
    fixture.given_login_ok(default_site_id="42")
    await fixture.client.login(username="user", password=SecretStr("pass"))
    fixture.server.set_request_handler(
        url="/api/account/me",
        method="GET",
        new_request_handler=MockHttpServer.RequestHandler(
            handle=lambda body, config: MockHttpServer.StubResponse(
                status_code=200, data={"defaultSite": {"id": "42"}, "otherSites": [{"name": "no id"}]}
            ),
        ),
    )

    # Act & Assert
    with pytest.raises(VoltalisValidationException):
        await fixture.client.get_sites()


@pytest.mark.integration
async def test_check_site(fixture: "VoltalisClientFixture") -> None:
    """Test that check_site accepts a site of the account and rejects any other one."""

    # Arrange
    fixture.given_login_ok(default_site_id="42", other_site_ids=["43"])
    await fixture.client.login(username="user", password=SecretStr("pass"), site_id="43")

    # Act & Assert
    await fixture.client.check_site("43")
    with pytest.raises(VoltalisSiteNotFoundException):
        await fixture.client.check_site("44")


@pytest.mark.integration
async def test_send_request_relogin_keeps_selected_site(fixture: "VoltalisClientFixture") -> None:
    """Test that a re-login after a 401 keeps the selected (non default) site."""

    # Arrange
    fixture.given_login_ok(default_site_id="42", other_site_ids=["43"])
    await fixture.client.login(username="user", password=SecretStr("pass"), site_id="43")

    calls = {"count": 0}

    def retry_handler(body: object, config: dict) -> MockHttpServer.StubResponse[dict]:
        calls["count"] += 1
        assert config["path_params"]["site_id"] == "43"
        if calls["count"] == 1:
            return MockHttpServer.StubResponse(status_code=401, data={"error": "unauthorized"})
        return MockHttpServer.StubResponse(status_code=200, data={"ok": True})

    fixture.server.set_request_handler(
        url="/api/site/{site_id}/retry",
        method="GET",
        new_request_handler=MockHttpServer.RequestHandler(handle=retry_handler),
    )

    # Act
    response: HttpClientResponse[dict] = await fixture.client.send_request(
        url="/api/site/{site_id}/retry", method="GET"
    )

    # Assert
    assert response.data == {"ok": True}
    assert fixture.client.storage["site_id"] == "43"


@pytest.mark.integration
async def test_get_access_token_unauthorized(fixture: "VoltalisClientFixture") -> None:
    """Test get_access_token raises on invalid credentials."""

    # Arrange
    fixture.given_login_unauthorized()

    # Act / Assert
    with pytest.raises(VoltalisAuthenticationException):
        await fixture.client.get_access_token(username="user", password=SecretStr("bad"))


@pytest.mark.integration
async def test_send_request_triggers_login_and_formats_site_id(fixture: "VoltalisClientFixture") -> None:
    """Test send_request triggers login and injects site_id into URLs."""

    # Arrange
    fixture.given_login_ok()
    fixture.client.storage["username"] = "user"
    fixture.client.storage["password"] = SecretStr("pass")

    def ping_handler(body: object, config: dict) -> MockHttpServer.StubResponse[dict]:
        assert fixture.state["login_calls"] == 1
        assert fixture.state["me_calls"] == 1
        assert config["path_params"]["site_id"] == "1"
        return MockHttpServer.StubResponse(status_code=200, data={"ok": True})

    fixture.server.set_request_handler(
        url="/api/site/{site_id}/ping",
        method="GET",
        new_request_handler=MockHttpServer.RequestHandler(handle=ping_handler),
    )

    # Act
    response: HttpClientResponse[dict] = await fixture.client.send_request(url="/api/site/{site_id}/ping", method="GET")

    # Assert
    assert response.data == {"ok": True}


@pytest.mark.integration
async def test_send_request_retries_on_401(fixture: "VoltalisClientFixture") -> None:
    """Test send_request retries once after a 401 response."""

    # Arrange
    fixture.given_login_ok(token="new-token", default_site_id="1")
    fixture.client.storage["username"] = "user"
    fixture.client.storage["password"] = SecretStr("pass")
    fixture.client.storage["auth_token"] = SecretStr("stale-token")
    fixture.client.storage["site_id"] = "1"

    calls = {"count": 0}

    def retry_handler(body: object, config: dict) -> MockHttpServer.StubResponse[dict]:
        calls["count"] += 1
        # Regression: the second request was sent with the old token
        if config["headers"]["Authorization"] != "Bearer new-token":
            return MockHttpServer.StubResponse(status_code=401, data={"error": "unauthorized"})
        return MockHttpServer.StubResponse(status_code=200, data={"ok": True})

    fixture.server.set_request_handler(
        url="/api/site/{site_id}/retry",
        method="GET",
        new_request_handler=MockHttpServer.RequestHandler(handle=retry_handler),
    )

    # Act
    response: HttpClientResponse[dict] = await fixture.client.send_request(
        url="/api/site/{site_id}/retry", method="GET"
    )

    # Assert
    assert response.data == {"ok": True}
    assert calls["count"] == 2
    assert fixture.state["login_calls"] == 1
    # The re-login keeps the current site, so the account sites are not fetched again
    assert fixture.state["me_calls"] == 0


@pytest.mark.integration
async def test_logout_clears_storage(fixture: "VoltalisClientFixture") -> None:
    """Test logout clears the storage when a token is present."""

    # Arrange
    fixture.client.storage["username"] = "user"
    fixture.client.storage["password"] = SecretStr("pass")
    fixture.client.storage["auth_token"] = SecretStr("token")
    fixture.client.storage["site_id"] = "1"
    fixture.server.set_request_handler(
        url="/auth/logout",
        method="DELETE",
        new_request_handler=MockHttpServer.RequestHandler(
            handle=lambda body, config: MockHttpServer.StubResponse(status_code=200)
        ),
    )

    # Act
    await fixture.client.logout()

    # Assert
    assert fixture.client.storage["username"] is None
    assert fixture.client.storage["password"] is None
    assert fixture.client.storage["auth_token"] is None
    assert fixture.client.storage["site_id"] is None


@pytest.mark.integration
async def test_logout_no_token_does_nothing(fixture: "VoltalisClientFixture") -> None:
    """Test logout does nothing when no token is present."""

    # Arrange
    fixture.client.storage["username"] = None
    fixture.client.storage["password"] = None
    fixture.client.storage["auth_token"] = None
    fixture.client.storage["site_id"] = None

    # Act
    await fixture.client.logout()

    # Assert
    assert fixture.client.storage["username"] is None
    assert fixture.client.storage["password"] is None
    assert fixture.client.storage["auth_token"] is None
    assert fixture.client.storage["site_id"] is None


@pytest.mark.integration
async def test_send_request_non_retryable_401(fixture: "VoltalisClientFixture") -> None:
    """Test send_request does not retry on 401 if can_retry is False."""

    # Arrange
    fixture.given_login_ok()
    fixture.client.storage["username"] = "user"
    fixture.client.storage["password"] = SecretStr("pass")
    fixture.client.storage["auth_token"] = SecretStr("stale-token")
    fixture.client.storage["site_id"] = "1"

    def unauthorized_handler(body: object, config: dict) -> MockHttpServer.StubResponse[dict]:
        return MockHttpServer.StubResponse(status_code=401, data={"error": "unauthorized"})

    fixture.server.set_request_handler(
        url="/api/site/{site_id}/no-retry",
        method="GET",
        new_request_handler=MockHttpServer.RequestHandler(handle=unauthorized_handler),
    )

    # Act / Assert
    with pytest.raises(HttpClientException):
        await fixture.client.send_request(url="/api/site/{site_id}/no-retry", method="GET", can_retry=False)


@pytest.mark.integration
async def test_http_exception_does_not_keep_the_bearer_token(fixture: "VoltalisClientFixture") -> None:
    """The Authorization header must be masked in the exception's request details."""

    # Arrange
    fixture.client.storage["auth_token"] = SecretStr("secret-token")
    fixture.client.storage["site_id"] = "1"

    def server_error_handler(body: object, config: dict) -> MockHttpServer.StubResponse[dict]:
        return MockHttpServer.StubResponse(status_code=500, data={})

    fixture.server.set_request_handler(
        url="/api/site/{site_id}/error",
        method="GET",
        new_request_handler=MockHttpServer.RequestHandler(handle=server_error_handler),
    )

    # Act
    with pytest.raises(HttpClientException) as exc_info:
        await fixture.client.send_request(url="/api/site/{site_id}/error", method="GET")

    # Assert
    assert exc_info.value.request is not None
    headers = exc_info.value.request["headers"]
    assert headers["Authorization"] == "***"
    assert "secret-token" not in str(exc_info.value.request)


@pytest.mark.integration
async def test_timeout_raises_http_client_exception(fixture: "VoltalisClientFixture") -> None:
    """Test the total timeout is a connection error like the others."""

    # Arrange
    fixture.given_login_ok()
    await fixture.client.login(username="user", password=SecretStr("pass"))

    client_gave_up = Event()
    server_threads: list[Thread] = []

    def slow_answer(body: object, config: dict) -> MockHttpServer.StubResponse:
        server_threads.append(current_thread())
        client_gave_up.wait(timeout=5)
        return MockHttpServer.StubResponse(status_code=200)

    fixture.server.set_request_handler(
        url="/api/slow", method="GET", new_request_handler=MockHttpServer.RequestHandler(handle=slow_answer)
    )

    # Act & Assert
    with pytest.raises(HttpClientException, match="Timeout during GET .*/api/slow"):
        await fixture.client.send_request(url="/api/slow", method="GET", timeout=ClientTimeout(total=0.1))

    # Leave no request running after the test
    client_gave_up.set()
    for thread in server_threads:
        thread.join(timeout=5)


@pytest.mark.integration
async def test_send_request_raises_when_the_login_is_no_longer_valid(fixture: "VoltalisClientFixture") -> None:
    """An expired session that cannot be renewed is an authentication error, not a connection error."""

    # Arrange
    fixture.given_login_ok()
    await fixture.client.login(username="user", password=SecretStr("pass"))
    fixture.given_unauthorized("/api/expired", "GET")
    fixture.given_unauthorized("/auth/login", "POST")

    # Act & Assert
    with pytest.raises(VoltalisAuthenticationException):
        await fixture.client.send_request(url="/api/expired", method="GET")


@pytest.mark.integration
async def test_send_request_does_not_log_in_after_a_logout(fixture: "VoltalisClientFixture") -> None:
    """A request made or still running after the logout must not log in with empty credentials."""

    # Arrange: the logout answers after another request was refused
    fixture.given_login_ok()
    await fixture.client.login(username="user", password=SecretStr("pass"))
    fixture.given_unauthorized("/api/expired", "GET")
    request_refused = Event()

    def logout_handler(body: object, config: dict) -> MockHttpServer.StubResponse:
        request_refused.wait(timeout=5)
        return MockHttpServer.StubResponse(status_code=200)

    fixture.server.set_request_handler(
        url="/auth/logout", method="DELETE", new_request_handler=MockHttpServer.RequestHandler(handle=logout_handler)
    )

    # Act & Assert
    logout = asyncio.create_task(fixture.client.logout())
    await asyncio.sleep(0)
    with pytest.raises(HttpClientException):
        await fixture.client.send_request(url="/api/expired", method="GET")
    request_refused.set()
    await logout
    with pytest.raises(HttpClientException, match="logged out"):
        await fixture.client.send_request(url="/api/expired", method="GET")

    assert fixture.state["login_calls"] == 1


@pytest.mark.integration
async def test_logout_forgets_the_session_when_the_server_does_not_answer(
    fixture: "VoltalisClientFixture", monkeypatch: pytest.MonkeyPatch
) -> None:
    """The logout gives up after its own timeout, and the session is forgotten anyway."""

    # Arrange
    monkeypatch.setattr(VoltalisClientAiohttp, "LOGOUT_TIMEOUT", ClientTimeout(total=0.1))
    fixture.given_login_ok()
    await fixture.client.login(username="user", password=SecretStr("pass"))
    client_gave_up = Event()
    server_threads: list[Thread] = []

    def slow_answer(body: object, config: dict) -> MockHttpServer.StubResponse:
        server_threads.append(current_thread())
        client_gave_up.wait(timeout=5)
        return MockHttpServer.StubResponse(status_code=200)

    fixture.server.set_request_handler(
        url="/auth/logout", method="DELETE", new_request_handler=MockHttpServer.RequestHandler(handle=slow_answer)
    )

    # Act & Assert
    with pytest.raises(HttpClientException, match="Timeout"):
        await fixture.client.logout()
    assert all(value is None for value in fixture.client.storage.values())

    # Leave no request running after the test
    client_gave_up.set()
    for thread in server_threads:
        thread.join(timeout=5)


@pytest.mark.integration
async def test_login_does_not_loop_when_the_account_is_refused(fixture: "VoltalisClientFixture") -> None:
    """Regression: a 401 on the account sites logged in again, which asked for the account sites again."""

    # Arrange
    fixture.given_login_ok()
    fixture.given_unauthorized("/api/account/me", "GET")

    # Act & Assert
    with pytest.raises(HttpClientException):
        await fixture.client.login(username="user", password=SecretStr("pass"))
    assert fixture.state["login_calls"] == 1


@pytest.mark.integration
async def test_a_login_that_ends_after_the_logout_is_ignored(
    fixture: "VoltalisClientFixture", monkeypatch: pytest.MonkeyPatch
) -> None:
    """Regression: it stored the credentials and the token again."""

    # Arrange: an expired session is renewed
    fixture.given_login_ok()
    await fixture.client.login(username="user", password=SecretStr("pass"))
    fixture.given_unauthorized("/api/expired", "GET")
    fixture.server.set_request_handler(
        url="/auth/logout",
        method="DELETE",
        new_request_handler=MockHttpServer.RequestHandler(
            handle=lambda body, config: MockHttpServer.StubResponse(status_code=200)
        ),
    )
    login_answered = asyncio.Event()
    logged_out = asyncio.Event()
    get_access_token = fixture.client.get_access_token

    async def slow_get_access_token(*, username: str, password: SecretStr) -> SecretStr:
        token = await get_access_token(username=username, password=password)
        login_answered.set()
        await logged_out.wait()
        return token

    monkeypatch.setattr(fixture.client, "get_access_token", slow_get_access_token)
    request: asyncio.Task[HttpClientResponse[dict]] = asyncio.create_task(
        fixture.client.send_request(url="/api/expired", method="GET")
    )
    await login_answered.wait()

    # Act
    await fixture.client.logout()
    logged_out.set()

    # Assert
    with pytest.raises(HttpClientException, match="logged out"):
        await request
    assert all(value is None for value in fixture.client.storage.values())


@pytest.mark.integration
@pytest.mark.parametrize("is_refused", [False, True])
async def test_requests_refused_together_log_in_once(fixture: "VoltalisClientFixture", is_refused: bool) -> None:
    """Regression: each one logged in again, with a wrong password too, which can lock the account."""

    # Arrange
    fixture.given_login_ok(token="new-token")
    fixture.client.storage["username"] = "user"
    fixture.client.storage["password"] = SecretStr("pass")
    fixture.client.storage["auth_token"] = SecretStr("expired-token")
    fixture.client.storage["site_id"] = "1"
    if is_refused:
        fixture.given_login_unauthorized()

    def handler(body: object, config: dict) -> MockHttpServer.StubResponse[dict]:
        is_valid = config["headers"]["Authorization"] == "Bearer new-token"
        return MockHttpServer.StubResponse(status_code=200 if is_valid else 401, data={"ok": True})

    fixture.server.set_request_handler(
        url="/api/data", method="GET", new_request_handler=MockHttpServer.RequestHandler(handle=handler)
    )

    # Act
    results: list[HttpClientResponse[dict] | BaseException] = await asyncio.gather(
        *(fixture.client.send_request(url="/api/data", method="GET") for _ in range(5)), return_exceptions=True
    )

    # Assert
    assert fixture.server.get_requested_paths().count("/auth/login") == 1
    expected_type = VoltalisAuthenticationException if is_refused else HttpClientResponse
    assert [type(result) for result in results] == [expected_type] * 5


@pytest.mark.integration
@pytest.mark.parametrize("answer", [None, {}, {"token": None}, {"token": ""}, ["token"]])
async def test_login_without_token_raises_http_client_exception(
    fixture: "VoltalisClientFixture", answer: object
) -> None:
    """Regression: an unexpected answer was an unknown error, not a connection error."""

    fixture.server.set_request_handler(
        url="/auth/login",
        method="POST",
        new_request_handler=MockHttpServer.RequestHandler(
            handle=lambda body, config: MockHttpServer.StubResponse(status_code=200, data=answer)
        ),
    )
    with pytest.raises(HttpClientException):
        await fixture.client.login(username="user", password=SecretStr("pass"))


@pytest.mark.integration
async def test_unreadable_json_raises_http_client_exception(
    fixture: "VoltalisClientFixture", monkeypatch: pytest.MonkeyPatch
) -> None:
    """Regression: a truncated answer was an unknown error, logged with a stack trace."""

    fixture.given_login_ok()
    await fixture.client.login(username="user", password=SecretStr("pass"))
    fixture.server.set_request_handler(
        url="/api/data",
        method="GET",
        new_request_handler=MockHttpServer.RequestHandler(
            handle=lambda body, config: MockHttpServer.StubResponse(status_code=200, data={"ok": True})
        ),
    )
    monkeypatch.setattr(ClientResponse, "json", AsyncMock(side_effect=ValueError("truncated")))
    with pytest.raises(HttpClientException, match="Unreadable answer to GET"):
        await fixture.client.send_request(url="/api/data", method="GET")


@pytest.mark.integration
@pytest.mark.parametrize("account", [{}, {"error": "maintenance"}, {"defaultSite": {"id": None}}])
async def test_get_sites_refuses_an_account_without_the_site_keys(
    fixture: "VoltalisClientFixture", account: dict
) -> None:
    """Regression: an unexpected answer looked like an account without site, and a null id became "None"."""

    fixture.given_login_ok()
    await fixture.client.login(username="user", password=SecretStr("pass"))
    fixture.server.set_request_handler(
        url="/api/account/me",
        method="GET",
        new_request_handler=MockHttpServer.RequestHandler(
            handle=lambda body, config: MockHttpServer.StubResponse(status_code=200, data=account)
        ),
    )
    with pytest.raises(VoltalisValidationException):
        await fixture.client.get_sites()


@pytest.mark.integration
@pytest.mark.parametrize("status_code,expected_logins", [(401, 1), (429, 2)])
async def test_a_failed_login_is_shared_and_refused_credentials_are_not_sent_again(
    fixture: "VoltalisClientFixture", status_code: int, expected_logins: int
) -> None:
    """Regression: each waiting request logged in again after a failure, and a wrong password was sent every minute."""

    # Arrange
    fixture.given_login_ok()
    await fixture.client.login(username="user", password=SecretStr("pass"))
    fixture.given_unauthorized("/api/expired", "GET")
    fixture.server.set_request_handler(
        url="/auth/login",
        method="POST",
        new_request_handler=MockHttpServer.RequestHandler(
            handle=lambda body, config: MockHttpServer.StubResponse(status_code=status_code)
        ),
    )

    def get_login_count() -> int:
        return fixture.server.get_requested_paths().count("/auth/login") - 1

    async def send_requests() -> None:
        results: list[HttpClientResponse[dict] | BaseException] = await asyncio.gather(
            *(fixture.client.send_request(url="/api/expired", method="GET") for _ in range(4)), return_exceptions=True
        )
        expected_type = VoltalisAuthenticationException if status_code == 401 else HttpClientException
        assert [type(result) for result in results] == [expected_type] * 4

    # Act & Assert
    await send_requests()
    assert get_login_count() == 1
    await send_requests()
    assert get_login_count() == expected_logins


@pytest.mark.integration
async def test_a_failed_login_is_shared_with_the_requests_sent_before_it(
    fixture: "VoltalisClientFixture",
) -> None:
    """Regression: requests sent together but refused one after the other each logged in again."""

    fixture.given_login_ok()
    await fixture.client.login(username="user", password=SecretStr("pass"))
    answers = [threading.Event() for _ in range(3)]  # The server answers in threads

    def refuse_later(body: object, config: dict) -> MockHttpServer.StubResponse:
        answers[int(config["path_params"]["index"])].wait(timeout=5)
        return MockHttpServer.StubResponse(status_code=401)

    fixture.server.set_request_handler(
        url="/api/expired/{index}", method="GET", new_request_handler=MockHttpServer.RequestHandler(handle=refuse_later)
    )
    fixture.server.set_request_handler(
        url="/auth/login",
        method="POST",
        new_request_handler=MockHttpServer.RequestHandler(
            handle=lambda body, config: MockHttpServer.StubResponse(status_code=503)
        ),
    )
    requests: list[asyncio.Task[HttpClientResponse[dict]]] = [
        asyncio.create_task(fixture.client.send_request(url=f"/api/expired/{index}", method="GET"))
        for index in range(len(answers))
    ]
    while sum(path.startswith("/api/expired") for path in fixture.server.get_requested_paths()) < len(answers):
        await asyncio.sleep(0.01)
    for answer, request in zip(answers, requests, strict=True):
        answer.set()
        with pytest.raises(HttpClientException):
            await request
    assert fixture.server.get_requested_paths().count("/auth/login") == 2


@pytest.mark.integration
async def test_refused_credentials_are_tried_again_later(
    fixture: "VoltalisClientFixture", monkeypatch: pytest.MonkeyPatch
) -> None:
    """Voltalis can refuse them by mistake: the client recovers on its own."""

    monkeypatch.setattr(VoltalisClientAiohttp, "REFUSED_LOGIN_DELAY", 0)
    fixture.given_login_ok()
    await fixture.client.login(username="user", password=SecretStr("pass"))
    fixture.client.storage["auth_token"] = None
    fixture.given_login_unauthorized()
    with pytest.raises(VoltalisAuthenticationException):
        await fixture.client.send_request(url="/api/account/me", method="GET")

    fixture.given_login_ok()
    assert (await fixture.client.send_request(url="/api/account/me", method="GET")).status == 200


class VoltalisClientFixture(BaseFixture):
    """VoltalisClientAiohttp fixture."""

    def __init__(self) -> None:
        super().__init__()
        self.logger = logging.getLogger("VoltalisClientFixture")
        self.server = MockHttpServer(logger=self.logger)
        self.state: dict[str, int] = {}

    async def async_before_all(self) -> None:
        self.server.start_server()
        self.client_session = ClientSession()
        self.client = VoltalisClientAiohttp(
            session=self.client_session,
            base_url=self.server.get_full_url(),
            logger=self.logger,
        )

    async def async_after_all(self) -> None:
        if self.client_session is not None:
            await self.client_session.close()
        self.server.stop_server()

    def given_unauthorized(self, url: str, method: str) -> None:
        """Make a route answer 401."""

        self.server.set_request_handler(
            url=url,
            method=method,
            new_request_handler=MockHttpServer.RequestHandler(
                handle=lambda body, config: MockHttpServer.StubResponse(status_code=401)
            ),
        )

    def before_each(self) -> None:
        self.server.reset_request_handlers()
        self.state = {"login_calls": 0, "me_calls": 0}

        assert self.client is not None
        self.client.storage["username"] = None
        self.client.storage["password"] = None
        self.client.storage["auth_token"] = None
        self.client.storage["site_id"] = None

    # --------------------------------------
    # Arrange
    # --------------------------------------
    def given_login_ok(
        self,
        *,
        token: str = "fake-token",
        default_site_id: str = "1",
        other_site_ids: list[str] | None = None,
    ) -> None:
        def login_handler(body: object, config: dict) -> MockHttpServer.StubResponse[dict]:
            self.state["login_calls"] += 1
            return MockHttpServer.StubResponse(status_code=200, data={"token": token})

        def me_handler(body: object, config: dict) -> MockHttpServer.StubResponse[dict]:
            self.state["me_calls"] += 1
            return MockHttpServer.StubResponse(
                status_code=200,
                data={
                    "defaultSite": {"id": default_site_id, "address": "1 rue de test", "city": "Paris"},
                    "otherSites": [
                        {"id": site_id, "address": "1 rue de test", "city": "Paris", "name": None}
                        for site_id in other_site_ids or []
                    ],
                },
            )

        self.server.set_request_handler(
            url="/auth/login",
            method="POST",
            new_request_handler=MockHttpServer.RequestHandler(handle=login_handler, with_body=True),
        )
        self.server.set_request_handler(
            url="/api/account/me",
            method="GET",
            new_request_handler=MockHttpServer.RequestHandler(handle=me_handler),
        )

    def given_login_unauthorized(self) -> None:
        self.server.set_request_handler(
            url="/auth/login",
            method="POST",
            new_request_handler=MockHttpServer.RequestHandler(
                handle=lambda body, config: MockHttpServer.StubResponse(status_code=401, data={"error": "invalid"}),
                with_body=True,
            ),
        )


pytestmark = [pytest.mark.asyncio(loop_scope="module"), pytest.mark.enable_socket]


@pytest_asyncio.fixture(scope="module", loop_scope="module")
async def fixture_all() -> AsyncGenerator[VoltalisClientFixture, None]:
    """Before all tests, start the server. Then after all tests, stop the server."""
    fixture = VoltalisClientFixture()
    await fixture.async_before_all()
    yield fixture
    await fixture.async_after_all()


@pytest.fixture(scope="function")
async def fixture(fixture_all: VoltalisClientFixture) -> AsyncGenerator[VoltalisClientFixture, None]:
    """Before each test, reset server handlers and client storage."""
    fixture_all.before_each()
    yield fixture_all
