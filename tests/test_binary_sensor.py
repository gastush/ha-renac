"""Tests for the Renac binary sensor platform."""

from unittest.mock import MagicMock

from homeassistant.core import HomeAssistant

from custom_components.renac.binary_sensor import (
    HYBRID_BINARY_SENSORS,
    RenacBinarySensor,
)
from custom_components.renac.coordinator import RenacCoordinator

from conftest import SAMPLE_IM_DATA, make_api


def test_binary_sensor_descriptions():
    """Binary sensor keys and translation keys are unique."""
    keys = [s.key for s in HYBRID_BINARY_SENSORS]
    assert len(keys) == len(set(keys))
    for description in HYBRID_BINARY_SENSORS:
        assert description.translation_key
        assert description.internal_key


def _make_sensor(api, description, data):
    coordinator = MagicMock(spec=RenacCoordinator)
    coordinator.data = {"INV123": data}
    coordinator.last_update_success = True
    sensor = RenacBinarySensor(description, api, coordinator, "INV123")
    sensor.hass = MagicMock()
    sensor.async_write_ha_state = MagicMock()
    return sensor


def test_binary_sensor_on(hass: HomeAssistant):
    api = make_api()
    description = HYBRID_BINARY_SENSORS[0]  # Meter_Connect_State = 1
    sensor = _make_sensor(api, description, SAMPLE_IM_DATA)
    sensor._handle_coordinator_update()
    assert sensor.is_on is True


def test_binary_sensor_off(hass: HomeAssistant):
    api = make_api()
    description = HYBRID_BINARY_SENSORS[1]  # BMS_Connect_State = 0
    sensor = _make_sensor(api, description, SAMPLE_IM_DATA)
    sensor._handle_coordinator_update()
    assert sensor.is_on is False


def test_binary_sensor_availability(hass: HomeAssistant):
    from datetime import datetime

    api = make_api()
    description = HYBRID_BINARY_SENSORS[0]
    fresh = dict(SAMPLE_IM_DATA, UPLOAD_TIME=datetime.now().isoformat())
    assert _make_sensor(api, description, fresh).available is True
    assert _make_sensor(api, description, SAMPLE_IM_DATA).available is False
    missing = dict(SAMPLE_IM_DATA)
    missing.pop("UPLOAD_TIME")
    assert _make_sensor(api, description, missing).available is False
    assert _make_sensor(
        api, description, dict(SAMPLE_IM_DATA, UPLOAD_TIME="bad")
    ).available is False


def test_binary_sensor_none(hass: HomeAssistant):
    api = make_api()
    description = HYBRID_BINARY_SENSORS[0]
    sensor = _make_sensor(api, description, {})
    sensor._handle_coordinator_update()
    assert sensor.is_on is None
