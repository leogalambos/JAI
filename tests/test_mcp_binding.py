# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Verify private fixture registration, integrity and fail-closed attachment."""

from io import BytesIO
from pathlib import Path
import sys
from zipfile import ZipFile

import pytest

from test_mcp_package import ROOT, package, plan, ir, workflow_package
WEB = Path(__file__).resolve().parents[1] / ".ai/setup/web"
sys.path.insert(0, str(WEB))
import mcp_binding


_NOW = 10_000
_CONNECTION = "plugin_asdk_app_" + "1" * 32
_BOUNDARY = "2" * 64


def _write(path, document):
    path.write_bytes(ir.encode(document))
    path.chmod(0o600)
    return ir._sha(path.read_bytes())


@pytest.fixture
def registration(package, tmp_path):
    with ZipFile(BytesIO(package.archive)) as z:
        capability = ir._decode(z.read("skills/jai-b-read/references/capabilities.json"))
    runtime = tmp_path / "runtime.json"
    requirements = capability["external_runtime"]
    runtime_sha = _write(runtime, {
        "source_files": requirements["source_files"], "distributions": requirements["admitted_direct_versions"],
    })
    observed = {
        "schema_version": "jai-chatgpt-mcp-registration/1",
        "host": "chatgpt", "surface": "work", "profile": "B-read",
        "connection_id": _CONNECTION, "acquisition": "chatgpt-registered-mcp-browser-url",
        "observed_at": _NOW, "expires_at": _NOW + 60,
        "deployment_authentication": {
            "schema_version": "jai-web-deployment-authentication/1",
            "mode": "private-tunnel-single-user", "boundary_sha256": _BOUNDARY,
        },
        "plan": None, "workspace_type": "Personal", "host_version": None,
        "artifact_sha256": package.sha256, "source_sha256": capability["source_sha256"],
        "policy_sha256": capability["policy_sha256"], "runtime_sha256": runtime_sha,
        **{f"{name}_sha256": "3" * 64 for name in ("workspace", "owner", "catalogue", "state", "access_evidence")},
    }
    scope = {key: value for key, value in observed.items()
             if key not in {"acquisition", "connection_id", "observed_at", "expires_at", "schema_version"}}
    scope.update(schema_version="jai-chatgpt-mcp-deployment-scope/1", approved_from=_NOW, approved_until=_NOW + 60)
    scope_path = tmp_path / "scope.json"
    return observed, tmp_path / "observation.json", runtime, scope_path, _write(scope_path, scope)


def test_private_mapping_matches_observation_without_changing_original(package, registration, tmp_path):
    observed, path, runtime, scope, scope_sha = registration
    digest = _write(path, observed)
    expected = mcp_binding.prepare(package, path, digest, deployment_scope=scope, scope_sha256=scope_sha,
                                   runtime_manifest=runtime, now=_NOW)
    assert _CONNECTION.encode() not in package.archive
    assert ir._decode(expected["plugin/.app.json"]) == {"apps": {"jai-b-read": {"id": _CONNECTION}}}
    assert ir._decode(expected["plugin/plugin.json"])["extensions"]["com.openai"]["apps"] == "./.app.json"
    assert ir._decode(expected["binding.json"])["qualification"] == "UNQUALIFIED"

    dest = tmp_path / "private"
    mcp_binding.write_private(dest, expected)
    assert (dest / "binding.json").read_bytes() == expected["binding.json"]
    assert (dest / "plugin/.app.json").stat().st_mode & 0o777 == 0o600
    mcp_binding.verify_private(dest, expected)
    with pytest.raises(FileExistsError):
        mcp_binding.write_private(dest, expected)
    with pytest.raises(ValueError, match="observation"):
        mcp_binding.prepare(package, path, "0" * 64, deployment_scope=scope, scope_sha256=scope_sha, runtime_manifest=runtime, now=_NOW)

    private_map = dest / "plugin/.app.json"
    private_map.unlink()
    private_map.symlink_to(path)
    with pytest.raises(OSError):
        mcp_binding.verify_private(dest, expected)


