"""Sensor data of the Renac inverter."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
import logging


from pyrenac import InverterType, PyRenac

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import (
    EntityCategory,
    UnitOfElectricCurrent,
    UnitOfElectricPotential,
    UnitOfEnergy,
    UnitOfFrequency,
    UnitOfPower,
    UnitOfTemperature,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import RenacData
from .const import DOMAIN
from .coordinator import RenacCoordinator
from .entity import RenacEntity, parse_upload_time

_LOGGER = logging.getLogger(__name__)


@dataclass(frozen=True, kw_only=True)
class RenacSensorEntityDescription(SensorEntityDescription):
    """Description of a Renac sensor."""

    raw_format: bool
    daily_reset: bool
    internal_key: str


ONGRID_SENSORS: tuple[RenacSensorEntityDescription, ...] = (
    RenacSensorEntityDescription(
        internal_key="SUM_ENERGY",
        key="totalPower",
        translation_key="totalpower",
        raw_format=True,
        device_class=SensorDeviceClass.ENERGY,
        state_class=SensorStateClass.TOTAL_INCREASING,
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        daily_reset=False,
    ),
    RenacSensorEntityDescription(
        internal_key="DAY_ENERGY",
        key="todayPower",
        translation_key="todaypower",
        raw_format=True,
        device_class=SensorDeviceClass.ENERGY,
        state_class=SensorStateClass.TOTAL,
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        daily_reset=True,
    ),
    RenacSensorEntityDescription(
        internal_key="OUTPUT_POWER",
        key="acPower",
        translation_key="acpower",
        raw_format=True,
        device_class=SensorDeviceClass.POWER,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfPower.WATT,
        daily_reset=False,
    ),
    RenacSensorEntityDescription(
        internal_key="PV1_VOL",
        key="PV1voltage",
        translation_key="pv1voltage",
        raw_format=True,
        device_class=SensorDeviceClass.VOLTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfElectricPotential.VOLT,
        daily_reset=False,
    ),
    RenacSensorEntityDescription(
        internal_key="PV2_VOL",
        key="PV2voltage",
        translation_key="pv2voltage",
        raw_format=True,
        device_class=SensorDeviceClass.VOLTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfElectricPotential.VOLT,
        daily_reset=False,
    ),
    RenacSensorEntityDescription(
        internal_key="PV1_CUR",
        key="PV1current",
        translation_key="pv1current",
        raw_format=True,
        device_class=SensorDeviceClass.CURRENT,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfElectricCurrent.AMPERE,
        daily_reset=False,
    ),
    RenacSensorEntityDescription(
        internal_key="PV2_CUR",
        key="PV2current",
        translation_key="pv2current",
        raw_format=True,
        device_class=SensorDeviceClass.CURRENT,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfElectricCurrent.AMPERE,
        daily_reset=False,
    ),
    RenacSensorEntityDescription(
        internal_key="PV1_POWER",
        key="PV1power",
        translation_key="pv1power",
        raw_format=True,
        device_class=SensorDeviceClass.POWER,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfPower.WATT,
        daily_reset=False,
    ),
    RenacSensorEntityDescription(
        internal_key="PV2_POWER",
        key="PV2power",
        translation_key="pv2power",
        raw_format=True,
        device_class=SensorDeviceClass.POWER,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfPower.WATT,
        daily_reset=False,
    ),
    RenacSensorEntityDescription(
        internal_key="R_VOL",
        key="Rvoltage",
        translation_key="rvoltage",
        raw_format=True,
        device_class=SensorDeviceClass.VOLTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfElectricPotential.VOLT,
        daily_reset=False,
    ),
    RenacSensorEntityDescription(
        internal_key="S_VOL",
        key="Svoltage",
        translation_key="svoltage",
        raw_format=True,
        device_class=SensorDeviceClass.VOLTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfElectricPotential.VOLT,
        daily_reset=False,
    ),
    RenacSensorEntityDescription(
        internal_key="T_VOL",
        key="Tvoltage",
        translation_key="tvoltage",
        raw_format=True,
        device_class=SensorDeviceClass.VOLTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfElectricPotential.VOLT,
        daily_reset=False,
    ),
    RenacSensorEntityDescription(
        internal_key="R_CUR",
        key="Rcurrent",
        translation_key="rcurrent",
        raw_format=True,
        device_class=SensorDeviceClass.CURRENT,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfElectricCurrent.AMPERE,
        daily_reset=False,
    ),
    RenacSensorEntityDescription(
        internal_key="S_CUR",
        key="Scurrent",
        translation_key="scurrent",
        raw_format=True,
        device_class=SensorDeviceClass.CURRENT,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfElectricCurrent.AMPERE,
        daily_reset=False,
    ),
    RenacSensorEntityDescription(
        internal_key="T_CUR",
        key="Tcurrent",
        translation_key="tcurrent",
        raw_format=True,
        device_class=SensorDeviceClass.CURRENT,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfElectricCurrent.AMPERE,
        daily_reset=False,
    ),
    RenacSensorEntityDescription(
        internal_key="R_FRE",
        key="Rfrequency",
        translation_key="rfrequency",
        raw_format=True,
        device_class=SensorDeviceClass.FREQUENCY,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfFrequency.HERTZ,
        daily_reset=False,
    ),
    RenacSensorEntityDescription(
        internal_key="S_FRE",
        key="Sfrequency",
        translation_key="sfrequency",
        raw_format=True,
        device_class=SensorDeviceClass.FREQUENCY,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfFrequency.HERTZ,
        daily_reset=False,
    ),
    RenacSensorEntityDescription(
        internal_key="T_FRE",
        key="Tfrequency",
        translation_key="tfrequency",
        raw_format=True,
        device_class=SensorDeviceClass.FREQUENCY,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfFrequency.HERTZ,
        daily_reset=False,
    ),
    RenacSensorEntityDescription(
        internal_key="UPLOAD_TIME",
        key="LastUpload",
        translation_key="lastupload",
        raw_format=True,
        device_class=SensorDeviceClass.TIMESTAMP,
        daily_reset=False,
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
)

HYBRID_SENSORS: tuple[RenacSensorEntityDescription, ...] = (
    RenacSensorEntityDescription(
        internal_key="ENERGY_TOTAL",
        key="ENERGY_TOTAL",
        translation_key="energy_total",
        raw_format=True,
        device_class=SensorDeviceClass.ENERGY,
        state_class=SensorStateClass.TOTAL_INCREASING,
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        daily_reset=False,
    ),
    RenacSensorEntityDescription(
        internal_key="ENERGY_DAY",
        key="ENERGY_TODAY",
        translation_key="energy_today",
        raw_format=True,
        device_class=SensorDeviceClass.ENERGY,
        state_class=SensorStateClass.TOTAL,
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        daily_reset=True,
    ),
    RenacSensorEntityDescription(
        internal_key="POWER_LOAD",
        key="Load",
        translation_key="load",
        raw_format=True,
        device_class=SensorDeviceClass.POWER,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfPower.WATT,
        daily_reset=False,
    ),
    RenacSensorEntityDescription(
        internal_key="PV_POWER_TOTAL",
        key="PV",
        translation_key="pv",
        raw_format=True,
        device_class=SensorDeviceClass.POWER,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfPower.WATT,
        daily_reset=False,
    ),
    RenacSensorEntityDescription(
        internal_key="BATTERY1_POWER",
        key="BAT",
        translation_key="bat",
        raw_format=True,
        device_class=SensorDeviceClass.POWER,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfPower.WATT,
        daily_reset=False,
    ),
    RenacSensorEntityDescription(
        internal_key="GRID_POWER",
        key="GRID",
        translation_key="grid",
        raw_format=True,
        device_class=SensorDeviceClass.POWER,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfPower.WATT,
        daily_reset=False,
    ),
    RenacSensorEntityDescription(
        internal_key="BATTERY1_CAPACITY",
        key="CAPACITY_CHARGE",
        translation_key="capacity_charge",
        raw_format=True,
        device_class=SensorDeviceClass.BATTERY,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement="%",
        daily_reset=False,
    ),
    RenacSensorEntityDescription(
        internal_key="BATTERY1_VOL",
        key="BatteryVoltage",
        translation_key="batteryvoltage",
        raw_format=True,
        device_class=SensorDeviceClass.VOLTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfElectricPotential.VOLT,
        daily_reset=False,
    ),
    RenacSensorEntityDescription(
        internal_key="BATTERY1_CUR",
        key="BatteryCurrent",
        translation_key="batterycurrent",
        raw_format=True,
        device_class=SensorDeviceClass.CURRENT,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfElectricCurrent.AMPERE,
        daily_reset=False,
    ),
    RenacSensorEntityDescription(
        internal_key="BATTERY1_TEMP",
        key="BatteryTemperature",
        translation_key="batterytemperature",
        raw_format=True,
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        daily_reset=False,
    ),
    RenacSensorEntityDescription(
        internal_key="BATTERY1_CHARGE_ENERGY_DAY",
        key="BatteryChargeToday",
        translation_key="batterychargetoday",
        raw_format=True,
        device_class=SensorDeviceClass.ENERGY,
        state_class=SensorStateClass.TOTAL,
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        daily_reset=True,
    ),
    RenacSensorEntityDescription(
        internal_key="BATTERY1_DISCHARGE_ENERGY_DAY",
        key="BatteryDischargeToday",
        translation_key="batterydischargetoday",
        raw_format=True,
        device_class=SensorDeviceClass.ENERGY,
        state_class=SensorStateClass.TOTAL,
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        daily_reset=True,
    ),
    RenacSensorEntityDescription(
        internal_key="GRID_VOL",
        key="GridVoltage",
        translation_key="gridvoltage",
        raw_format=True,
        device_class=SensorDeviceClass.VOLTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfElectricPotential.VOLT,
        daily_reset=False,
    ),
    RenacSensorEntityDescription(
        internal_key="GRID_FRE",
        key="GridFrequency",
        translation_key="gridfrequency",
        raw_format=True,
        device_class=SensorDeviceClass.FREQUENCY,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfFrequency.HERTZ,
        daily_reset=False,
    ),
    RenacSensorEntityDescription(
        internal_key="METER_FEEDIN_DAY",
        key="GridFeedInToday",
        translation_key="gridfeedintoday",
        raw_format=True,
        device_class=SensorDeviceClass.ENERGY,
        state_class=SensorStateClass.TOTAL,
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        daily_reset=True,
    ),
    RenacSensorEntityDescription(
        internal_key="METER_CONSUM_DAY",
        key="GridConsumptionToday",
        translation_key="gridconsumptiontoday",
        raw_format=True,
        device_class=SensorDeviceClass.ENERGY,
        state_class=SensorStateClass.TOTAL,
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        daily_reset=True,
    ),
    # Fields reported by single-phase storage inverters (e.g. ESC5000-DS),
    # where GRID_POWER stays 0 and the grid exchange comes from the meter.
    RenacSensorEntityDescription(
        internal_key="Meter1_Power",
        key="MeterPower",
        translation_key="meterpower",
        raw_format=True,
        device_class=SensorDeviceClass.POWER,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfPower.WATT,
        daily_reset=False,
    ),
    RenacSensorEntityDescription(
        internal_key="METER_CONSUM_TOTAL",
        key="GridConsumptionTotal",
        translation_key="gridconsumptiontotal",
        raw_format=True,
        device_class=SensorDeviceClass.ENERGY,
        state_class=SensorStateClass.TOTAL_INCREASING,
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        daily_reset=False,
    ),
    RenacSensorEntityDescription(
        internal_key="METER_FEEDIN_TOTAL",
        key="GridFeedInTotal",
        translation_key="gridfeedintotal",
        raw_format=True,
        device_class=SensorDeviceClass.ENERGY,
        state_class=SensorStateClass.TOTAL_INCREASING,
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        daily_reset=False,
    ),
    RenacSensorEntityDescription(
        internal_key="PV_ENERGY_DAY",
        key="PVEnergyToday",
        translation_key="pvenergytoday",
        raw_format=True,
        device_class=SensorDeviceClass.ENERGY,
        state_class=SensorStateClass.TOTAL,
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        daily_reset=True,
    ),
    RenacSensorEntityDescription(
        internal_key="PV_ENERGY_TOTAL",
        key="PVEnergyTotal",
        translation_key="pvenergytotal",
        raw_format=True,
        device_class=SensorDeviceClass.ENERGY,
        state_class=SensorStateClass.TOTAL_INCREASING,
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        daily_reset=False,
    ),
    RenacSensorEntityDescription(
        internal_key="ENERGY_DAY_LOAD",
        key="LoadEnergyToday",
        translation_key="loadenergytoday",
        raw_format=True,
        device_class=SensorDeviceClass.ENERGY,
        state_class=SensorStateClass.TOTAL,
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        daily_reset=True,
    ),
    RenacSensorEntityDescription(
        internal_key="ENERGY_TOTAL_LOAD",
        key="LoadEnergyTotal",
        translation_key="loadenergytotal",
        raw_format=True,
        device_class=SensorDeviceClass.ENERGY,
        state_class=SensorStateClass.TOTAL_INCREASING,
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        daily_reset=False,
    ),
    RenacSensorEntityDescription(
        internal_key="BATTERY1_CHARGE_ENERGY_TOTAL",
        key="BatteryChargeTotal",
        translation_key="batterychargetotal",
        raw_format=True,
        device_class=SensorDeviceClass.ENERGY,
        state_class=SensorStateClass.TOTAL_INCREASING,
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        daily_reset=False,
    ),
    RenacSensorEntityDescription(
        internal_key="BATTERY1_DISCHARGE_ENERGY_TOTAL",
        key="BatteryDischargeTotal",
        translation_key="batterydischargetotal",
        raw_format=True,
        device_class=SensorDeviceClass.ENERGY,
        state_class=SensorStateClass.TOTAL_INCREASING,
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        daily_reset=False,
    ),
    RenacSensorEntityDescription(
        internal_key="EPS_POWER",
        key="EPSPower",
        translation_key="epspower",
        raw_format=True,
        device_class=SensorDeviceClass.POWER,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfPower.WATT,
        daily_reset=False,
    ),
    RenacSensorEntityDescription(
        internal_key="EPS_ENERGY_DAY",
        key="EPSEnergyToday",
        translation_key="epsenergytoday",
        raw_format=True,
        device_class=SensorDeviceClass.ENERGY,
        state_class=SensorStateClass.TOTAL,
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        daily_reset=True,
    ),
    RenacSensorEntityDescription(
        internal_key="INV_TEMPERATURE",
        key="InverterTemperature",
        translation_key="invertertemperature",
        raw_format=True,
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        daily_reset=False,
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
    RenacSensorEntityDescription(
        internal_key="Inverter_State",
        key="InverterState",
        translation_key="inverterstate",
        raw_format=True,
        daily_reset=False,
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
    RenacSensorEntityDescription(
        internal_key="INV_FAULT_MESSAGE",
        key="FaultMessage",
        translation_key="faultmessage",
        raw_format=True,
        daily_reset=False,
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
    RenacSensorEntityDescription(
        internal_key="UPLOAD_TIME",
        key="LastUpload",
        translation_key="lastupload",
        raw_format=True,
        device_class=SensorDeviceClass.TIMESTAMP,
        daily_reset=False,
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
)


class RenacSensor(RenacEntity, SensorEntity):
    """Get a sensor data from the Renson API and store it in the state of the class."""

    _attr_has_entity_name = True

    def __init__(
        self,
        description: RenacSensorEntityDescription,
        api: PyRenac,
        coordinator: RenacCoordinator,
        serial: str,
    ) -> None:
        """Initialize class."""
        super().__init__(description.key, api, coordinator, serial)
        _LOGGER.info("Creating Sensor %s", description.key)
        self.field = description.key
        self.entity_description = description
        self.daily_reset = description.daily_reset
        self.raw_format = description.raw_format
        self.internal_key = description.internal_key

    @callback
    def _handle_coordinator_update(self) -> None:
        """Handle updated data from the coordinator."""
        all_data = (self.coordinator.data or {}).get(self.serial)

        last_upload = parse_upload_time(
            self.api.fetch_field_value(all_data, "UPLOAD_TIME")
        )
        if self.daily_reset:
            # Only consider the update if it was uploaded on the same day.
            if last_upload is not None and last_upload >= datetime.now().replace(
                hour=0, minute=0, second=0, microsecond=0
            ):
                value = self.api.fetch_field_value(all_data, self.internal_key)
                self._attr_native_value = value
                self._attr_last_reset = last_upload.replace(
                    hour=0, minute=0, second=0, microsecond=0
                )
        elif self.entity_description.device_class == SensorDeviceClass.TIMESTAMP:
            self._attr_native_value = last_upload
        else:
            value = self.api.fetch_field_value(all_data, self.internal_key)
            self._attr_native_value = value

        self.async_write_ha_state()


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the Renson sensor platform."""

    _LOGGER.info("Setup entries")
    data: RenacData = hass.data[DOMAIN][config_entry.entry_id]

    entities = []
    try:
        for serial, inverter_data in (data.coordinator.data or {}).items():
            if data.api.getType(inverter_data) == InverterType.ONGRID:
                _LOGGER.info("On Grid inverter entries for %s", serial)
                descriptions = ONGRID_SENSORS
            else:
                _LOGGER.info("Hybrid inverter entries for %s", serial)
                descriptions = HYBRID_SENSORS
            entities.extend(
                RenacSensor(description, data.api, data.coordinator, serial)
                for description in descriptions
            )
    except ConfigEntryAuthFailed:
        config_entry.async_start_reauth(hass)
        raise

    async_add_entities(entities, update_before_add=True)
