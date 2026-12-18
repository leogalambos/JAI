# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Verify canonical B-read packaging and closed portable contents."""

from dataclasses import replace
from io import BytesIO
import sys
import stat
from zipfile import ZipFile

import pytest
from jsonschema import Draft202012Validator

from test_web_inventory import ROOT, WEB, _clone, ir

sys.path.insert(0, str(ROOT / ".ai/runtime/tools"))

from mcp_b0.registry import tool_matrix
import mcp_package
import packaging_archive as archive


@pytest.fixture(scope="module")
def plan():
    return mcp_package.package_plan(ROOT)


@pytest.fixture(scope="module")
def package(plan):
    files, adapter, options = plan
    return archive.build(files, adapter, **options)


def test_portable_package_projects_only_registered_read_operations(package):
    manifest = ir._decode(package.manifest)
    schema = ir._decode((WEB / "package.schema.json").read_bytes())
    Draft202012Validator(schema).validate(manifest)
    assert manifest["qualification"] == "UNQUALIFIED"
    assert manifest["required_tools"] == manifest["assurance_ceiling"] == sorted(
        name for name, row in tool_matrix()["operations"].items()
        if row["profiles"]["B-read"] == "offline-handler"
    )
    assert len(manifest["required_tools"]) == 7
    assert manifest["assurance"]["effective_capabilities"] == []
    with ZipFile(BytesIO(package.archive)) as packed:
        assert packed.namelist() == [
            "LICENSE", "plugin.json", "skills/jai-b-read/SKILL.md",
            "skills/jai-b-read/references/capabilities.json",
        ]
        for info in packed.infolist():
            assert info.date_time == (1980, 1, 1, 0, 0, 0)
            assert stat.S_ISREG(info.external_attr >> 16)
        provider = ir._decode(packed.read("plugin.json"))
        assert provider["extensions"]["com.openai"]["interface"]["capabilities"] == ["Read"]
        assert "apps" not in provider["extensions"]["com.openai"]
        capabilities = ir._decode(packed.read("skills/jai-b-read/references/capabilities.json"))
        assert capabilities["connection"] == "unbound"
        assert sorted(capabilities["operations"]) == manifest["required_tools"]
        assert set(capabilities["operations"].values()) == {"artifact:read", "catalog:read", "engagement:read"}


def test_package_rebuild_in_relocated_source_ignores_private_inputs(tmp_path, monkeypatch):
    first = _clone(ROOT, tmp_path / "build-a")
    second = _clone(ROOT, tmp_path / "build-b")
    markers = {
        "operator.json": "plugin_asdk_app_" + "1" * 32,
        "adapter-key.pem": "-----BEGIN PRIVATE KEY-----\nSYNTHETIC_TEST_KEY",
        "tunnel-config.json": "tunnel_SYNTHETIC_TEST_SECRET",
        "private-state.db": "SYNTHETIC_OWNER_PRIVATE_STATE",
        "workspace.json": "SYNTHETIC_OWNER_WORKSPACE",
    }
    home = tmp_path / "operator"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))
    for name, value in markers.items():
        (home / name).write_text(value, encoding="utf-8")
        (second / name).write_text(value, encoding="utf-8")

    def build(root):
        files, adapter, options = mcp_package.package_plan(root)
        return archive.build(files, adapter, **options)

    original = build(first)
    assert original == build(second)
    for value in markers.values():
        assert all(value.encode() not in raw for raw in (original.archive, original.manifest, original.envelope))

    with (second / ".ai/setup/web/mcp_b0/registry.py").open("ab") as registry:
        registry.write(b"\n# Source mismatch.\n")
    with pytest.raises(ValueError, match="running package tool"):
        build(second)


@pytest.mark.parametrize("tools", [(), ("jai_create_engagement",), ("jai_route", "jai_capabilities"), ("jai_get_dossier",)])
def test_archive_rejects_bad_tool_plan(plan, tools):
    files, adapter, options = plan
    with pytest.raises(archive.PackagingError, match="exact read tool list"):
        archive.build(replace(files, required_tools=tools), adapter, **options)


