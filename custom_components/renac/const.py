"""Constants for the Renac Inverter integration."""

from datetime import timedelta

DOMAIN = "renac"

CONF_EQUIPSN = "equipment_serial"

# Sensors become unavailable when the last inverter upload is older than this.
UPLOAD_TIME_STALE_AFTER = timedelta(hours=1)
