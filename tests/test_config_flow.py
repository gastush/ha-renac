"""Tests for the Renac config flow."""

from unittest.mock import AsyncMock, MagicMock, patch

from aiohttp import ClientError
from homeassistant import config_entries
from homeassistant.const import CONF_PASSWORD, CONF_USERNAME
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.renac.const import DOMAIN

USER_INPUT = {CONF_USERNAME: "user@example.com", CONF_PASSWORD: "secret"}


def _mock_client(async_login=None, async_fetch=None, token="token"):
    client = MagicMock()
    client.token = token
    client.async_login = async_login or AsyncMock(return_value=None)
    client.async_fetch = async_fetch or AsyncMock(return_value="R3-8K-DT")
    return client


async def test_form_is_shown(hass: HomeAssistant):
    """The user step shows a form with username and password."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "user"
    assert result["errors"] == {}


async def test_successful_setup_creates_entry(hass: HomeAssistant):
    """A valid login creates a config entry titled with the model name."""
    client = _mock_client()
    with patch(
        "custom_components.renac.config_flow.PyRenac", return_value=client
    ), patch(
        "custom_components.renac.async_setup_entry", return_value=True
    ) as setup_entry:
        result = await hass.config_entries.flow.async_init(
            DOMAIN, context={"source": config_entries.SOURCE_USER}
        )
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], USER_INPUT
        )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "R3-8K-DT"
    assert result["data"] == USER_INPUT
    client.async_login.assert_awaited_once()
    client.async_fetch.assert_awaited_once_with("equ_MODEL_NAME", "inv")
    setup_entry.assert_called_once()


async def test_invalid_auth_returns_error(hass: HomeAssistant):
    """A login exception shows invalid_auth."""
    client = _mock_client(async_login=AsyncMock(side_effect=ValueError("denied")))
    with patch("custom_components.renac.config_flow.PyRenac", return_value=client):
        result = await hass.config_entries.flow.async_init(
            DOMAIN, context={"source": config_entries.SOURCE_USER}
        )
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], USER_INPUT
        )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "invalid_auth"}


async def test_login_without_token_shows_invalid_auth(hass: HomeAssistant):
    """A login that returns no token shows invalid_auth."""
    client = _mock_client(token=None)
    with patch("custom_components.renac.config_flow.PyRenac", return_value=client):
        result = await hass.config_entries.flow.async_init(
            DOMAIN, context={"source": config_entries.SOURCE_USER}
        )
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], USER_INPUT
        )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "invalid_auth"}


async def test_login_network_error_shows_cannot_connect(hass: HomeAssistant):
    """A network error during login shows cannot_connect."""
    client = _mock_client(async_login=AsyncMock(side_effect=ClientError("down")))
    with patch("custom_components.renac.config_flow.PyRenac", return_value=client):
        result = await hass.config_entries.flow.async_init(
            DOMAIN, context={"source": config_entries.SOURCE_USER}
        )
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], USER_INPUT
        )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "cannot_connect"}


async def test_client_creation_error_shows_cannot_connect(hass: HomeAssistant):
    """An API error while creating the client shows cannot_connect."""
    with patch(
        "custom_components.renac.config_flow.PyRenac",
        side_effect=RuntimeError("Failed to read sensor 500"),
    ):
        result = await hass.config_entries.flow.async_init(
            DOMAIN, context={"source": config_entries.SOURCE_USER}
        )
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], USER_INPUT
        )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "cannot_connect"}


async def test_client_creation_auth_error_shows_invalid_auth(hass: HomeAssistant):
    """A 401 while creating the client shows invalid_auth."""
    with patch(
        "custom_components.renac.config_flow.PyRenac",
        side_effect=RuntimeError("Failed to read sensor 401"),
    ):
        result = await hass.config_entries.flow.async_init(
            DOMAIN, context={"source": config_entries.SOURCE_USER}
        )
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], USER_INPUT
        )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "invalid_auth"}


async def test_model_fetch_auth_error_shows_invalid_auth(hass: HomeAssistant):
    """A 403 while fetching the model shows invalid_auth."""
    client = _mock_client(
        async_fetch=AsyncMock(side_effect=RuntimeError("Failed to read sensor 403"))
    )
    with patch("custom_components.renac.config_flow.PyRenac", return_value=client):
        result = await hass.config_entries.flow.async_init(
            DOMAIN, context={"source": config_entries.SOURCE_USER}
        )
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], USER_INPUT
        )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "invalid_auth"}


async def test_model_fetch_api_error_shows_cannot_connect(hass: HomeAssistant):
    """An API error while fetching the model shows cannot_connect."""
    client = _mock_client(
        async_fetch=AsyncMock(side_effect=RuntimeError("Failed to read sensor 500"))
    )
    with patch("custom_components.renac.config_flow.PyRenac", return_value=client):
        result = await hass.config_entries.flow.async_init(
            DOMAIN, context={"source": config_entries.SOURCE_USER}
        )
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], USER_INPUT
        )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "cannot_connect"}


async def test_reauth_shows_form(hass: HomeAssistant):
    """A reauth flow shows the confirmation form."""
    entry = MockConfigEntry(domain=DOMAIN, data=USER_INPUT)
    entry.add_to_hass(hass)
    result = await hass.config_entries.flow.async_init(
        DOMAIN,
        context={
            "source": config_entries.SOURCE_REAUTH,
            "entry_id": entry.entry_id,
        },
        data=entry.data,
    )
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "reauth_confirm"


async def test_reauth_updates_entry(hass: HomeAssistant):
    """A successful reauth updates the password and reloads the entry."""
    entry = MockConfigEntry(domain=DOMAIN, data=USER_INPUT)
    entry.add_to_hass(hass)
    client = _mock_client()
    with patch(
        "custom_components.renac.config_flow.PyRenac", return_value=client
    ), patch.object(
        hass.config_entries, "async_reload", new=AsyncMock(return_value=True)
    ) as reload_entry:
        result = await hass.config_entries.flow.async_init(
            DOMAIN,
            context={
                "source": config_entries.SOURCE_REAUTH,
                "entry_id": entry.entry_id,
            },
            data=entry.data,
        )
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {CONF_USERNAME: "user@example.com", CONF_PASSWORD: "new-secret"},
        )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reauth_successful"
    assert entry.data[CONF_PASSWORD] == "new-secret"
    reload_entry.assert_awaited_once_with(entry.entry_id)


async def test_reauth_invalid_auth_shows_error(hass: HomeAssistant):
    """A failed reauth shows invalid_auth and keeps the entry."""
    entry = MockConfigEntry(domain=DOMAIN, data=USER_INPUT)
    entry.add_to_hass(hass)
    client = _mock_client(token=None)
    with patch("custom_components.renac.config_flow.PyRenac", return_value=client):
        result = await hass.config_entries.flow.async_init(
            DOMAIN,
            context={
                "source": config_entries.SOURCE_REAUTH,
                "entry_id": entry.entry_id,
            },
            data=entry.data,
        )
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {CONF_USERNAME: "user@example.com", CONF_PASSWORD: "bad"},
        )
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "reauth_confirm"
    assert result["errors"] == {"base": "invalid_auth"}
    assert entry.data[CONF_PASSWORD] == "secret"


async def test_reauth_cannot_connect_shows_error(hass: HomeAssistant):
    """A network error in reauth shows cannot_connect."""
    entry = MockConfigEntry(domain=DOMAIN, data=USER_INPUT)
    entry.add_to_hass(hass)
    client = _mock_client(async_login=AsyncMock(side_effect=ClientError("down")))
    with patch("custom_components.renac.config_flow.PyRenac", return_value=client):
        result = await hass.config_entries.flow.async_init(
            DOMAIN,
            context={
                "source": config_entries.SOURCE_REAUTH,
                "entry_id": entry.entry_id,
            },
            data=entry.data,
        )
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {CONF_USERNAME: "user@example.com", CONF_PASSWORD: "secret"},
        )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "cannot_connect"}


async def test_unexpected_error_returns_unknown(hass: HomeAssistant):
    """An error while fetching the model shows unknown."""
    client = _mock_client(async_fetch=AsyncMock(side_effect=ValueError("boom")))
    with patch("custom_components.renac.config_flow.PyRenac", return_value=client):
        result = await hass.config_entries.flow.async_init(
            DOMAIN, context={"source": config_entries.SOURCE_USER}
        )
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], USER_INPUT
        )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "unknown"}
