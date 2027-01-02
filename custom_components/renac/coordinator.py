"""DataUpdateCoordinator for the renac integration."""

from __future__ import annotations

import asyncio
from datetime import timedelta
import logging
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator

from pyrenac import PyRenac

_LOGGER = logging.getLogger(__name__)

AUTH_FAILURE_STATUSES = (401, 403)


def is_auth_error(err: Exception) -> bool:
    """Return True if the error shows that the Renac login is invalid."""
    message = str(err)
    return any(
        f"Failed to read sensor {status}" in message
        for status in AUTH_FAILURE_STATUSES
    )


class RenacCoordinator(DataUpdateCoordinator[dict[str, dict[str, Any]]]):
    """Data update coordinator for Renac."""

    def __init__(
        self,
        name: str,
        hass: HomeAssistant,
        api: PyRenac,
        # The RENAC Cloud API's rate limits are undocumented; 5-10 minute
        # polling intervals are known from manual testing to be safe.
        # Shorter intervals are untested, so 30s felt unnecessarily risky.
        update_interval=timedelta(minutes=5),
    ) -> None:
        """Initialize my coordinator."""
        super().__init__(
            hass,
            _LOGGER,
            # Name of the data. For logging purposes.
            name=name,
            # Polling interval. Will only be polled if there are subscribers.
            update_interval=update_interval,
        )
        self.api = api

    async def _async_update_data(self) -> dict[str, dict[str, Any]]:
        """Fetch data for every inverter serial number reported by the API."""
        async with asyncio.timeout(60):
            try:
                inverters = await self.api.async_get_inverters()
                serials = list(inverters) if inverters else [self.api.getSerial()]
                data = {
                    serial: await self.api.async_fetch_all("im", sn=serial)
                    for serial in serials
                }
            except Exception as err:
                if is_auth_error(err):
                    raise ConfigEntryAuthFailed(
                        "Invalid Renac credentials"
                    ) from err
                raise
            if not self.api.token:
                raise ConfigEntryAuthFailed("Renac login failed")
            return data
