"""Tests for the Renac sensor platform."""

from unittest.mock import AsyncMock, MagicMock

from homeassistant.core import HomeAssistant

from custom_components.renac.coordinator import RenacCoordinator
from custom_components.renac.sensor import (
    HYBRID_SENSORS,
    ONGRID_SENSORS,
    RenacSensor,
)

from conftest import SAMPLE_IM_DATA, make_api


def test_sensor_descriptions_have_unique_keys():
    """Keys and internal keys are unique in each platform list."""
    for sensors in (ONGRID_SENSORS, HYBRID_SENSORS):
        keys = [s.key for s in sensors]
        internal = [s.internal_key for s in sensors]
        assert len(keys) == len(set(keys))
        assert len(internal) == len(set(internal))
        for description in sensors:
            assert description.translation_key


def test_sensor_description_attributes():
    """Every sensor has a unit or is diagnostic."""
    for description in ONGRID_SENSORS + HYBRID_SENSORS:
        if description.device_class is not None:
            assert description.native_unit_of_measurement is not None
            assert description.state_class is not None


def _make_sensor(api, description, data):
    coordinator = MagicMock(spec=RenacCoordinator)
    coordinator.data = {"INV123": data}
    sensor = RenacSensor(description, api, coordinator, "INV123")
    sensor.hass = MagicMock()
    sensor.async_write_ha_state = MagicMock()
    return sensor


def test_sensor_update_non_daily(hass: HomeAssistant):
    """A normal sensor takes the value from the internal key."""
    api = make_api()
    description = ONGRID_SENSORS[0]  # SUM_ENERGY, daily_reset=False
    sensor = _make_sensor(api, description, SAMPLE_IM_DATA)
    sensor._handle_coordinator_update()
    assert sensor.native_value == 1234.5
    sensor.async_write_ha_state.assert_called_once()


def test_sensor_update_daily_today(hass: HomeAssistant):
    """A daily sensor updates when the upload time is today."""
    from datetime import datetime

    api = make_api()
    description = ONGRID_SENSORS[1]  # DAY_ENERGY, daily_reset=True
    data = dict(SAMPLE_IM_DATA, UPLOAD_TIME=datetime.now().strftime("%Y-%m-%dT%H:%M:%S"))
    sensor = _make_sensor(api, description, data)
    sensor._handle_coordinator_update()
    assert sensor.native_value == 12.5
    assert sensor.last_reset is not None
    assert sensor.last_reset.hour == 0


def test_sensor_update_daily_old_upload_ignored(hass: HomeAssistant):
    """A daily sensor ignores stale upload times."""
    api = make_api()
    description = ONGRID_SENSORS[1]
    sensor = _make_sensor(api, description, SAMPLE_IM_DATA)
    sensor._handle_coordinator_update()
    assert sensor.native_value is None
    sensor.async_write_ha_state.assert_called_once()


def test_sensor_update_missing_field(hass: HomeAssistant):
    """A missing field results in a None value."""
    api = make_api()
    description = ONGRID_SENSORS[0]
    sensor = _make_sensor(api, description, {})
    sensor._handle_coordinator_update()
    assert sensor.native_value is None


def test_hybrid_sensor_descriptions():
    """Hybrid sensor list includes expected keys."""
    keys = {s.key for s in HYBRID_SENSORS}
    for expected in (
        "ENERGY_TOTAL",
        "ENERGY_TODAY",
        "Load",
        "PV",
        "BAT",
        "GRID",
        "CAPACITY_CHARGE",
        "EPSPower",
        "InverterTemperature",
        "FaultMessage",
    ):
        assert expected in keys
