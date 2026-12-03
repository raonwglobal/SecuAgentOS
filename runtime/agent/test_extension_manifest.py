import pytest
from runtime.agent.extension_manifest import validate_manifest

def valid_manifest():
    return {
        "schema_version": 1,
        "package_id": "org.example.detector",
        "version": "1.2.3",
        "publisher": "Example Security",
        "kind": "detector",
        "target": {"architecture": ["x86_64"], "runtime": "wasm"},
        "capabilities": ["host.read"],
        "resource_limits": {"cpu_millicores": 500, "memory_mib": 256, "processes": 8},
    }

def test_valid_manifest_passes_schema_validation():
    validate_manifest(valid_manifest())

@pytest.mark.parametrize("field", ["package_id", "version", "publisher", "kind", "target", "capabilities", "resource_limits"])
def test_required_manifest_field_missing_rejected(field):
    data = valid_manifest()
    del data[field]
    with pytest.raises(ValueError, match="manifest_invalid"):
        validate_manifest(data)

def test_unknown_manifest_field_rejected():
    data = valid_manifest()
    data["unexpected"] = True
    with pytest.raises(ValueError, match="manifest_invalid"):
        validate_manifest(data)

def test_bad_architecture_and_runtime_rejected():
    data = valid_manifest()
    data["target"] = {"architecture": ["armv7"], "runtime": "unsafe"}
    with pytest.raises(ValueError, match="manifest_invalid"):
        validate_manifest(data)

def test_duplicate_capabilities_rejected():
    data = valid_manifest()
    data["capabilities"] = ["host.read", "host.read"]
    with pytest.raises(ValueError, match="manifest_invalid"):
        validate_manifest(data)

def test_invalid_resource_limits_rejected():
    data = valid_manifest()
    data["resource_limits"]["memory_mib"] = 0
    with pytest.raises(ValueError, match="manifest_invalid"):
        validate_manifest(data)
