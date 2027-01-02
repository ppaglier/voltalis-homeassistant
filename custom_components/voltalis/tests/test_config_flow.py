"""Tests for the Voltalis config flow."""

from collections.abc import AsyncGenerator
from unittest.mock import AsyncMock

import pytest
from homeassistant import config_entries
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType, InvalidData
from pytest_homeassistant.common import MockConfigEntry

from custom_components.voltalis.apps.home_assistant.tests.home_assistant_fixture import HomeAssistantFixture
from custom_components.voltalis.const import DOMAIN
from custom_components.voltalis.lib.domain.shared.exceptions import (
    VoltalisAuthenticationException,
    VoltalisSiteNotFoundException,
)
from custom_components.voltalis.lib.domain.shared.providers.http_client import HttpClientException
from custom_components.voltalis.lib.infrastructure.dtos.voltalis_api.voltalis_site import VoltalisSiteDto
from custom_components.voltalis.lib.infrastructure.providers.voltalis_client_aiohttp import VoltalisClientAiohttp


@pytest.mark.e2e
async def test_form_user_input_none(fixture: HomeAssistantFixture) -> None:
    """Test that the form is shown when user_input is None."""

    # Start the flow via Home Assistant to ensure proper context handling
    init_result = await fixture.hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    assert init_result["type"] == FlowResultType.FORM
    assert init_result["step_id"] == "user"
    assert init_result["data_schema"] is not None

    # Check that the schema contains the required fields
    schema_keys = [key.schema for key in init_result["data_schema"].schema.keys()]
    assert "username" in schema_keys
    assert "password" in schema_keys

    # Submit user input to complete the flow
    result = await fixture.hass.config_entries.flow.async_configure(
        init_result["flow_id"],
        user_input=None,
    )
    assert result["type"] == FlowResultType.FORM


@pytest.mark.e2e
async def test_config_flow_creates_entry(fixture: HomeAssistantFixture) -> None:
    """Test that the config flow creates an entry successfully using the flow manager."""

    # Reset and configure the mock server
    fixture.voltalis_server.given_login_ok()

    # Start the flow via Home Assistant to ensure proper context handling
    init_result = await fixture.hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    assert init_result["type"] == FlowResultType.FORM
    assert init_result["step_id"] == "user"
    assert init_result["data_schema"] is not None

    # Submit user input to complete the flow
    result = await fixture.hass.config_entries.flow.async_configure(
        init_result["flow_id"],
        user_input={
            "username": "test@example.com",
            "password": "secret",
        },
    )
    assert result["type"] == FlowResultType.CREATE_ENTRY
    assert result["title"] == "test@example.com (1)"
    assert result["data"]["username"] == "test@example.com"
    assert result["data"]["password"] == "secret"
    assert result["data"]["site_id"] == "1"
    assert result["result"].unique_id == "test@example.com_1"


CREDENTIALS = {
    "username": "test@example.com",
    "password": "secret",
}


async def _start_user_flow(fixture: HomeAssistantFixture) -> dict:
    init_result = await fixture.hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    return dict(await fixture.hass.config_entries.flow.async_configure(init_result["flow_id"], user_input=CREDENTIALS))


def _site_options(result: dict) -> list[str]:
    schema = result["data_schema"].schema
    key = next(key for key in schema.keys() if key.schema == "site_id")
    return list(schema[key].container.keys())


@pytest.mark.e2e
async def test_config_flow_account_without_site_shows_no_sites(fixture: HomeAssistantFixture) -> None:
    """Test that an account with no site at all shows the no_sites error."""

    fixture.voltalis_server.given_login_ok()
    fixture.voltalis_server.given_account_payload({"defaultSite": None, "otherSites": []})

    result = await _start_user_flow(fixture)
    assert result["type"] == FlowResultType.FORM
    assert result["step_id"] == "user"
    assert result["errors"] == {"base": "no_sites"}


@pytest.mark.e2e
async def test_config_flow_multi_site_shows_site_step(fixture: HomeAssistantFixture) -> None:
    """Test that an account with several sites has to choose the site to add."""

    fixture.voltalis_server.given_login_ok(other_site_ids=["2"])

    result = await _start_user_flow(fixture)
    assert result["type"] == FlowResultType.FORM
    assert result["step_id"] == "site"
    assert _site_options(result) == ["1", "2"]

    result2 = await fixture.hass.config_entries.flow.async_configure(result["flow_id"], user_input={"site_id": "2"})
    assert result2["type"] == FlowResultType.CREATE_ENTRY
    assert result2["title"] == "test@example.com (2)"
    assert result2["data"] == {"username": "test@example.com", "password": "secret", "site_id": "2"}
    assert result2["result"].unique_id == "test@example.com_2"


