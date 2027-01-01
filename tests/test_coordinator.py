"""Tests for the Renac data update coordinator."""

import asyncio
from datetime import timedelta
from unittest.mock import AsyncMock

import pytest
from homeassistant.core import HomeAssistant

from custom_components.renac.coordinator import RenacCoordinator

from conftest import make_api


async def test_coordinator_returns_im_data(hass: HomeAssistant):
    """The coordinator polls the API and returns the 'im' section."""
    api = make_api()
    coordinator = RenacCoordinator("Renac", hass, api)
    result = await coordinator._async_update_data()
    assert result == api.async_fetch_all.return_value
    api.async_fetch_all.assert_awaited_once_with("im")


async def test_coordinator_default_interval(hass: HomeAssistant):
    """The default polling interval is 5 minutes."""
    coordinator = RenacCoordinator("Renac", hass, make_api())
    assert coordinator.update_interval == timedelta(minutes=5)


async def test_coordinator_custom_interval(hass: HomeAssistant):
    """A custom polling interval is stored."""
    coordinator = RenacCoordinator(
        "Renac", hass, make_api(), update_interval=timedelta(minutes=1)
    )
    assert coordinator.update_interval == timedelta(minutes=1)


async def test_coordinator_propagates_errors(hass: HomeAssistant):
    """API errors bubble up from the coordinator."""
    api = make_api()
    api.async_fetch_all = AsyncMock(side_effect=RuntimeError("API down"))
    coordinator = RenacCoordinator("Renac", hass, api)
    with pytest.raises(RuntimeError, match="API down"):
        await coordinator._async_update_data()
