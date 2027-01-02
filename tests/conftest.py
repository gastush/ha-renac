"""Shared fixtures for the Renac integration tests."""

from unittest.mock import AsyncMock, MagicMock

import pytest

from pyrenac import InverterType, RenacInverterData

pytest_plugins = "pytest_homeassistant_custom_component"


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    """Enable loading custom integrations in all tests."""
    yield



SAMPLE_IM_DATA = {
    "SUM_ENERGY": 1234.5,
    "DAY_ENERGY": 12.5,
    "OUTPUT_POWER": 450.0,
    "PV1_VOL": 300.0,
    "PV2_VOL": 301.0,
    "PV1_CUR": 1.5,
    "PV2_CUR": 1.6,
    "PV1_POWER": 450.0,
    "PV2_POWER": 480.0,
    "R_VOL": 230.0,
    "S_VOL": 231.0,
    "T_VOL": 232.0,
    "R_CUR": 1.0,
    "S_CUR": 1.1,
    "T_CUR": 1.2,
    "R_FRE": 50.0,
    "S_FRE": 50.1,
    "T_FRE": 50.2,
    "UPLOAD_TIME": "2023-06-15T12:00:00",
    "ENERGY_TOTAL": 500.0,
    "ENERGY_DAY": 5.0,
    "POWER_LOAD": 100.0,
    "PV_POWER_TOTAL": 250.0,
    "BATTERY1_POWER": -50.0,
    "GRID_POWER": 10.0,
    "BATTERY1_CAPACITY": 80.0,
    "BATTERY1_VOL": 52.0,
    "BATTERY1_CUR": 5.0,
    "BATTERY1_TEMP": 25.0,
    "Meter_Connect_State": 1,
    "BMS_Connect_State": 0,
    "Forbid_Charge_Flag": 0,
    "Forbid_Discharge_Flag": 1,
}


def make_inverter_data(serial="INV123", name="Roof"):
    """Return sample device metadata."""
    return RenacInverterData(
        name=name,
        version="1.0.0",
        fwversion="2.0.0",
        registration_time="2023-01-01 10:00:00",
        equipment_serial=serial,
        model="R3-8K-DT",
    )


def make_api(inverter_type=InverterType.ONGRID, data=None, serials=None):
    """Build a fake PyRenac client with the methods the integration uses."""
    serials = serials or ["INV123"]
    api = MagicMock()
    api.getSerial.return_value = serials[0]
    api.getUniqueId.side_effect = lambda field: f"renac_{field}_{serials[0]}"
    api.async_get_serial_numbers = AsyncMock(return_value=list(serials))

    def inverter_data(sn=None):
        serial = sn or serials[0]
        name = "Roof" if len(serials) == 1 else f"Roof {serial}"
        return make_inverter_data(serial=serial, name=name)

    api.async_get_inverter_data = AsyncMock(side_effect=inverter_data)
    api.async_get_inverters = AsyncMock(
        side_effect=lambda: {sn: inverter_data(sn) for sn in serials}
    )

    def fetch_all(context=None, sn=None):
        return data if data is not None else SAMPLE_IM_DATA

    api.async_fetch_all = AsyncMock(side_effect=fetch_all)
    api.async_login = AsyncMock(return_value=None)
    api.token = "token"
    api.async_fetch = AsyncMock(return_value="R3-8K-DT")
    api.async_get_historical_data = AsyncMock(return_value=[])
    api.getType.return_value = inverter_type

    def fetch_field_value(all_data, field, context=None):
        if context is None:
            context = "im"
        if all_data is not None:
            if all_data.get(context) is not None:
                return all_data[context].get(field)
            return all_data.get(field)
        return None

    api.fetch_field_value.side_effect = fetch_field_value
    return api


@pytest.fixture
def fake_api():
    """Return a fake ONGRID API client."""
    return make_api()


@pytest.fixture
def fake_hybrid_api():
    """Return a fake HYBRID API client."""
    return make_api(InverterType.HYBRID)


@pytest.fixture
def mock_setup_entry():
    """Patch the integration's PyRenac class for setup tests."""
    from unittest.mock import patch

    with patch("custom_components.renac.PyRenac") as pyrenac_cls:
        yield pyrenac_cls