@pytest.mark.e2e
async def test_config_flow_multi_site_only_offers_remaining_sites(fixture: HomeAssistantFixture) -> None:
    """Test that already configured sites are not offered again, and abort when all are configured."""

    fixture.voltalis_server.given_login_ok(other_site_ids=["2"])

    # Add the second site
    result = await _start_user_flow(fixture)
    await fixture.hass.config_entries.flow.async_configure(result["flow_id"], user_input={"site_id": "2"})

    # Only the first site is left
    result = await _start_user_flow(fixture)
    assert result["step_id"] == "site"
    assert _site_options(result) == ["1"]
    result2 = await fixture.hass.config_entries.flow.async_configure(result["flow_id"], user_input={"site_id": "1"})
    assert result2["type"] == FlowResultType.CREATE_ENTRY
    assert result2["data"]["site_id"] == "1"

    # Everything is configured
    result = await _start_user_flow(fixture)
    assert result["type"] == FlowResultType.ABORT
    assert result["reason"] == "already_configured"

    assert len(fixture.hass.config_entries.async_entries(DOMAIN)) == 2


@pytest.mark.e2e
async def test_config_flow_legacy_entry_counts_as_default_site(fixture: HomeAssistantFixture) -> None:
    """Test that an entry created before multi-site support (no site id) is seen as the default site."""

    fixture.voltalis_server.given_login_ok(other_site_ids=["2"])
    MockConfigEntry(
        domain=DOMAIN,
        unique_id="test@example.com",
        title="test@example.com",
        data={"username": "test@example.com", "password": "secret"},
    ).add_to_hass(fixture.hass)

    result = await _start_user_flow(fixture)
    assert result["type"] == FlowResultType.FORM
    assert result["step_id"] == "site"
    assert _site_options(result) == ["2"]


@pytest.mark.e2e
async def test_config_flow_site_configured_by_another_account_is_not_offered(fixture: HomeAssistantFixture) -> None:
    """Test that a site already added with another account is not offered again (its unique IDs would collide)."""

    fixture.voltalis_server.given_login_ok(other_site_ids=["2"])
    MockConfigEntry(
        domain=DOMAIN,
        unique_id="other@example.com_2",
        title="other@example.com",
        data={"username": "other@example.com", "password": "secret", "site_id": "2"},
    ).add_to_hass(fixture.hass)

    result = await _start_user_flow(fixture)
    assert result["type"] == FlowResultType.FORM
    assert result["step_id"] == "site"
    assert _site_options(result) == ["1"]


@pytest.mark.e2e
async def test_step_reconfigure_keeps_site(fixture: HomeAssistantFixture) -> None:
    """Test that reconfiguring the credentials keeps the selected site."""

    fixture.voltalis_server.given_login_ok(other_site_ids=["2"])
    result = await _start_user_flow(fixture)
    result = dict(
        await fixture.hass.config_entries.flow.async_configure(result["flow_id"], user_input={"site_id": "2"})
    )
    entry_id = result["result"].entry_id

    init_result = await fixture.hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_RECONFIGURE, "entry_id": entry_id}
    )
    result2 = await fixture.hass.config_entries.flow.async_configure(
        init_result["flow_id"], user_input={**CREDENTIALS, "password": "newsecret"}
    )
    assert result2["type"] == FlowResultType.ABORT
    assert result2["reason"] == "reconfigure_successful"

    updated_entry = fixture.hass.config_entries.async_get_entry(entry_id)
    assert updated_entry is not None
    assert updated_entry.data == {"username": "test@example.com", "password": "newsecret", "site_id": "2"}
    assert updated_entry.title == "test@example.com (2)"


@pytest.mark.e2e
@pytest.mark.parametrize(
    ("current_title", "expected_title"),
    [
        ("test@example.com (2)", "new@example.com (2)"),
        ("My second home", "My second home"),
    ],
)
async def test_step_reconfigure_title_follows_new_username(
    fixture: HomeAssistantFixture, current_title: str, expected_title: str
) -> None:
    """Test that the default title follows a new username, and that a title set by the user is kept."""

    fixture.voltalis_server.given_login_ok(other_site_ids=["2"])
    result = await _start_user_flow(fixture)
    result = dict(
        await fixture.hass.config_entries.flow.async_configure(result["flow_id"], user_input={"site_id": "2"})
    )
    entry = result["result"]
    fixture.hass.config_entries.async_update_entry(entry, title=current_title)

    init_result = await fixture.hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_RECONFIGURE, "entry_id": entry.entry_id}
    )
    result2 = await fixture.hass.config_entries.flow.async_configure(
        init_result["flow_id"], user_input={**CREDENTIALS, "username": "new@example.com"}
    )
    assert result2["reason"] == "reconfigure_successful"
    assert entry.title == expected_title


