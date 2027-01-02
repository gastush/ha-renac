"""Tests for the Renac base entity."""

from unittest.mock import MagicMock

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed

from custom_components.renac.coordinator import RenacCoordinator
from custom_components.renac.entity import RenacEntity, run_coroutine_sync

from conftest import make_api


def test_run_coroutine_sync():
    async def value():
        return 5

    assert run_coroutine_sync(value()) == 5


def test_entity_device_info(hass: HomeAssistant):
    """Entity device info is built from inverter metadata."""
    api = make_api()
    coordinator = MagicMock(spec=RenacCoordinator)
    entity = RenacEntity("sensorKey", api, coordinator, "INV123")
    info = entity.device_info
    assert info["manufacturer"] == "Renac"
    assert info["model"] == "R3-8K-DT"
    assert info["name"] == "Roof"
    assert info["serial_number"] == "INV123"
    assert info["identifiers"] == {("renac", "INV123")}
    assert entity.unique_id == "INV123sensorKey"


def test_entity_raises_auth_failed_without_token(hass: HomeAssistant):
    """Entity setup starts reauthentication when the token is missing."""
    api = make_api()
    api.token = None
    coordinator = MagicMock(spec=RenacCoordinator)
    with pytest.raises(ConfigEntryAuthFailed):
        RenacEntity("sensorKey", api, coordinator, "INV123")


def test_entity_raises_auth_failed_on_401(hass: HomeAssistant):
    """Entity setup starts reauthentication on an unauthorized response."""
    api = make_api()
    api.async_get_inverter_data = MagicMock(
        side_effect=RuntimeError("Failed to read sensor 401")
    )
    coordinator = MagicMock(spec=RenacCoordinator)
    with pytest.raises(ConfigEntryAuthFailed):
        RenacEntity("sensorKey", api, coordinator, "INV123")