@pytest.mark.parametrize(("field", "replacement", "match"), [
    ("profile", "B0", "registration does not apply to the selected ChatGPT Work product"),
    ("surface", "chat", "registration does not apply to the selected ChatGPT Work product"),
    ("host", "claude", "registration does not apply to the selected ChatGPT Work product"),
    ("connection_id", "tunnel_123", "malformed registration ID"),
    ("artifact_sha256", "0" * 64, "approved deployment scope"),
    ("source_sha256", "0" * 64, "approved deployment scope"),
    ("policy_sha256", "0" * 64, "approved deployment scope"),
    ("runtime_sha256", "0" * 64, "approved deployment scope"),
    ("workspace_sha256", "0" * 64, "approved deployment scope"),
    ("owner_sha256", "0" * 64, "approved deployment scope"),
    ("access_evidence_sha256", "0" * 64, "approved deployment scope"),
    ("catalogue_sha256", "0" * 64, "approved deployment scope"),
    ("state_sha256", "0" * 64, "approved deployment scope"),
    ("expires_at", _NOW + 61, "approved deployment window"),
    ("expires_at", _NOW, "stale"),
    ("expires_at", _NOW + 86401, "window"),
    ("observed_at", _NOW + 1, "window"),
])
def test_binding_rejects_invalid_scope_and_time(package, registration, field, replacement, match):
    observed, path, runtime, scope, scope_sha = registration
    observed[field] = replacement
    with pytest.raises(ValueError, match=match):
        mcp_binding.prepare(package, path, _write(path, observed), deployment_scope=scope, scope_sha256=scope_sha,
                            runtime_manifest=runtime, now=_NOW)


@pytest.mark.parametrize(("mode", "boundary"), [
    ("oauth", _BOUNDARY), ("private-tunnel-single-user", "0" * 64),
])
def test_binding_rejects_wrong_authentication_boundary(package, registration, mode, boundary):
    observed, path, runtime, scope, scope_sha = registration
    observed["deployment_authentication"].update(mode=mode, boundary_sha256=boundary)
    with pytest.raises(ValueError, match="authentication mode|approved deployment scope"):
        mcp_binding.prepare(package, path, _write(path, observed), deployment_scope=scope, scope_sha256=scope_sha,
                            runtime_manifest=runtime, now=_NOW)


def test_binding_rejects_runtime_with_mismatched_component(package, registration):
    observed, path, runtime, scope, scope_sha = registration
    value = ir._decode(runtime.read_bytes())
    value["distributions"]["mcp"] = "0.0.0"
    observed["runtime_sha256"] = _write(runtime, value)
    scope_sha = _write(scope, dict(ir._decode(scope.read_bytes()), runtime_sha256=observed["runtime_sha256"]))
    with pytest.raises(ValueError, match="packaged dependencies"):
        mcp_binding.prepare(package, path, _write(path, observed), deployment_scope=scope, scope_sha256=scope_sha,
                            runtime_manifest=runtime, now=_NOW)


def test_binding_rejects_expired_observation_at_exact_deadline(package, registration):
    observed, path, runtime, scope, scope_sha = registration
    with pytest.raises(ValueError, match="stale"):
        mcp_binding.prepare(package, path, _write(path, observed), deployment_scope=scope,
                            scope_sha256=scope_sha, runtime_manifest=runtime, now=observed["expires_at"])


@pytest.fixture
def workflow_registration(workflow_package, registration, tmp_path):
    legacy, path, runtime, _, _ = registration
    adapter = mcp_binding.ChatGPTWorkflowAdapter
    with ZipFile(BytesIO(workflow_package.archive)) as packed:
        capability = ir._decode(packed.read(adapter.capability_path))
        template = ir._decode(packed.read(adapter.binding_path))
    requirements = capability["external_runtime"]
    runtime_sha = _write(runtime, {
        "source_files": requirements["source_files"], "distributions": requirements["admitted_direct_versions"],
    })
    observed = template["observation"]
    observed.update({key: legacy[key] for key, value in observed.items() if value is None and key in legacy})
    observed.update(
        tunnel_id="fixture-workflow-tunnel", plan="fixture-plan",
        product_sha256="6" * 64, artifact_sha256=workflow_package.sha256,
        source_sha256=capability["source_sha256"], policy_sha256=capability["policy_sha256"],
        runtime_sha256=runtime_sha,
    )
    scope = template["approved_scope"]
    scope.update({key: observed[key] for key, value in scope.items() if value is None and key in observed})
    scope.update(approved_from=_NOW, approved_until=_NOW + 60)
    scope_path = tmp_path / "workflow-scope.json"
    return observed, path, runtime, scope_path, _write(scope_path, scope)