@pytest.mark.e2e
@pytest.mark.parametrize(
    ("current_title", "expected_title"),
    # The site is added to the default title at the next setup
    [("test@example.com", "new@example.com (1)"), ("My home", "My home")],
)
async def test_step_reconfigure_title_of_a_legacy_entry(
    fixture: HomeAssistantFixture, current_title: str, expected_title: str
) -> None:
    """Test that an entry created before multi-site support also follows a new username."""

    fixture.voltalis_server.given_login_ok()
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id="test@example.com",
        title=current_title,
        data={"username": "test@example.com", "password": "secret"},
    )
    entry.add_to_hass(fixture.hass)

    init_result = await fixture.hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_RECONFIGURE, "entry_id": entry.entry_id}
    )
    result = await fixture.hass.config_entries.flow.async_configure(
        init_result["flow_id"], user_input={**CREDENTIALS, "username": "new@example.com"}
    )
    await fixture.hass.async_block_till_done(True)

    assert result["reason"] == "reconfigure_successful"
    assert entry.title == expected_title


@pytest.mark.e2e
async def test_step_reconfigure_site_not_found(fixture: HomeAssistantFixture) -> None:
    """Test that reconfiguring with an account that no longer has the site shows an error."""

    fixture.voltalis_server.given_login_ok(other_site_ids=["2"])
    result = await _start_user_flow(fixture)
    result = dict(
        await fixture.hass.config_entries.flow.async_configure(result["flow_id"], user_input={"site_id": "2"})
    )
    entry_id = result["result"].entry_id

    # The site "2" is no longer on the account
    fixture.voltalis_server.given_login_ok()

    init_result = await fixture.hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_RECONFIGURE, "entry_id": entry_id}
    )
    result2 = await fixture.hass.config_entries.flow.async_configure(init_result["flow_id"], user_input=CREDENTIALS)
    assert result2["type"] == FlowResultType.FORM
    assert result2["errors"] == {"base": "site_not_found"}

    # The account has access to the site again
    fixture.voltalis_server.given_login_ok(other_site_ids=["2"])
    result2 = await fixture.hass.config_entries.flow.async_configure(init_result["flow_id"], user_input=CREDENTIALS)
    assert (result2["type"], result2["reason"]) == (FlowResultType.ABORT, "reconfigure_successful")


@pytest.mark.e2e
@pytest.mark.parametrize("exception_type", ["invalid_auth", "cannot_connect", "unknown"])
async def test_form_errors(
    fixture: HomeAssistantFixture,
    exception_type: str,
) -> None:
    """Test that errors are handled correctly in the config flow."""

    # Configure the server based on the error type being tested
    fixture.voltalis_server.given_login_failure(exception_type)

    # Start the flow via Home Assistant to ensure proper context handling
    init_result = await fixture.hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    assert init_result["type"] == FlowResultType.FORM
    assert init_result["step_id"] == "user"

    # Submit user input to complete the flow
    result = await fixture.hass.config_entries.flow.async_configure(
        init_result["flow_id"],
        user_input={
            "username": "test@example.com",
            "password": "secret",
        },
    )
    assert result["type"] == FlowResultType.FORM
    assert isinstance(result["errors"], dict), result["errors"]
    # Note: "unknown" error type in this test will also result in "cannot_connect" error
    # because HTTP 500 errors from a real server become HttpClientException which maps to "cannot_connect"
    expected_error = "cannot_connect" if exception_type == "unknown" else exception_type
    assert result["errors"]["base"] == expected_error


@pytest.mark.e2e
@pytest.mark.parametrize(
    "error,expected_error",
    [
        (VoltalisAuthenticationException("refused"), "invalid_auth"),
        (HttpClientException("down"), "cannot_connect"),
        (VoltalisSiteNotFoundException("none"), "no_sites"),
        (ValueError("bug"), "unknown"),
    ],
)
async def test_form_recovers_from_an_error(
    fixture: HomeAssistantFixture, monkeypatch: pytest.MonkeyPatch, error: Exception, expected_error: str
) -> None:
    """The user can submit the same form again once the cause is fixed."""

    fixture.voltalis_server.given_login_ok()
    with monkeypatch.context() as context:
        context.setattr(VoltalisClientAiohttp, "login", AsyncMock(side_effect=error))
        result = await _start_user_flow(fixture)
    assert result["type"] == FlowResultType.FORM
    assert result["errors"] == {"base": expected_error}

    result2 = await fixture.hass.config_entries.flow.async_configure(result["flow_id"], user_input=CREDENTIALS)

    assert result2["type"] == FlowResultType.CREATE_ENTRY
    assert result2["result"].unique_id == "test@example.com_1"


