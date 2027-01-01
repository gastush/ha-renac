"""Tests for the Renac config flow."""

from unittest.mock import AsyncMock, MagicMock, patch

from homeassistant import config_entries
from homeassistant.const import CONF_PASSWORD, CONF_USERNAME
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType

from custom_components.renac.const import DOMAIN

USER_INPUT = {CONF_USERNAME: "user@example.com", CONF_PASSWORD: "secret"}


def _mock_client(async_login=None, async_fetch=None):
    client = MagicMock()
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
    client = _mock_client(async_login=AsyncMock(side_effect=RuntimeError("denied")))
    with patch("custom_components.renac.config_flow.PyRenac", return_value=client):
        result = await hass.config_entries.flow.async_init(
            DOMAIN, context={"source": config_entries.SOURCE_USER}
        )
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], USER_INPUT
        )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "invalid_auth"}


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
