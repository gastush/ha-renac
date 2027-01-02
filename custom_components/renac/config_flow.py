"""Config flow for Renac Inverter integration."""

from __future__ import annotations

from collections.abc import Mapping
import logging
from typing import Any

from aiohttp import ClientError
import voluptuous as vol

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_PASSWORD, CONF_USERNAME
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError

from .const import DOMAIN
from .coordinator import is_auth_error
from pyrenac import PyRenac

_LOGGER = logging.getLogger(__name__)

# Errors that mean the Renac service could not be reached.
NETWORK_ERRORS = (ClientError, TimeoutError, OSError, RuntimeError)

STEP_USER_DATA_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_USERNAME): str,
        vol.Required(CONF_PASSWORD): str,
    }
)


async def validate_input(hass: HomeAssistant, data: dict[str, Any]) -> dict[str, Any]:
    """Validate the user input allows us to connect.

    Data has the keys from STEP_USER_DATA_SCHEMA with values provided by the user.
    """
    try:
        api_client = PyRenac(data[CONF_USERNAME], data[CONF_PASSWORD])
    except Exception as err:
        if is_auth_error(err):
            _LOGGER.info("Login failed: %s", repr(err))
            raise InvalidAuth from err
        _LOGGER.info("Cannot connect to the Renac API: %s", repr(err))
        raise CannotConnect from err

    try:
        await api_client.async_login()
    except NETWORK_ERRORS as err:
        _LOGGER.info("Cannot connect during login: %s", repr(err))
        raise CannotConnect from err
    except Exception as err:
        _LOGGER.info("Login failed: %s", repr(err))
        raise InvalidAuth from err

    if not api_client.token:
        _LOGGER.info("Login returned no token")
        raise InvalidAuth

    _LOGGER.info("Successful login to the Renac API backend")

    try:
        model = await api_client.async_fetch("equ_MODEL_NAME", "inv")
    except NETWORK_ERRORS as err:
        if is_auth_error(err):
            _LOGGER.info("Login failed: %s", repr(err))
            raise InvalidAuth from err
        _LOGGER.info("Cannot read the inverter model: %s", repr(err))
        raise CannotConnect from err

    # Return info that you want to store in the config entry.
    return {"title": model or "Renac Inverter"}


class ConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Renac Inverter."""

    VERSION = 1

    async def _async_validate(
        self, data: dict[str, Any]
    ) -> tuple[dict[str, str], dict[str, Any] | None]:
        """Validate login data and map errors to form errors."""
        try:
            return {}, await validate_input(self.hass, data)
        except CannotConnect:
            return {"base": "cannot_connect"}, None
        except InvalidAuth:
            return {"base": "invalid_auth"}, None
        except Exception:  # pylint: disable=broad-except
            _LOGGER.exception("Unexpected exception")
            return {"base": "unknown"}, None

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle the initial step."""
        errors: dict[str, str] = {}
        if user_input is not None:
            errors, info = await self._async_validate(user_input)
            if info is not None:
                return self.async_create_entry(title=info["title"], data=user_input)

        return self.async_show_form(
            step_id="user", data_schema=STEP_USER_DATA_SCHEMA, errors=errors
        )

    async def async_step_reauth(
        self, entry_data: Mapping[str, Any]
    ) -> ConfigFlowResult:
        """Handle a reauthentication request."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for new credentials and update the config entry."""
        entry = self._get_reauth_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            data = {
                **entry.data,
                CONF_USERNAME: user_input[CONF_USERNAME],
                CONF_PASSWORD: user_input[CONF_PASSWORD],
            }
            errors, info = await self._async_validate(data)
            if info is not None:
                self.hass.config_entries.async_update_entry(entry, data=data)
                await self.hass.config_entries.async_reload(entry.entry_id)
                return self.async_abort(reason="reauth_successful")

        schema = vol.Schema(
            {
                vol.Required(
                    CONF_USERNAME, default=entry.data.get(CONF_USERNAME, "")
                ): str,
                vol.Required(CONF_PASSWORD): str,
            }
        )
        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=schema,
            errors=errors,
        )


class CannotConnect(HomeAssistantError):
    """Error to indicate we cannot connect."""


class InvalidAuth(HomeAssistantError):
    """Error to indicate there is invalid auth."""
