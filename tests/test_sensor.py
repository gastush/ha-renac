"""Tests for the Renac sensor platform."""

from unittest.mock import AsyncMock, MagicMock

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed

from custom_components.renac import RenacData
from custom_components.renac.const import DOMAIN
from custom_components.renac.coordinator import RenacCoordinator
from custom_components.renac.sensor import (
    HYBRID_SENSORS,
    ONGRID_SENSORS,
    RenacSensor,
    async_setup_entry,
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
    """Every measured sensor has a unit and a state class."""
    from homeassistant.components.sensor import SensorDeviceClass

    for description in ONGRID_SENSORS + HYBRID_SENSORS:
        if description.device_class in (None, SensorDeviceClass.TIMESTAMP):
            continue
        assert description.native_unit_of_measurement is not None
        assert description.state_class is not None


def _make_sensor(api, description, data):
    coordinator = MagicMock(spec=RenacCoordinator)
    coordinator.data = {"INV123": data}
    coordinator.last_update_success = True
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


def _fresh_data(**overrides):
    from datetime import datetime

    data = dict(SAMPLE_IM_DATA)
    data["UPLOAD_TIME"] = datetime.now().replace(microsecond=0).isoformat()
    data.update(overrides)
    return data


def test_sensor_available_with_fresh_upload(hass: HomeAssistant):
    api = make_api()
    sensor = _make_sensor(api, ONGRID_SENSORS[0], _fresh_data())
    assert sensor.available is True


def test_sensor_unavailable_with_stale_upload(hass: HomeAssistant):
    api = make_api()
    sensor = _make_sensor(api, ONGRID_SENSORS[0], SAMPLE_IM_DATA)
    assert sensor.available is False


def test_sensor_unavailable_without_upload_time(hass: HomeAssistant):
    api = make_api()
    data = dict(SAMPLE_IM_DATA)
    data.pop("UPLOAD_TIME")
    sensor = _make_sensor(api, ONGRID_SENSORS[0], data)
    assert sensor.available is False


def test_sensor_unavailable_with_bad_upload_time(hass: HomeAssistant):
    api = make_api()
    sensor = _make_sensor(api, ONGRID_SENSORS[0], _fresh_data(UPLOAD_TIME="bad-date"))
    assert sensor.available is False


def test_sensor_available_with_timezone_upload(hass: HomeAssistant):
    from datetime import datetime, timezone

    api = make_api()
    upload = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
    sensor = _make_sensor(api, ONGRID_SENSORS[0], _fresh_data(UPLOAD_TIME=upload))
    assert sensor.available is True


def test_daily_sensor_missing_upload_time_does_not_crash(hass: HomeAssistant):
    api = make_api()
    data = dict(SAMPLE_IM_DATA)
    data.pop("UPLOAD_TIME")
    sensor = _make_sensor(api, ONGRID_SENSORS[1], data)
    sensor._handle_coordinator_update()
    assert sensor.native_value is None
    assert sensor.available is False


def test_daily_sensor_bad_upload_time_does_not_crash(hass: HomeAssistant):
    api = make_api()
    data = _fresh_data(UPLOAD_TIME="not-a-date")
    sensor = _make_sensor(api, ONGRID_SENSORS[1], data)
    sensor._handle_coordinator_update()
    assert sensor.native_value is None
    assert sensor.available is False


def test_last_upload_sensor_value(hass: HomeAssistant):
    from datetime import datetime

    api = make_api()
    now = datetime.now().replace(microsecond=0)
    description = next(s for s in ONGRID_SENSORS if s.key == "LastUpload")
    sensor = _make_sensor(api, description, _fresh_data(UPLOAD_TIME=now.isoformat()))
    sensor._handle_coordinator_update()
    assert sensor.native_value == now
    assert sensor.available is True


def test_last_upload_sensor_bad_or_missing_value(hass: HomeAssistant):
    api = make_api()
    description = next(s for s in HYBRID_SENSORS if s.key == "LastUpload")
    for value in (None, "bad-date", "", 123):
        data = dict(SAMPLE_IM_DATA)
        if value is None:
            data.pop("UPLOAD_TIME", None)
        else:
            data["UPLOAD_TIME"] = value
        sensor = _make_sensor(api, description, data)
        sensor._handle_coordinator_update()
        assert sensor.native_value is None
        assert sensor.available is False


def test_parse_upload_time():
    from datetime import datetime

    from custom_components.renac.entity import parse_upload_time

    assert parse_upload_time("2023-06-15T12:00:00") == datetime(2023, 6, 15, 12, 0, 0)
    assert parse_upload_time("2023-06-15T12:00:00Z") is not None
    assert parse_upload_time("2023-06-15T12:00:00+02:00") is not None
    assert parse_upload_time(None) is None
    assert parse_upload_time("") is None
    assert parse_upload_time("not-a-date") is None
    assert parse_upload_time(12345) is None


async def test_sensor_setup_auth_failure_starts_reauth(hass: HomeAssistant):
    """A sensor setup with an invalid token starts reauthentication."""
    api = make_api()
    api.token = None
    coordinator = MagicMock(spec=RenacCoordinator)
    coordinator.data = {"INV123": SAMPLE_IM_DATA}
    config_entry = MagicMock()
    config_entry.entry_id = "test"
    hass.data.setdefault(DOMAIN, {})["test"] = RenacData(api, coordinator)
    with pytest.raises(ConfigEntryAuthFailed):
        await async_setup_entry(hass, config_entry, MagicMock())
    config_entry.async_start_reauth.assert_called_once_with(hass)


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