def test_cli_build_and_verify_reject_modified_distribution(tmp_path, capsys):
    target = tmp_path / "distribution"
    cmd = ["--root", str(ROOT)]
    assert mcp_package.main([*cmd, "build", "--distribution", str(target)]) == 0
    digest = capsys.readouterr().out.strip()
    assert mcp_package.main([*cmd, "verify", "--distribution", str(target)]) == 0
    assert capsys.readouterr().out.strip() == digest
    artifact, = target.glob("*.zip")
    sbom = ir._decode((target / "sbom.cdx.json").read_bytes())
    assert sbom["metadata"]["component"]["hashes"][0]["content"] == digest
    assert all(item["properties"] == [{"name": "jai:distribution", "value": "external"}]
               for item in sbom["components"])
    checksums = {name: sha for sha, name in
                 (line.split("  ") for line in (target / "SHA256SUMS").read_text().splitlines())}
    assert checksums == {name: ir._sha((target / name).read_bytes())
                         for name in (artifact.name, "manifest.json", "envelope.json", "sbom.cdx.json")}
    original = artifact.read_bytes()
    with ZipFile(artifact, "a") as z:
        z.writestr(".app.json", b'{"test":"owner binding must remain private"}')
    assert mcp_package.main([*cmd, "verify", "--distribution", str(target)]) == 1
    artifact.write_bytes(original)
    (target / "manifest.json").write_bytes(b"{}")
    assert mcp_package.main([*cmd, "verify", "--distribution", str(target)]) == 1


@pytest.mark.parametrize("changes", [
    {"connection_id": "plugin_asdk_app_" + "1" * 32},
    {"operations": {"jai_create_engagement": "engagement:write"}},
])
def test_adapter_rejects_modified_capability_document(plan, changes):
    files, adapter, options = plan
    member = next(file for file in files.files if file.path == adapter.capability_path)
    content = ir.encode(dict(ir._decode(member.content), **changes))
    altered = replace(member, content=content, sha256=ir._sha(content))
    changed = replace(files, files=tuple(altered if file is member else file for file in files.files))
    with pytest.raises(archive.PackagingError, match="invalid B-read capability"):
        archive.build(changed, adapter, **options)


@pytest.fixture(scope="module")
def workflow_package():
    files, adapter, options = mcp_package.package_plan(ROOT, profile="B0")
    return archive.build(files, adapter, **options)


def test_workflow_package_is_unbound_and_projects_only_the_listener(workflow_package):
    from workflow_listener import _OPERATIONS

    manifest = ir._decode(workflow_package.manifest)
    Draft202012Validator(ir._decode((WEB / "package.schema.json").read_bytes())).validate(manifest)
    names = _OPERATIONS | {"jai_submit_receipt"}
    assert manifest["required_tools"] == manifest["assurance_ceiling"] == sorted(names)
    assert manifest["assurance"]["effective_capabilities"] == []
    assert {"formal-acceptance", "release", "governed-worker-capture"} <= set(manifest["unavailable_features"])
    with ZipFile(BytesIO(workflow_package.archive)) as packed:
        assert packed.namelist() == [
            "LICENSE", "plugin.json", "skills/jai-persistent-workflow-management/SKILL.md",
            "skills/jai-persistent-workflow-management/references/capabilities.json",
            "skills/jai-persistent-workflow-management/references/connection-binding.json",
        ]
        provider = ir._decode(packed.read("plugin.json"))
        assert provider["name"] == "jai-persistent-workflow-management"
        assert provider["extensions"]["com.openai"]["interface"]["capabilities"] == ["Read", "Write"]
        assert "apps" not in provider["extensions"]["com.openai"]
        capabilities = ir._decode(packed.read(mcp_package.chatgpt.ChatGPTWorkflowAdapter.capability_path))
        assert capabilities["connection"] == "unbound"
        assert capabilities["external_runtime"]["entry_point"] == "workflow_listener"
        assert capabilities["authority"]["purpose"] == "delivery-change"
        assert capabilities["integration"]["deployment_admission"] == "required"
        registered = tool_matrix()["operations"]
        assert capabilities["tools"] == {name: registered[name]["tool"] for name in names}


def test_workflow_package_reproducibility_and_exact_sidecars(tmp_path):
    clone = _clone(ROOT, tmp_path / "source")
    (clone / "private-account.json").write_text("SYNTHETIC_PRIVATE_INPUT_MUST_STAY_LOCAL", encoding="utf-8")
    cmd = ["--root", str(clone), "--product", "persistent-workflow-management"]
    first, second = tmp_path / "distribution", tmp_path / "rebuild"
    for location in (first, second):
        assert mcp_package.main([*cmd, "build", "--distribution", str(location)]) == 0
        assert mcp_package.main([*cmd, "verify", "--distribution", str(location)]) == 0
    files = {path.name: path.read_bytes() for path in first.iterdir()}
    assert files == {path.name: path.read_bytes() for path in second.iterdir()}
    assert all(b"SYNTHETIC_PRIVATE_INPUT_MUST_STAY_LOCAL" not in raw for raw in files.values())
    artifact = next(name for name in files if name.endswith(".zip"))
    assert artifact == "jai-persistent-workflow-management-" + (ROOT / "VERSION").read_text().strip() + ".zip"
    sbom = ir._decode(files["sbom.cdx.json"])
    assert sbom["metadata"]["component"]["hashes"][0]["content"] == ir._sha(files[artifact])
    assert any(item["bom-ref"] == "jai-workflow-listener" for item in sbom["components"])
    (first / "sbom.cdx.json").write_bytes(b"{}")
    assert mcp_package.main([*cmd, "verify", "--distribution", str(first)]) == 1


