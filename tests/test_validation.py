"""Validation tests for Home Assistant and HACS requirements.

These tests run without Home Assistant and verify the static structure of the
integration: manifest, HACS metadata, translations, services and workflows.
"""

from __future__ import annotations

import ast
import json
from pathlib import Path
import re

import yaml

REPO_ROOT = Path(__file__).resolve().parent.parent
COMPONENT_DIR = REPO_ROOT / "custom_components" / "renac"

SEMVER = re.compile(r"^\d+\.\d+\.\d+$")

MANIFEST_REQUIRED_KEYS = {
    "domain",
    "name",
    "codeowners",
    "documentation",
    "iot_class",
    "version",
    "requirements",
}

ALLOWED_IOT_CLASSES = {
    "assumed_state",
    "cloud_polling",
    "cloud_push",
    "local_polling",
    "local_push",
}

HACS_ALLOWED_KEYS = {
    "name",
    "render_readme",
    "homeassistant",
    "hacs",
    "zip_release",
    "filename",
    "content_in_root",
    "hide_default_branch",
    "country",
    "persistent_directory",
    "category",
    "domains",
    "iot_class",
}


def _load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def _manifest():
    return _load_json(COMPONENT_DIR / "manifest.json")


def _iter_translation_leaves(node, prefix=""):
    """Yield the dotted paths of the leaf keys of a translation tree."""
    if isinstance(node, dict):
        for key, value in node.items():
            yield from _iter_translation_leaves(value, f"{prefix}.{key}" if prefix else key)
    elif isinstance(node, list):
        for index, value in enumerate(node):
            yield from _iter_translation_leaves(value, f"{prefix}.{index}")
    else:
        yield prefix


def test_manifest_is_valid_json_object():
    manifest = _manifest()
    assert isinstance(manifest, dict)


def test_manifest_keys_are_sorted():
    keys = list(_manifest())
    assert keys[:2] == ["domain", "name"]
    assert keys[2:] == sorted(keys[2:])


def test_manifest_has_required_keys():
    manifest = _manifest()
    missing = MANIFEST_REQUIRED_KEYS - manifest.keys()
    assert not missing, f"Missing manifest keys: {missing}"


def test_manifest_domain_matches_folder_and_const():
    from custom_components.renac.const import DOMAIN

    manifest = _manifest()
    assert manifest["domain"] == DOMAIN
    assert manifest["domain"] == COMPONENT_DIR.name


def test_manifest_name_and_version():
    manifest = _manifest()
    assert isinstance(manifest["name"], str) and manifest["name"]
    assert SEMVER.match(manifest["version"]), "version must be MAJOR.MINOR.PATCH"


def test_manifest_codeowners():
    codeowners = _manifest()["codeowners"]
    assert isinstance(codeowners, list) and codeowners
    for owner in codeowners:
        assert re.match(r"^@[A-Za-z0-9-]+$", owner), f"Invalid codeowner {owner}"


def test_manifest_issue_tracker():
    issue_tracker = _manifest()["issue_tracker"]
    assert issue_tracker.startswith("https://")


def test_manifest_no_core_requirements():
    requirements = _manifest()["requirements"]
    for core_package in ("aiohttp", "requests", "homeassistant", "voluptuous"):
        assert core_package not in requirements


def test_manifest_recorder_dependency():
    manifest = _manifest()
    declared = set(manifest.get("dependencies", [])) | set(
        manifest.get("after_dependencies", [])
    )
    assert "recorder" in declared


def test_translation_keys_are_valid():
    pattern = re.compile(r"^[a-z0-9-_]+$")
    for path in (COMPONENT_DIR / "strings.json", COMPONENT_DIR / "translations" / "en.json"):
        data = _load_json(path)
        for domain, keys in data["entity"].items():
            for key in keys:
                assert pattern.match(key), f"Invalid key {key} in {path.name}/{domain}"


def test_manifest_documentation_url():
    documentation = _manifest()["documentation"]
    assert documentation.startswith("https://")
    assert "ha-renac" in documentation


def test_manifest_iot_class():
    iot_class = _manifest()["iot_class"]
    assert iot_class in ALLOWED_IOT_CLASSES


def test_manifest_requirements():
    manifest = _manifest()
    assert isinstance(manifest["requirements"], list)
    assert any(req.startswith("pyrenac") for req in manifest["requirements"])


def test_manifest_requires_installed_pyrenac_version():
    """The installed pyrenac is not older than the manifest minimum."""
    from importlib.metadata import version

    requirement = next(
        req for req in _manifest()["requirements"] if req.startswith("pyrenac")
    )
    assert ">=" in requirement
    required = tuple(int(part) for part in requirement.split(">=")[1].split("."))
    installed = tuple(int(part) for part in version("pyrenac").split(".")[:3])
    assert installed >= required


def test_manifest_config_flow_is_bool():
    manifest = _manifest()
    if "config_flow" in manifest:
        assert isinstance(manifest["config_flow"], bool)


def test_manifest_loggers():
    manifest = _manifest()
    if "loggers" in manifest:
        assert isinstance(manifest["loggers"], list)
        for logger in manifest["loggers"]:
            assert logger == "custom_components.renac"


