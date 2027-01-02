"""Tests for the Renac integration setup and services."""

from datetime import date
from unittest.mock import AsyncMock, patch

import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pyrenac import InverterType

from custom_components.renac.const import DOMAIN

from conftest import SAMPLE_IM_DATA, make_api

ENTRY_DATA = {"username": "user@example.com", "password": "secret"}


def _patch_api(api):
    return patch("custom_components.renac.PyRenac", return_value=api)


async def test_setup_auth_failure_starts_reauth(hass: HomeAssistant):
    """An invalid token during setup starts the reauth flow."""
    api = make_api()
    api.token = None
    entry = MockConfigEntry(domain=DOMAIN, data=ENTRY_DATA)
    entry.add_to_hass(hass)

    with _patch_api(api):
        await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    assert entry.state is ConfigEntryState.SETUP_ERROR
    flows = hass.config_entries.flow.async_progress()
    assert any(
        flow["context"]["source"] == "reauth"
        and flow["context"]["entry_id"] == entry.entry_id
        for flow in flows
    )


async def test_setup_and_unload_entry(hass: HomeAssistant):
    """The entry sets up platforms, registers the service, and unloads."""
    api = make_api()
    entry = MockConfigEntry(domain=DOMAIN, data=ENTRY_DATA, entry_id="test1")
    entry.add_to_hass(hass)

    with _patch_api(api):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    assert entry.state is ConfigEntryState.LOADED
    assert entry.entry_id in hass.data[DOMAIN]
    assert hass.services.has_service(DOMAIN, "sync_recorder")
    assert len(hass.states.async_entity_ids("sensor")) > 0

    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.NOT_LOADED
    assert entry.entry_id not in hass.data[DOMAIN]


async def test_setup_creates_ongrid_sensors(hass: HomeAssistant):
    """An ONGRID inverter creates only sensors and no binary sensors."""
    api = make_api()
    entry = MockConfigEntry(domain=DOMAIN, data=ENTRY_DATA)
    entry.add_to_hass(hass)

    with _patch_api(api):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    sensor_states = [
        state for state in hass.states.async_all("sensor") if state.entity_id.startswith("sensor.roof_")
    ]
    binary_states = [
        state
        for state in hass.states.async_all("binary_sensor")
        if state.entity_id.startswith("binary_sensor.roof_")
    ]
    assert len(sensor_states) > 0
    assert binary_states == []


async def test_setup_creates_hybrid_sensors_and_binary_sensors(hass: HomeAssistant):
    """A HYBRID inverter creates sensors and binary sensors."""
    api = make_api(data=dict(SAMPLE_IM_DATA))
    from pyrenac import InverterType

    api.getType.return_value = InverterType.HYBRID
    entry = MockConfigEntry(domain=DOMAIN, data=ENTRY_DATA)
    entry.add_to_hass(hass)

    with _patch_api(api):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    binary_states = [
        state
        for state in hass.states.async_all("binary_sensor")
        if state.entity_id.startswith("binary_sensor.roof_")
    ]
    assert len(binary_states) == 4


async def test_setup_creates_device_per_serial(hass: HomeAssistant):
    """Each serial number reported by the API becomes its own device."""
    api = make_api(InverterType.ONGRID, serials=["INV123", "INV456"])
    entry = MockConfigEntry(domain=DOMAIN, data=ENTRY_DATA)
    entry.add_to_hass(hass)

    with _patch_api(api):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    registry = dr.async_get(hass)
    for serial in ("INV123", "INV456"):
        device = registry.async_get_device(identifiers={(DOMAIN, serial)})
        assert device is not None
        assert device.serial_number == serial

    sensor_ids = set(hass.states.async_entity_ids("sensor"))
    assert any(eid.startswith("sensor.roof_inv123_") for eid in sensor_ids)
    assert any(eid.startswith("sensor.roof_inv456_") for eid in sensor_ids)


async def test_setup_creates_binary_sensors_for_each_hybrid_serial(hass: HomeAssistant):
    """Each hybrid inverter gets its own binary sensors."""
    api = make_api(InverterType.HYBRID, serials=["INV123", "INV456"])
    entry = MockConfigEntry(domain=DOMAIN, data=ENTRY_DATA)
    entry.add_to_hass(hass)

    with _patch_api(api):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    binary_ids = hass.states.async_entity_ids("binary_sensor")
    assert len(binary_ids) == 8
    assert any(eid.startswith("binary_sensor.roof_inv123_") for eid in binary_ids)
    assert any(eid.startswith("binary_sensor.roof_inv456_") for eid in binary_ids)


