"""Entity class for Renac inverter."""

from __future__ import annotations

import asyncio
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
import threading
from typing import Any, TypeVar
from collections.abc import Coroutine

from pyrenac import PyRenac, RenacInverterData

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, UPLOAD_TIME_STALE_AFTER
from .coordinator import RenacCoordinator, is_auth_error

__all__ = [
    "run_coroutine_sync",
]

T = TypeVar("T")


def run_coroutine_sync(coroutine: Coroutine[Any, Any, T], timeout: float = 30) -> T:
    def run_in_new_loop():
        new_loop = asyncio.new_event_loop()
        asyncio.set_event_loop(new_loop)
        try:
            return new_loop.run_until_complete(coroutine)
        finally:
            new_loop.close()

    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(coroutine)

    if threading.current_thread() is threading.main_thread():
        if not loop.is_running():
            return loop.run_until_complete(coroutine)
        else:
            with ThreadPoolExecutor() as pool:
                future = pool.submit(run_in_new_loop)
                return future.result(timeout=timeout)
    else:
        return asyncio.run_coroutine_threadsafe(coroutine, loop).result()


def parse_upload_time(value: Any) -> datetime | None:
    """Parse an UPLOAD_TIME value as a naive local datetime.

    Returns None when the value is missing, not a string, or not ISO format.
    """
    if not isinstance(value, str) or not value:
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is not None:
        parsed = parsed.astimezone().replace(tzinfo=None)
    return parsed


class RenacEntity(CoordinatorEntity[RenacCoordinator]):
    """Renac entity."""

    def __init__(
        self,
        name: str,
        api: PyRenac,
        coordinator: RenacCoordinator,
        serial: str,
    ) -> None:
        """Initialize the Renac entity."""
        super().__init__(coordinator)
        self.serial = serial
        data: RenacInverterData

        try:
            data = run_coroutine_sync(api.async_get_inverter_data(serial))
        except Exception as err:
            if is_auth_error(err):
                raise ConfigEntryAuthFailed(
                    "Invalid Renac credentials"
                ) from err
            raise
        if not api.token:
            raise ConfigEntryAuthFailed("Renac login failed")

        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, self.serial)},
            manufacturer="Renac",
            model=data.model,
            name=data.name,
            hw_version=data.fwversion,
            serial_number=self.serial,
        )

        self.api = api

        self._attr_unique_id = self.serial + f"{name}"

    @property
    def available(self) -> bool:
        """Return True only when the inverter uploaded data recently."""
        if not super().available:
            return False
        all_data = (self.coordinator.data or {}).get(self.serial) or {}
        upload_time = parse_upload_time(
            self.api.fetch_field_value(all_data, "UPLOAD_TIME")
        )
        if upload_time is None:
            return False
        return datetime.now() - upload_time <= UPLOAD_TIME_STALE_AFTER