def test_hacs_json_is_valid():
    hacs = _load_json(REPO_ROOT / "hacs.json")
    assert isinstance(hacs, dict)


def test_hacs_json_required_keys():
    hacs = _load_json(REPO_ROOT / "hacs.json")
    assert isinstance(hacs.get("name"), str) and hacs["name"].strip()


def test_hacs_json_allowed_keys():
    hacs = _load_json(REPO_ROOT / "hacs.json")
    unknown = set(hacs) - HACS_ALLOWED_KEYS
    assert not unknown, f"Unknown hacs.json keys: {unknown}"


def test_hacs_json_homeassistant_version():
    hacs = _load_json(REPO_ROOT / "hacs.json")
    if "homeassistant" in hacs:
        assert SEMVER.match(hacs["homeassistant"])


def test_hacs_json_render_readme():
    hacs = _load_json(REPO_ROOT / "hacs.json")
    if "render_readme" in hacs:
        assert isinstance(hacs["render_readme"], bool)


def test_repository_has_required_files():
    for relative in (
        "hacs.json",
        "README.md",
        "LICENSE",
        "custom_components/renac/__init__.py",
        "custom_components/renac/manifest.json",
        "custom_components/renac/strings.json",
        "custom_components/renac/services.yaml",
        "custom_components/renac/translations/en.json",
    ):
        assert (REPO_ROOT / relative).is_file(), f"Missing {relative}"


def test_brand_assets_exist():
    brand = COMPONENT_DIR / "brand"
    for name in ("icon.png", "icon@2x.png", "logo.png", "logo@2x.png"):
        assert (brand / name).is_file(), f"Missing brand/{name}"


def test_python_files_compile():
    files = list(COMPONENT_DIR.glob("*.py"))
    assert files
    for path in files:
        ast.parse(path.read_text(encoding="utf-8"), filename=str(path))


def test_strings_and_translation_structure_match():
    strings = _load_json(COMPONENT_DIR / "strings.json")
    english = _load_json(COMPONENT_DIR / "translations" / "en.json")
    assert set(_iter_translation_leaves(strings)) == set(
        _iter_translation_leaves(english)
    )


def test_config_flow_translations_present():
    strings = _load_json(COMPONENT_DIR / "strings.json")
    config = strings["config"]
    assert "user" in config["step"]
    data = config["step"]["user"]["data"]
    assert "username" in data
    assert "password" in data
    for error in ("cannot_connect", "invalid_auth", "unknown"):
        assert error in config["error"]


def test_sensor_translation_keys_present():
    from custom_components.renac.sensor import HYBRID_SENSORS, ONGRID_SENSORS

    strings = _load_json(COMPONENT_DIR / "strings.json")
    sensor_names = strings["entity"]["sensor"]
    missing = [
        description.translation_key
        for description in ONGRID_SENSORS + HYBRID_SENSORS
        if description.translation_key not in sensor_names
    ]
    assert not missing, f"Missing sensor translations: {sorted(set(missing))}"


def test_binary_sensor_translation_keys_present():
    from custom_components.renac.binary_sensor import HYBRID_BINARY_SENSORS

    strings = _load_json(COMPONENT_DIR / "strings.json")
    binary_names = strings["entity"]["binary_sensor"]
    missing = [
        description.translation_key
        for description in HYBRID_BINARY_SENSORS
        if description.translation_key not in binary_names
    ]
    assert not missing, f"Missing binary_sensor translations: {sorted(set(missing))}"


def test_sensor_translation_names_are_strings():
    strings = _load_json(COMPONENT_DIR / "strings.json")
    for domain in ("sensor", "binary_sensor"):
        for key, value in strings["entity"].get(domain, {}).items():
            assert isinstance(value.get("name"), str) and value["name"], key


def test_services_yaml_matches_schema():
    from custom_components.renac import SYNC_RECORDER_SCHEMA, SYNC_RECORDER_SERVICE_NAME

    services = yaml.safe_load(
        (COMPONENT_DIR / "services.yaml").read_text(encoding="utf-8")
    )
    assert SYNC_RECORDER_SERVICE_NAME in services
    service = services[SYNC_RECORDER_SERVICE_NAME]
    assert "fields" in service
    fields = service["fields"]
    assert set(fields) == set(SYNC_RECORDER_SCHEMA.schema)
    assert "statistic_id" in fields
    assert fields["statistic_id"].get("required") is True


def test_services_yaml_fields_have_descriptions():
    services = yaml.safe_load(
        (COMPONENT_DIR / "services.yaml").read_text(encoding="utf-8")
    )
    for service in services.values():
        for field_name, field in service["fields"].items():
            assert field.get("description"), f"Missing description for {field_name}"


def test_validation_workflow_exists():
    workflow = REPO_ROOT / ".github" / "workflows" / "validate.yml"
    assert workflow.is_file()
    content = yaml.safe_load(workflow.read_text(encoding="utf-8"))
    jobs = content["jobs"]
    assert "hacs" in jobs
    assert "hassfest" in jobs
    assert "tests" in jobs