async def test_sync_recorder_service(hass: HomeAssistant):
    """The sync_recorder service imports statistics for the date range."""
    api = make_api()
    api.async_get_historical_data = AsyncMock(
        return_value=[
            {"TIME": "2023-06-15 10:00:00", "ENERGY": 1.0},
            {"TIME": "2023-06-15 11:00:00", "ENERGY": 2.0},
        ]
    )
    entry = MockConfigEntry(domain=DOMAIN, data=ENTRY_DATA)
    entry.add_to_hass(hass)

    with _patch_api(api), patch(
        "custom_components.renac.async_import_statistics"
    ) as import_stats:
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

        await hass.services.async_call(
            DOMAIN,
            "sync_recorder",
            {
                "start": date(2023, 6, 15),
                "end": date(2023, 6, 15),
                "statistic_id": "sensor.my_renac_energy",
            },
            blocking=True,
        )
        import_stats.assert_called_once()
        hass_obj, metadata, stats = import_stats.call_args[0]
        assert metadata["statistic_id"] == "sensor.my_renac_energy"
        assert len(stats) == 2
        assert all(stat is not None for stat in stats)
        assert stats[0]["start"].hour == 10
        assert stats[0]["state"] == 1.0
        assert stats[0]["sum"] == 1.0
        assert stats[1]["start"].hour == 11
        assert stats[1]["state"] == 2.0
        assert stats[1]["sum"] == 2.0
        api.async_get_historical_data.assert_awaited_once_with(date(2023, 6, 15))


async def test_sync_recorder_multiple_days_none(hass: HomeAssistant):
    """None historical data is skipped for every day without crashing."""
    api = make_api()
    api.async_get_historical_data = AsyncMock(return_value=None)
    entry = MockConfigEntry(domain=DOMAIN, data=ENTRY_DATA)
    entry.add_to_hass(hass)

    with _patch_api(api), patch(
        "custom_components.renac.async_import_statistics"
    ) as import_stats:
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

        await hass.services.async_call(
            DOMAIN,
            "sync_recorder",
            {
                "start": date(2023, 6, 14),
                "end": date(2023, 6, 15),
                "statistic_id": "sensor.my_renac_energy",
            },
            blocking=True,
        )
        assert api.async_get_historical_data.await_count == 2
        import_stats.assert_not_called()


async def test_sync_recorder_skips_none_day_and_imports_other(hass: HomeAssistant):
    """A None day is skipped and another day is still imported."""
    api = make_api()
    api.async_get_historical_data = AsyncMock(
        side_effect=[
            None,
            [{"TIME": "2023-06-15 10:00:00", "ENERGY": 3.5}],
        ]
    )
    entry = MockConfigEntry(domain=DOMAIN, data=ENTRY_DATA)
    entry.add_to_hass(hass)

    with _patch_api(api), patch(
        "custom_components.renac.async_import_statistics"
    ) as import_stats:
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

        await hass.services.async_call(
            DOMAIN,
            "sync_recorder",
            {
                "start": date(2023, 6, 14),
                "end": date(2023, 6, 15),
                "statistic_id": "sensor.my_renac_energy",
            },
            blocking=True,
        )
        import_stats.assert_called_once()
        _, metadata, stats = import_stats.call_args[0]
        assert metadata["statistic_id"] == "sensor.my_renac_energy"
        assert len(stats) == 1
        assert stats[0]["state"] == 3.5
        assert stats[0]["start"].hour == 10


async def test_sync_recorder_skips_bad_entries(hass: HomeAssistant):
    """Bad historical entries are skipped and valid ones imported."""
    api = make_api()
    api.async_get_historical_data = AsyncMock(
        return_value=[
            {"TIME": "bad-date", "ENERGY": 1.0},
            {"TIME": "2023-06-15 10:00:00", "ENERGY": "not-a-number"},
            {"ENERGY": 2.0},
            {"TIME": "2023-06-15 11:00:00", "ENERGY": 4.0},
        ]
    )
    entry = MockConfigEntry(domain=DOMAIN, data=ENTRY_DATA)
    entry.add_to_hass(hass)

    with _patch_api(api), patch(
        "custom_components.renac.async_import_statistics"
    ) as import_stats:
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

        await hass.services.async_call(
            DOMAIN,
            "sync_recorder",
            {
                "start": date(2023, 6, 15),
                "end": date(2023, 6, 15),
                "statistic_id": "sensor.my_renac_energy",
            },
            blocking=True,
        )
        import_stats.assert_called_once()
        _, _, stats = import_stats.call_args[0]
        assert len(stats) == 1
        assert stats[0]["state"] == 4.0
        assert stats[0]["start"].hour == 11


async def test_sync_recorder_requires_statistic_id(hass: HomeAssistant):
    """The service rejects calls without statistic_id."""
    import voluptuous as vol

    api = make_api()
    entry = MockConfigEntry(domain=DOMAIN, data=ENTRY_DATA)
    entry.add_to_hass(hass)

    with _patch_api(api):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    with pytest.raises(vol.Invalid):
        await hass.services.async_call(
            DOMAIN,
            "sync_recorder",
            {"start": date(2023, 6, 15), "end": date(2023, 6, 15)},
            blocking=True,
        )
