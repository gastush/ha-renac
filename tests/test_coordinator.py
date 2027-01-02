"""Tests for the Renac data update coordinator."""

import asyncio
from datetime import timedelta
from unittest.mock import AsyncMock

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed

from custom_components.renac.coordinator import RenacCoordinator

from conftest import SAMPLE_IM_DATA, make_api


async def test_coordinator_returns_im_data(hass: HomeAssistant):
    """The coordinator polls the API and returns the 'im' section per serial."""
    api = make_api()
    coordinator = RenacCoordinator("Renac", hass, api)
    result = await coordinator._async_update_data()
    assert result == {"INV123": SAMPLE_IM_DATA}
    api.async_fetch_all.assert_awaited_once_with("im", sn="INV123")


async def test_coordinator_fetches_all_serials(hass: HomeAssistant):
    """The coordinator fetches data for every serial from the API."""
    api = make_api(serials=["INV123", "INV456"])
    coordinator = RenacCoordinator("Renac", hass, api)
    result = await coordinator._async_update_data()
    assert set(result) == {"INV123", "INV456"}
    assert api.async_fetch_all.await_count == 2
    assert {call.kwargs["sn"] for call in api.async_fetch_all.await_args_list} == {
        "INV123",
        "INV456",
    }


async def test_coordinator_falls_back_to_instance_serial(hass: HomeAssistant):
    """When the inverter list is empty, the instance serial is used."""
    api = make_api()
    api.async_get_inverters = AsyncMock(return_value={})
    coordinator = RenacCoordinator("Renac", hass, api)
    result = await coordinator._async_update_data()
    assert set(result) == {"INV123"}


async def test_coordinator_keeps_more_than_ten_inverters(hass: HomeAssistant):
    """All inverters from async_get_inverters are kept, even more than 10."""
    serials = [f"INV{n:03d}" for n in range(1, 13)]
    api = make_api(serials=serials)
    coordinator = RenacCoordinator("Renac", hass, api)
    result = await coordinator._async_update_data()
    assert set(result) == set(serials)
    assert api.async_get_serial_numbers.await_count == 0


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


async def test_coordinator_raises_auth_failed_without_token(hass: HomeAssistant):
    """A missing token starts reauthentication."""
    api = make_api()
    api.token = None
    coordinator = RenacCoordinator("Renac", hass, api)
    with pytest.raises(ConfigEntryAuthFailed):
        await coordinator._async_update_data()


async def test_coordinator_raises_auth_failed_on_401(hass: HomeAssistant):
    """An unauthorized response starts reauthentication."""
    api = make_api()
    api.async_fetch_all = AsyncMock(
        side_effect=RuntimeError("Failed to read sensor 401")
    )
    coordinator = RenacCoordinator("Renac", hass, api)
    with pytest.raises(ConfigEntryAuthFailed):
        await coordinator._async_update_data()


async def test_coordinator_raises_auth_failed_on_403(hass: HomeAssistant):
    """A forbidden response starts reauthentication."""
    api = make_api()
    api.async_get_inverters = AsyncMock(
        side_effect=RuntimeError("Failed to read sensor 403")
    )
    coordinator = RenacCoordinator("Renac", hass, api)
    with pytest.raises(ConfigEntryAuthFailed):
        await coordinator._async_update_data()