def test_workflow_binding_keeps_observed_connection_private_and_never_grants_admission(
    workflow_package, workflow_registration, tmp_path,
):
    observed, path, runtime, scope, scope_sha = workflow_registration
    files = mcp_binding.prepare(workflow_package, path, _write(path, observed), deployment_scope=scope,
                                scope_sha256=scope_sha, runtime_manifest=runtime, now=_NOW)
    assert _CONNECTION.encode() not in workflow_package.archive
    assert ir._decode(files["plugin/.app.json"]) == {
        "apps": {"jai-persistent-workflow-management": {"id": _CONNECTION}},
    }
    record = ir._decode(files["binding.json"])
    assert record["schema_version"] == "jai-chatgpt-mcp-binding/2"
    assert record["registration"] == observed and record["qualification"] == "UNQUALIFIED"
    dest = tmp_path / "private"
    mcp_binding.write_private(dest, files)
    mcp_binding.verify_private(dest, files)
    raw, registered, capability = mcp_binding.read_workflow_binding(dest / "binding.json", mcp_binding._private_bytes)
    assert raw == files["binding.json"] and registered == observed and capability["connection"] == "unbound"
    (dest / "plugin/.app.json").write_bytes(b"{}")
    with pytest.raises(ValueError) as changed:
        mcp_binding.verify_private(dest, files)
    assert str(changed.value) == "private binding differs from the current verified registration"
    with pytest.raises(ValueError) as rejected:
        mcp_binding.read_workflow_binding(dest / "binding.json", mcp_binding._private_bytes)
    assert str(rejected.value) == "bound plugin member differs from the reviewed binding"
    record["bound_plugin_files"]["plugin/.app.json"] = ir._sha(b"{}")
    _write(dest / "binding.json", record)
    with pytest.raises(ValueError, match="different connection"):
        mcp_binding.read_workflow_binding(dest / "binding.json", mcp_binding._private_bytes)


@pytest.mark.parametrize(("field", "value"), [
    ("product_sha256", "0" * 64),
    ("tunnel_id", "fixture-read-tunnel"),
    ("connection_id", "plugin_asdk_app_" + "0" * 32),
    ("artifact_sha256", "0" * 64),
])
def test_workflow_binding_rejects_drift_from_approved_product_or_connection(
    workflow_package, workflow_registration, field, value,
):
    observed, path, runtime, scope, scope_sha = workflow_registration
    observed[field] = value
    with pytest.raises(ValueError, match="approved deployment scope"):
        mcp_binding.prepare(workflow_package, path, _write(path, observed), deployment_scope=scope,
                            scope_sha256=scope_sha, runtime_manifest=runtime, now=_NOW)


def test_workflow_binding_rejects_read_only_registration(workflow_package, registration):
    observed, path, runtime, scope, scope_sha = registration
    with pytest.raises(ValueError, match="observation fields"):
        mcp_binding.prepare(workflow_package, path, _write(path, observed), deployment_scope=scope,
                            scope_sha256=scope_sha, runtime_manifest=runtime, now=_NOW)


def test_governed_binding_matches_candidate_and_preserves_deployment_gate(registration, tmp_path):
    import mcp_package
    import packaging_archive

    plan, adapter, options = mcp_package.package_plan(ROOT, profile="B1", governed_candidate=True)
    package = packaging_archive.build(plan, adapter, **options)
    observed, path, runtime, scope, _ = registration
    with ZipFile(BytesIO(package.archive)) as packed:
        capability = ir._decode(packed.read(adapter.capability_path))
    requirements = capability["external_runtime"]
    runtime_sha = _write(runtime, {
        "source_files": requirements["source_files"], "distributions": requirements["admitted_direct_versions"],
    })
    observed.update(schema_version="jai-chatgpt-mcp-registration/3", profile="B1", plan="fixture-plan",
                    tunnel_id="fixture-governed-tunnel", product_sha256="6" * 64, artifact_sha256=package.sha256,
                    source_sha256=capability["source_sha256"], policy_sha256=capability["policy_sha256"],
                    runtime_sha256=runtime_sha, binding_contract_sha256=capability["binding_contract_sha256"])
    approved = {key: value for key, value in observed.items() if key not in {"acquisition", "observed_at", "expires_at"}}
    approved.update(schema_version="jai-chatgpt-mcp-deployment-scope/3", approved_from=_NOW, approved_until=_NOW + 60)
    verified_scope = _write(scope, approved)
    files = mcp_binding.prepare(package, path, _write(path, observed), deployment_scope=scope,
                                scope_sha256=verified_scope, runtime_manifest=runtime, now=_NOW)
    destination = tmp_path / "governed"
    mcp_binding.write_private(destination, files)
    raw, registered, _ = mcp_binding.read_workflow_binding(destination / "binding.json", mcp_binding._private_bytes,
                                                          profile="B1")
    assert registered == observed and ir._decode(raw)["qualification"] == "UNQUALIFIED"
    with pytest.raises(ValueError, match="invalid workflow binding"):
        mcp_binding.read_workflow_binding(destination / "binding.json", mcp_binding._private_bytes)
    drift = observed | {"binding_contract_sha256": "0" * 64}
    shifted = approved | {"binding_contract_sha256": "0" * 64}
    with pytest.raises(ValueError, match="binding contract"):
        mcp_binding.prepare(package, path, _write(path, drift), deployment_scope=scope,
                            scope_sha256=_write(scope, shifted), runtime_manifest=runtime, now=_NOW)