def test_governed_preview_carries_exact_source_without_production_operations(tmp_path):
    target = tmp_path / "governed-preview"
    args = ["--root", str(ROOT), "--product", "governed-workflow-execution-preview"]
    assert mcp_package.main([*args, "build", "--distribution", str(target)]) == 0
    assert mcp_package.main([*args, "verify", "--distribution", str(target)]) == 0
    manifest = ir._decode((target / "manifest.json").read_bytes())
    Draft202012Validator(ir._decode((WEB / "package.schema.json").read_bytes())).validate(manifest)
    assert (manifest["profile"], manifest["status"], manifest["qualification"]) == ("B1", "PREVIEW", "UNQUALIFIED")
    assert manifest["assurance_ceiling"] == manifest["required_tools"] == []
    assert manifest["assurance"]["effective_capabilities"] == []
    artifact, = target.glob("*.zip")
    assert artifact.name == "jai-governed-workflow-execution-preview-26.12.4.zip"
    with ZipFile(artifact) as packed:
        provider = ir._decode(packed.read("plugin.json"))
        assert provider["extensions"]["com.openai"]["interface"]["capabilities"] == []
        assert "apps" not in provider["extensions"]["com.openai"]
        assert ".app.json" not in packed.namelist()
        capabilities = ir._decode(packed.read(mcp_package.chatgpt.ChatGPTGovernedPreviewAdapter.capability_path))
        assert capabilities["operations"] == {}
        assert capabilities["connection"] == "unbound"
        assert capabilities["source_release"] == (ROOT / "VERSION").read_text().strip()
        for module in ("native_jobs", "native_execution"):
            source = f".ai/setup/web/carrier/{module}.py"
            assert packed.read(f"source/setup/web/carrier/{module}.py") == (ROOT / source).read_bytes()
            assert capabilities["source_files"][source] == ir._sha((ROOT / source).read_bytes())
        native = ".ai/runtime/tools/governed_codex_carrier.py"
        assert packed.read("source/runtime/tools/governed_codex_carrier.py") == (ROOT / native).read_bytes()

    plan, adapter, options = mcp_package.package_plan(ROOT, profile="B1")
    with pytest.raises(archive.PackagingError, match="requires canonical inventory and no runtime tools"):
        archive.build(replace(plan, required_tools=("jai_dispatch",)), adapter, **options)


@pytest.mark.parametrize("action", ["bind", "verify-binding"])
def test_governed_preview_cannot_bind(tmp_path, action):
    with pytest.raises(SystemExit) as result:
        mcp_package.main(["--root", str(ROOT), "--product", "governed-workflow-execution-preview",
                          action, "--distribution", str(tmp_path / "not-read"),
                          "--private-output", str(tmp_path / "not-created"),
                          "--observation", str(tmp_path / "observation"), "--observation-sha256", "0" * 64,
                          "--deployment-scope", str(tmp_path / "scope"), "--deployment-scope-sha256", "0" * 64,
                          "--runtime-manifest", str(tmp_path / "runtime")])
    assert result.value.code == 2
    assert list(tmp_path.iterdir()) == []


def test_governed_candidate_is_unbound_and_pins_exact_local_tool_and_binding_contracts():
    from mcp_b0.registry import governed_tool_contracts

    plan, adapter, options = mcp_package.package_plan(ROOT, profile="B1", governed_candidate=True)
    package = archive.build(plan, adapter, **options)
    assert package == archive.build(plan, adapter, **options)
    manifest = ir._decode(package.manifest)
    assert manifest["status"] == "PRODUCTION_CANDIDATE"
    assert manifest["release"] == "26.12.4"
    assert manifest["qualification"] == "UNQUALIFIED" and manifest["assurance"]["effective_capabilities"] == []
    with ZipFile(BytesIO(package.archive)) as packed:
        assert ".app.json" not in packed.namelist()
        capabilities = ir._decode(packed.read(adapter.capability_path))
        template = ir._decode(packed.read(adapter.binding_path))
        assert capabilities["tools"] == governed_tool_contracts()
        assert template["tool_schema_sha256"] == ir._sha(ir.encode(capabilities["tools"]))
        assert capabilities["connection"] == "unbound"
        assert not any(key in template for key in ("connection_id", "tunnel_id", "workspace"))
    dispatch = capabilities["tools"]["jai_dispatch"]["inputSchema"]
    validator = Draft202012Validator(dispatch)
    request = {"api_version": "jai-web-mcp/1", "engagement_id": "1" * 32,
               "payload": {"job_id": "2" * 32, "revision": "0" * 64}}
    assert validator.is_valid(request)
    assert not validator.is_valid(request | {"payload": request["payload"] | {"launch": {}}})