@pytest.mark.e2e
async def test_form_refuses_an_account_that_lost_its_sites(
    fixture: HomeAssistantFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The login uses the default site: the list can only be empty if it changed in between."""

    fixture.voltalis_server.given_login_ok()
    site = VoltalisSiteDto.model_validate({"id": "1", "default": True})
    monkeypatch.setattr(VoltalisClientAiohttp, "get_sites", AsyncMock(side_effect=[[site], []]))

    result = await _start_user_flow(fixture)

    assert result["errors"] == {"base": "no_sites"}


@pytest.mark.e2e
@pytest.mark.parametrize("field", ["username", "password"])
async def test_form_refuses_an_empty_field(fixture: HomeAssistantFixture, field: str) -> None:
    """Home Assistant only checks that the fields are present."""

    init_result = await fixture.hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    result = await fixture.hass.config_entries.flow.async_configure(
        init_result["flow_id"], user_input={**CREDENTIALS, field: ""}
    )

    assert result["type"] == FlowResultType.FORM
    assert result["errors"] == {"base": "missing_fields"}

    fixture.voltalis_server.given_login_ok()
    result = await fixture.hass.config_entries.flow.async_configure(init_result["flow_id"], user_input=CREDENTIALS)
    assert result["type"] == FlowResultType.CREATE_ENTRY


@pytest.mark.e2e
async def test_form_accepts_an_account_whose_logout_fails(fixture: HomeAssistantFixture) -> None:
    """The credentials were checked: the session ends by itself."""

    fixture.voltalis_server.given_login_ok()
    fixture.voltalis_server.given_logout_failure()

    result = await _start_user_flow(fixture)

    assert result["type"] == FlowResultType.CREATE_ENTRY


@pytest.mark.e2e
async def test_already_configured(fixture: HomeAssistantFixture) -> None:
    """Test that we abort if already configured."""

    fixture.voltalis_server.given_login_ok()

    credentials = {
        "username": "test@example.com",
        "password": "secret",
    }

    # Start the first flow and create an entry
    init_result = await fixture.hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    assert init_result["type"] == FlowResultType.FORM
    assert init_result["step_id"] == "user"
    assert init_result["data_schema"] is not None

    # Submit user input to complete the first flow
    result = await fixture.hass.config_entries.flow.async_configure(
        init_result["flow_id"],
        user_input=credentials,
    )
    assert result["type"] == FlowResultType.CREATE_ENTRY

    # Start a second flow with the same credentials
    init_result2 = await fixture.hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    assert init_result2["type"] == FlowResultType.FORM
    assert init_result2["step_id"] == "user"

    # Submit the same credentials - should abort because already configured
    result2 = await fixture.hass.config_entries.flow.async_configure(
        init_result2["flow_id"],
        user_input=credentials,
    )
    assert result2["type"] == FlowResultType.ABORT
    assert result2["reason"] == "already_configured"


@pytest.mark.e2e
async def test_step_reconfigure_success(fixture: HomeAssistantFixture) -> None:
    """Test reconfigure flow updates existing entry."""

    fixture.voltalis_server.given_login_ok()

    credentials = {
        "username": "test@example.com",
        "password": "secret",
    }

    # Start the first flow and create an entry
    init_result = await fixture.hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    assert init_result["type"] == FlowResultType.FORM
    assert init_result["step_id"] == "user"
    assert init_result["data_schema"] is not None

    # Submit user input to complete the first flow
    result = await fixture.hass.config_entries.flow.async_configure(
        init_result["flow_id"],
        user_input=credentials,
    )
    assert result["type"] == FlowResultType.CREATE_ENTRY

    # Start a second flow with the same credentials
    init_result2 = await fixture.hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_RECONFIGURE, "entry_id": result["result"].entry_id}
    )
    assert init_result2["type"] == FlowResultType.FORM
    assert init_result2["step_id"] == "reconfigure"

    # Submit new credentials - should abort because reconfiguration successful
    new_credentials = credentials.copy()
    new_credentials.update({"password": "newsecret"})
    result2 = await fixture.hass.config_entries.flow.async_configure(
        init_result2["flow_id"],
        user_input=new_credentials,
    )
    assert result2["type"] == FlowResultType.ABORT
    assert result2["reason"] == "reconfigure_successful"

    # Verify the entry was updated
    updated_entry = fixture.hass.config_entries.async_get_entry(result["result"].entry_id)
    assert updated_entry is not None
    assert updated_entry.data["username"] == new_credentials["username"]
    assert updated_entry.data["password"] == new_credentials["password"]


@pytest.mark.e2e
async def test_step_reconfigure_shows_form(fixture: HomeAssistantFixture) -> None:
    """Test reconfigure flow updates existing entry."""

    fixture.voltalis_server.given_login_ok()

    credentials = {
        "username": "test@example.com",
        "password": "secret",
    }

    # Start the first flow and create an entry
    init_result = await fixture.hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    assert init_result["type"] == FlowResultType.FORM
    assert init_result["step_id"] == "user"
    assert init_result["data_schema"] is not None

    # Submit user input to complete the first flow
    result = await fixture.hass.config_entries.flow.async_configure(
        init_result["flow_id"],
        user_input=credentials,
    )
    assert result["type"] == FlowResultType.CREATE_ENTRY

    # Start a second flow with the same credentials
    init_result2 = await fixture.hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_RECONFIGURE, "entry_id": result["result"].entry_id}
    )
    assert init_result2["type"] == FlowResultType.FORM
    assert init_result2["step_id"] == "reconfigure"
    assert init_result2["data_schema"] is not None

    # Check that the schema contains the required fields
    schema_keys = [key.schema for key in init_result2["data_schema"].schema.keys()]
    assert "username" in schema_keys
    assert "password" in schema_keys

    # Submit user input to complete the flow
    result = await fixture.hass.config_entries.flow.async_configure(
        init_result2["flow_id"],
        user_input=None,
    )
    assert result["type"] == FlowResultType.FORM


@pytest.mark.e2e
async def test_step_reconfigure_invalid_auth(fixture: HomeAssistantFixture) -> None:
    """Test reconfigure flow shows error when authentication fails."""

    fixture.voltalis_server.given_login_ok()

    credentials = {
        "username": "test@example.com",
        "password": "secret",
    }

    # Start the first flow and create an entry
    init_result = await fixture.hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    assert init_result["type"] == FlowResultType.FORM
    assert init_result["step_id"] == "user"
    assert init_result["data_schema"] is not None

    # Submit user input to complete the first flow
    result = await fixture.hass.config_entries.flow.async_configure(
        init_result["flow_id"],
        user_input=credentials,
    )
    assert result["type"] == FlowResultType.CREATE_ENTRY

    # Now configure the server to fail auth for reconfiguration
    fixture.voltalis_server.given_login_failure("invalid_auth")

    # Start a second flow with the same credentials
    init_result2 = await fixture.hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_RECONFIGURE, "entry_id": result["result"].entry_id}
    )
    assert init_result2["type"] == FlowResultType.FORM
    assert init_result2["step_id"] == "reconfigure"

    # Submit new credentials - should show form with error because authentication failed
    new_credentials = credentials.copy()
    new_credentials.update({"password": "newsecret"})

    result2 = await fixture.hass.config_entries.flow.async_configure(
        init_result2["flow_id"],
        user_input=new_credentials,
    )
    assert result2["type"] == FlowResultType.FORM
    assert isinstance(result2["errors"], dict), result2["errors"]
    assert result2["errors"]["base"] == "invalid_auth"

    # Verify the entry was NOT updated (since auth failed)
    updated_entry = fixture.hass.config_entries.async_get_entry(result["result"].entry_id)
    assert updated_entry is not None
    assert updated_entry.data["username"] == credentials["username"]
    assert updated_entry.data["password"] == credentials["password"]


@pytest.mark.e2e
async def test_step_reauth_shows_form(fixture: HomeAssistantFixture) -> None:
    """Test reauth flow shows form when user_input is None."""

    fixture.voltalis_server.given_login_ok()

    credentials = {
        "username": "test@example.com",
        "password": "secret",
    }

    # Start the first flow and create an entry
    init_result = await fixture.hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    assert init_result["type"] == FlowResultType.FORM
    assert init_result["step_id"] == "user"

    # Submit user input to complete the first flow
    result = await fixture.hass.config_entries.flow.async_configure(
        init_result["flow_id"],
        user_input=credentials,
    )
    assert result["type"] == FlowResultType.CREATE_ENTRY

    # Start a reauth flow
    init_result2 = await fixture.hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_REAUTH, "entry_id": result["result"].entry_id}
    )
    assert init_result2["type"] == FlowResultType.FORM
    assert init_result2["step_id"] == "reauth_confirm"
    assert init_result2["data_schema"] is not None

    # Check that the schema contains the required fields
    schema_keys = [key.schema for key in init_result2["data_schema"].schema.keys()]
    assert "username" in schema_keys
    assert "password" in schema_keys

    # Submit user input to complete the flow
    result2 = await fixture.hass.config_entries.flow.async_configure(
        init_result2["flow_id"],
        user_input=None,
    )
    assert result2["type"] == FlowResultType.FORM


@pytest.mark.e2e
async def test_step_reauth_success(fixture: HomeAssistantFixture) -> None:
    """Test reauth flow updates existing entry."""

    fixture.voltalis_server.given_login_ok()

    credentials = {
        "username": "test@example.com",
        "password": "secret",
    }

    # Start the first flow and create an entry
    init_result = await fixture.hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    assert init_result["type"] == FlowResultType.FORM
    assert init_result["step_id"] == "user"

    # Submit user input to complete the first flow
    result = await fixture.hass.config_entries.flow.async_configure(
        init_result["flow_id"],
        user_input=credentials,
    )
    assert result["type"] == FlowResultType.CREATE_ENTRY

    # Start a reauth flow
    init_result2 = await fixture.hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_REAUTH, "entry_id": result["result"].entry_id}
    )
    assert init_result2["type"] == FlowResultType.FORM
    assert init_result2["step_id"] == "reauth_confirm"

    # Submit new credentials - should abort because reauth successful
    new_credentials = credentials.copy()
    new_credentials.update({"password": "newsecret"})
    result2 = await fixture.hass.config_entries.flow.async_configure(
        init_result2["flow_id"],
        user_input=new_credentials,
    )
    assert result2["type"] == FlowResultType.ABORT
    assert result2["reason"] == "reauth_successful"

    # Verify the entry was updated
    updated_entry = fixture.hass.config_entries.async_get_entry(result["result"].entry_id)
    assert updated_entry is not None
    assert updated_entry.data["username"] == new_credentials["username"]
    assert updated_entry.data["password"] == new_credentials["password"]


@pytest.mark.e2e
@pytest.mark.parametrize(
    "source,reason",
    [
        (config_entries.SOURCE_RECONFIGURE, "reconfigure_successful"),
        (config_entries.SOURCE_REAUTH, "reauth_successful"),
    ],
)
@pytest.mark.parametrize(
    "error,expected_error",
    [
        (VoltalisAuthenticationException("refused"), "invalid_auth"),
        (HttpClientException("down"), "cannot_connect"),
        (VoltalisSiteNotFoundException("none"), "no_sites"),
        (ValueError("bug"), "unknown"),
    ],
)
async def test_reconfigure_and_reauth_recover_from_an_error(
    fixture: HomeAssistantFixture,
    monkeypatch: pytest.MonkeyPatch,
    source: str,
    reason: str,
    error: Exception,
    expected_error: str,
) -> None:
    """The entry only changes once the form is accepted."""

    fixture.voltalis_server.given_login_ok()
    entry = MockConfigEntry(
        domain=DOMAIN, unique_id="test@example.com_1", data={**CREDENTIALS, "password": "old", "site_id": "1"}
    )
    entry.add_to_hass(fixture.hass)
    is_reauth = source == config_entries.SOURCE_REAUTH
    form = await (entry.start_reauth_flow if is_reauth else entry.start_reconfigure_flow)(fixture.hass)

    with monkeypatch.context() as context:
        context.setattr(VoltalisClientAiohttp, "login", AsyncMock(side_effect=error))
        result = await fixture.hass.config_entries.flow.async_configure(form["flow_id"], user_input=CREDENTIALS)
    assert result["type"] == FlowResultType.FORM
    assert result["errors"] == {"base": expected_error}
    assert entry.data["password"] == "old"

    result = await fixture.hass.config_entries.flow.async_configure(form["flow_id"], user_input=CREDENTIALS)
    assert (result["type"], result["reason"]) == (FlowResultType.ABORT, reason)
    assert entry.data["password"] == CREDENTIALS["password"]
    assert entry.unique_id == "test@example.com_1"


@pytest.mark.e2e
async def test_options_flow_init_shows_form(fixture: HomeAssistantFixture) -> None:
    """Test options flow shows form when user_input is None."""

    fixture.voltalis_server.given_login_ok()

    credentials = {
        "username": "test@example.com",
        "password": "secret",
    }

    # Start the config flow and create an entry
    init_result = await fixture.hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    result = await fixture.hass.config_entries.flow.async_configure(
        init_result["flow_id"],
        user_input=credentials,
    )
    assert result["type"] == FlowResultType.CREATE_ENTRY

    # Start the options flow
    entry = result["result"]
    options_result = await fixture.hass.config_entries.options.async_init(entry.entry_id)
    assert options_result["type"] == FlowResultType.FORM
    assert options_result["step_id"] == "init"
    assert options_result["data_schema"] is not None

    # Check that the schema contains the expected fields
    schema_keys = [key.schema for key in options_result["data_schema"].schema.keys()]
    assert "log_level" in schema_keys
    assert "climate_min_temp" in schema_keys
    assert "climate_max_temp" in schema_keys
    assert "default_temp" in schema_keys
    assert "default_away_temp" in schema_keys
    assert "default_eco_temp" in schema_keys
    assert "default_comfort_temp" in schema_keys
    assert "default_water_heater_temp" in schema_keys

    # Submit None to keep the form displayed
    result2 = await fixture.hass.config_entries.options.async_configure(
        options_result["flow_id"],
        user_input=None,
    )
    assert result2["type"] == FlowResultType.FORM


@pytest.mark.e2e
async def test_options_flow_creates_entry(fixture: HomeAssistantFixture) -> None:
    """Test options flow creates entry successfully."""

    fixture.voltalis_server.given_login_ok()

    credentials = {
        "username": "test@example.com",
        "password": "secret",
    }

    # Start the config flow and create an entry
    init_result = await fixture.hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    result = await fixture.hass.config_entries.flow.async_configure(
        init_result["flow_id"],
        user_input=credentials,
    )
    assert result["type"] == FlowResultType.CREATE_ENTRY

    # Start the options flow
    entry = result["result"]
    options_result = await fixture.hass.config_entries.options.async_init(entry.entry_id)
    assert options_result["type"] == FlowResultType.FORM
    assert options_result["step_id"] == "init"

    # Submit options data
    options_data = {
        "log_level": "info",
        "climate_min_temp": 7.0,
        "climate_max_temp": 30.0,
        "default_temp": 19.0,
        "default_away_temp": 16.0,
        "default_eco_temp": 17.0,
        "default_comfort_temp": 20.0,
        "default_water_heater_temp": 55.0,
    }
    result2 = await fixture.hass.config_entries.options.async_configure(
        options_result["flow_id"],
        user_input=options_data,
    )
    assert result2["type"] == FlowResultType.CREATE_ENTRY
    assert result2["data"] == options_data


@pytest.mark.e2e
async def test_options_flow_with_existing_options(fixture: HomeAssistantFixture) -> None:
    """Test options flow loads existing options as defaults."""

    fixture.voltalis_server.given_login_ok()

    credentials = {
        "username": "test@example.com",
        "password": "secret",
    }

    # Start the config flow and create an entry
    init_result = await fixture.hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    result = await fixture.hass.config_entries.flow.async_configure(
        init_result["flow_id"],
        user_input=credentials,
    )
    assert result["type"] == FlowResultType.CREATE_ENTRY

    # Start the first options flow and set some options
    entry = result["result"]
    options_result = await fixture.hass.config_entries.options.async_init(entry.entry_id)
    assert options_result["type"] == FlowResultType.FORM

    # Submit options data
    options_data = {
        "log_level": "debug",
        "climate_min_temp": 10.0,
        "climate_max_temp": 25.0,
        "default_temp": 18.0,
        "default_away_temp": 15.0,
        "default_eco_temp": 16.0,
        "default_comfort_temp": 21.0,
        "default_water_heater_temp": 60.0,
    }
    result2 = await fixture.hass.config_entries.options.async_configure(
        options_result["flow_id"],
        user_input=options_data,
    )
    assert result2["type"] == FlowResultType.CREATE_ENTRY

    # Start the options flow again to verify defaults are loaded from existing options
    options_result2 = await fixture.hass.config_entries.options.async_init(entry.entry_id)
    assert options_result2["type"] == FlowResultType.FORM
    assert options_result2["step_id"] == "init"

    # Verify that the defaults match our previously saved options
    # We need to check the default values in the schema
    assert options_result2["data_schema"] is not None
    schema = options_result2["data_schema"].schema
    schema_dict = {}
    for key in schema:
        if hasattr(key, "default"):
            schema_dict[key.schema] = key.default()

    assert schema_dict["log_level"] == "debug"
    assert schema_dict["climate_min_temp"] == 10.0
    assert schema_dict["climate_max_temp"] == 25.0
    assert schema_dict["default_temp"] == 18.0
    assert schema_dict["default_away_temp"] == 15.0
    assert schema_dict["default_eco_temp"] == 16.0
    assert schema_dict["default_comfort_temp"] == 21.0
    assert schema_dict["default_water_heater_temp"] == 60.0


@pytest.mark.e2e
@pytest.mark.parametrize("has_confirmation", [False, True])
async def test_step_reauth_does_not_try_the_refused_credentials(
    fixture: HomeAssistantFixture, has_confirmation: bool
) -> None:
    """Regression: the credentials of the entry, just refused, were sent again before the user saw the form."""

    fixture.voltalis_server.given_login_ok()
    entry = MockConfigEntry(domain=DOMAIN, data={"username": "a@example.com", "password": "old", "site_id": "1"})
    entry.add_to_hass(fixture.hass)

    result = await entry.start_reauth_flow(fixture.hass)
    assert (result["type"], result["step_id"]) == (FlowResultType.FORM, "reauth_confirm")
    assert not result["errors"]
    assert fixture.voltalis_server.get_requested_paths() == []

    if has_confirmation:
        result = await fixture.hass.config_entries.flow.async_configure(
            result["flow_id"], user_input={"username": "a@example.com", "password": "new"}
        )
        assert (result["type"], result["reason"]) == (FlowResultType.ABORT, "reauth_successful")
        assert entry.data["password"] == "new"
        # The session of the flow is closed
        assert "/auth/logout" in fixture.voltalis_server.get_requested_paths()


@pytest.mark.e2e
async def test_step_reconfigure_of_a_legacy_entry_does_not_duplicate_a_site(fixture: HomeAssistantFixture) -> None:
    """Regression: an entry without site took the default site of the new account, even if already configured."""

    fixture.voltalis_server.given_login_ok()
    legacy = MockConfigEntry(domain=DOMAIN, data={"username": "old@example.com", "password": "secret"})
    legacy.add_to_hass(fixture.hass)
    other = MockConfigEntry(domain=DOMAIN, data={"username": "new@example.com", "password": "secret", "site_id": "1"})
    other.add_to_hass(fixture.hass)

    result = await legacy.start_reconfigure_flow(fixture.hass)
    result = await fixture.hass.config_entries.flow.async_configure(
        result["flow_id"], user_input={"username": "new@example.com", "password": "secret"}
    )
    assert result["type"] == FlowResultType.FORM
    assert result["errors"] == {"base": "site_already_configured"}
    assert legacy.data["username"] == "old@example.com"

    # The other entry is removed
    await fixture.hass.config_entries.async_remove(other.entry_id)
    result2 = await fixture.hass.config_entries.flow.async_configure(
        result["flow_id"], user_input={"username": "new@example.com", "password": "secret"}
    )
    assert (result2["type"], result2["reason"]) == (FlowResultType.ABORT, "reconfigure_successful")


@pytest.mark.e2e
async def test_options_flow_rejects_invalid_temperatures(fixture: HomeAssistantFixture) -> None:
    """Regression: a minimum above the maximum, or "nan", broke the climate entities."""

    entry = MockConfigEntry(domain=DOMAIN, data={"username": "a@example.com", "password": "secret", "site_id": "1"})
    entry.add_to_hass(fixture.hass)
    form = await fixture.hass.config_entries.options.async_init(entry.entry_id)

    result = await fixture.hass.config_entries.options.async_configure(
        form["flow_id"], user_input={"climate_min_temp": 25.0, "climate_max_temp": 20.0}
    )
    assert result["type"] == FlowResultType.FORM
    assert result["errors"] == {"base": "invalid_temperature_range"}
    # What the user typed is still there
    assert result["data_schema"] is not None
    defaults = {key.schema: key.default() for key in result["data_schema"].schema}
    assert (defaults["climate_min_temp"], defaults["climate_max_temp"]) == (25.0, 20.0)

    with pytest.raises(InvalidData):
        await fixture.hass.config_entries.options.async_configure(
            form["flow_id"], user_input={"default_temp": float("nan")}
        )

    result = await fixture.hass.config_entries.options.async_configure(
        form["flow_id"], user_input={"climate_min_temp": 10.0, "climate_max_temp": 25.0}
    )
    assert result["type"] == FlowResultType.CREATE_ENTRY
    assert (entry.options["climate_min_temp"], entry.options["climate_max_temp"]) == (10.0, 25.0)


@pytest.mark.e2e
async def test_step_reconfigure_of_a_removed_entry_aborts(fixture: HomeAssistantFixture) -> None:
    """Regression: unknown error when the entry was removed while the form was open."""

    fixture.voltalis_server.given_login_ok()
    entry = MockConfigEntry(domain=DOMAIN, data={"username": "a@example.com", "password": "secret", "site_id": "1"})
    entry.add_to_hass(fixture.hass)
    form = await entry.start_reconfigure_flow(fixture.hass)
    await fixture.hass.config_entries.async_remove(entry.entry_id)

    result = await fixture.hass.config_entries.flow.async_configure(
        form["flow_id"], user_input={"username": "a@example.com", "password": "new"}
    )
    assert (result["type"], result["reason"]) == (FlowResultType.ABORT, "entry_removed")


# We can't use the module-level because of the hass fixture scope
pytestmark = [pytest.mark.asyncio(loop_scope="function"), pytest.mark.enable_socket]


# We can't use the module-level because of the hass fixture scope
@pytest.fixture(scope="function")
async def fixture_all() -> AsyncGenerator[HomeAssistantFixture, None]:
    """
    Before all tests, start the server.
    Then after all tests, stop the server.
    """
    fixture = HomeAssistantFixture()
    await fixture.async_before_all()
    yield fixture
    await fixture.async_after_all()


@pytest.fixture(scope="function")
async def fixture(
    fixture_all: HomeAssistantFixture,
    hass: HomeAssistant,
    monkeypatch: pytest.MonkeyPatch,
) -> AsyncGenerator[HomeAssistantFixture, None]:
    """Before each test, initialize the collection."""
    await fixture_all.async_before_each()
    fixture_all.setup_before_test(hass=hass, monkeypatch=monkeypatch)
    yield fixture_all
