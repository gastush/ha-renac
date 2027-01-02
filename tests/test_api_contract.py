"""Contract tests between the ha-renac fake API and the real pyrenac client.

The fake API in conftest must accept every call the integration makes.
This test checks those calls against the signatures of the real PyRenac
class, so a pyrenac change breaks the tests instead of the users.
"""

from __future__ import annotations

from datetime import date
import inspect
from pathlib import Path
import re

import pytest
from pyrenac import PyRenac

COMPONENT_DIR = Path(__file__).resolve().parent.parent / "custom_components" / "renac"

# Calls the integration makes on the pyrenac client.
# (method name, positional args, keyword args, is_async)
INTEGRATION_CALLS = [
    ("async_fetch_all", ("im",), {"sn": "INV123"}, True),
    ("async_get_inverters", (), {}, True),
    ("async_get_inverter_data", ("INV123",), {}, True),
    ("async_get_inverter_data", (), {}, True),
    ("async_fetch", ("equ_MODEL_NAME", "inv"), {}, True),
    ("async_login", (), {}, True),
    ("async_get_historical_data", (date(2023, 6, 15),), {}, True),
    ("getSerial", (), {}, False),
    ("getType", ({"im": {}},), {}, False),
    ("fetch_field_value", ({"im": {}}, "SUM_ENERGY"), {}, False),
    ("fetch_field_value", ({"im": {}}, "SUM_ENERGY", "im"), {}, False),
]


def _used_api_methods() -> set[str]:
    """Find every method name called on an api object in the integration."""
    used = set()
    for path in COMPONENT_DIR.glob("*.py"):
        text = path.read_text(encoding="utf-8")
        used |= set(re.findall(r"\bapi\.([a-zA-Z_][a-zA-Z0-9_]*)\s*\(", text))
        used |= set(re.findall(r"\bapi_client\.([a-zA-Z_][a-zA-Z0-9_]*)\s*\(", text))
    return used


def test_integration_only_uses_real_pyrenac_methods():
    """Every api method used by the integration exists on PyRenac."""
    used = _used_api_methods()
    assert used
    for name in sorted(used):
        assert hasattr(PyRenac, name), f"PyRenac has no method {name}"


@pytest.mark.parametrize(
    ("name", "args", "kwargs", "is_async"),
    INTEGRATION_CALLS,
    ids=[f"{c[0]}{c[1]}" for c in INTEGRATION_CALLS],
)
async def test_fake_api_matches_real_pyrenac_signature(
    fake_api, name, args, kwargs, is_async
):
    """The fake API accepts the same call as the real PyRenac client."""
    real_method = getattr(PyRenac, name)
    # The real method must accept this call (skip self).
    inspect.signature(real_method).bind(None, *args, **kwargs)

    result = getattr(fake_api, name)(*args, **kwargs)
    if is_async:
        await result


async def test_fake_async_get_inverters_returns_dict(fake_api):
    """The fake inverter list has the same shape as the real one."""
    inverters = await fake_api.async_get_inverters()
    assert isinstance(inverters, dict)
    assert "INV123" in inverters
    assert inverters["INV123"].equipment_serial == "INV123"


async def test_fake_async_fetch_all_accepts_sn_and_context(fake_api):
    """The fake fetch accepts context and sn keyword arguments."""
    data = await fake_api.async_fetch_all("im", sn="INV123")
    assert isinstance(data, dict)
    assert data == await fake_api.async_fetch_all("im")
