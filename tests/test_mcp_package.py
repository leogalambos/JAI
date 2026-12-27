# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Verify canonical B-read packaging and closed portable contents."""

from dataclasses import replace
from io import BytesIO
from pathlib import Path
import os
import subprocess
import sys
import stat
from zipfile import ZipFile

import pytest
from jsonschema import Draft202012Validator

from test_web_inventory import ROOT, _clone, ir

WEB = Path(__file__).resolve().parents[1] / ".ai/setup/web"
sys.path.insert(0, str(ROOT / ".ai/runtime/tools"))
sys.path.insert(0, str(WEB))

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
        assert capabilities["external_runtime"]["source_files"][".ai/setup/web/mcp_b0/sdk.py"] == ir._sha(
            (WEB / "mcp_b0/sdk.py").read_bytes())


@pytest.mark.parametrize(("profile", "surface", "path"), [
    ("B-read", "claude-web", "/jai/read/mcp"),
    ("B0", "claude-desktop", "/jai/workflows/mcp"),
])
def test_prepare_runtime_projects_registered_tools_and_private_operator_template(tmp_path, profile, surface, path):
    from routing.route import Catalogue

    output = tmp_path / "remote-runtime"
    digest = mcp_package.prepare_runtime(ROOT, output, provider="anthropic", surface=surface, profile=profile)
    raw = (output / "connection.json").read_bytes()
    descriptor = ir._decode(raw)
    expected = tool_matrix()["operations"]
    plan, adapter, options = mcp_package.package_plan(ROOT, profile=profile)
    assert adapter.required_tools == plan.required_tools
    assert options["profile"] == profile
    assert digest == ir._sha(raw)
    assert descriptor["qualification"] == "UNQUALIFIED" and descriptor["connection"] == "unbound"
    assert descriptor["execution_carrier"] is None
    assert set(descriptor["operations"]) == set(descriptor["tools"]) == set(plan.required_tools)
    assert descriptor["tools"] == {name: expected[name]["tool"] for name in plan.required_tools}
    assert descriptor["operations"] == {name: expected[name]["scope"] for name in plan.required_tools}
    assert output.stat().st_mode & 0o777 == 0o700
    assert (output / "state").stat().st_mode & 0o777 == 0o700
    assert not list((output / "state").iterdir())
    assert (output / "listener.template.json").stat().st_mode & 0o777 == 0o600
    assert (output / "ir/canonical-ir.json").stat().st_mode & 0o777 == 0o600
    assert (output / "ir/ir-manifest.json").stat().st_mode & 0o777 == 0o600
    config = ir._decode((output / "listener.template.json").read_bytes())
    assert config["deployment"]["resource"] == "https://mcp.example.invalid" + path
    assert config["enrollment"] == {"subject": None, "client_id": None, "tenant": None}
    assert config["scope"]["fixture"] is None and config["product_receipt"] is None
    scope = descriptor["scope"]
    catalogue = Catalogue(output / "catalogue", scope["artifact"])
    snapshot = ir.load((output / "ir/canonical-ir.json").read_bytes(),
                       (output / "ir/ir-manifest.json").read_bytes())
    assert scope["source"] == snapshot["package"]["source_sha256"]
    assert catalogue.manifest["policy_sha256"] == scope["policy"]
    assert set(catalogue.index["commands"]) == {surface}
    assert set(output.iterdir()) == {output / name for name in
                                    ("ir", "catalogue", "state", "connection.json", "listener.template.json")}
    with pytest.raises(FileExistsError):
        mcp_package.prepare_runtime(ROOT, output, provider="anthropic", surface=surface, profile=profile)
    assert (output / "connection.json").read_bytes() == raw


@pytest.mark.parametrize(("provider", "surface", "profile"), [
    ("anthropic", "claude-web", "C"),
    ("unknown", "claude-web", "B-read"),
    ("anthropic", "work", "B-read"),
])
def test_prepare_runtime_rejects_undeclared_targets_before_creating_output(tmp_path, provider, surface, profile):
    output = tmp_path / "remote-runtime"
    with pytest.raises(ValueError, match="unsupported"):
        mcp_package.prepare_runtime(ROOT, output, provider=provider, surface=surface, profile=profile)
    assert not output.exists()


def test_prepare_runtime_governed_connector_requires_separate_execution_configuration(tmp_path):
    """The governed remote plan has only enrolled jobs, with no configured carrier or approval."""
    output = tmp_path / "governed-runtime"
    result = mcp_package.prepare_runtime(ROOT, output, provider="anthropic", surface="claude-web", profile="B1")
    raw = (output / "connection.json").read_bytes()
    descriptor = ir._decode(raw)
    config = ir._decode((output / "listener.template.json").read_bytes())
    from mcp_b0.registry import governed_tool_contracts
    assert result == ir._sha(raw)
    assert descriptor["tools"] == governed_tool_contracts()
    assert descriptor["qualification"] == "UNQUALIFIED"
    assert descriptor["execution_carrier"] is None
    assert config["schema_version"] == "jai-web-governed-remote/1"
    assert config["deployment"]["resource"].endswith("/jai/governed/mcp")
    assert config["carrier"] is config["qualification"] is config["product_receipt"] is None
    assert set(descriptor["native_lifecycle_enrollment_required_for"]) == set(descriptor["tools"])
    assert not list((output / "state").iterdir())


@pytest.mark.parametrize("source_path", [
    ".ai/setup/web/adapters/anthropic.py",
    ".ai/runtime/tools/role_context_contract.py",
    ".ai/setup/web/distribution_naming.py",
])
def test_prepare_runtime_rejects_mismatched_projection_source(tmp_path, source_path):
    root = _clone(ROOT, tmp_path / "source")
    module = root / source_path
    module.write_bytes(module.read_bytes() + b"\n# Unexpected projection source change.\n")
    output = tmp_path / "runtime"
    with pytest.raises(ValueError, match="running remote preparation tool"):
        mcp_package.prepare_runtime(root, output, provider="anthropic", surface="claude-web")
    assert not output.exists()


def test_prepare_runtime_rejects_private_state_under_public_source(tmp_path):
    root = tmp_path / "source"
    root.mkdir()
    output = root / "runtime"
    with pytest.raises(ValueError, match="outside the source tree"):
        mcp_package.prepare_runtime(root, output, provider="anthropic", surface="claude-web")
    assert not output.exists()


def test_prepare_runtime_cli_rebuilds_descriptor_from_universal_release_sources(tmp_path, capsys):
    from adapters.remote import REMOTE_ADAPTER_SOURCES
    from release_bundle import files

    declared_sources = {ROOT / path for path in mcp_package._REMOTE_MODULES}
    declared_sources.update(WEB / path for path in (*REMOTE_ADAPTER_SOURCES, "routing/compiler.py"))
    assert declared_sources <= set(files(ROOT))
    first, second = tmp_path / "first", tmp_path / "second"
    args = ["--root", str(ROOT), "prepare-runtime", "--provider", "anthropic", "--surface", "claude-code"]
    assert mcp_package.main([*args, "--output", str(first)]) == 0
    environment = dict(os.environ)
    environment.pop("PYTHONPATH", None)
    result = subprocess.run([sys.executable, "-B", str(WEB / "mcp_package.py"),
                             *args, "--output", str(second)], cwd=tmp_path, env=environment,
                            capture_output=True, text=True, timeout=120)
    assert result.returncode == 0, result.stderr
    assert (first / "connection.json").read_bytes() == (second / "connection.json").read_bytes()
    assert (first / "catalogue/manifest.json").read_bytes() == (second / "catalogue/manifest.json").read_bytes()
    assert capsys.readouterr().out.strip() == result.stdout.strip() == ir._sha((first / "connection.json").read_bytes())


@pytest.mark.parametrize("profile,name,count", [
    ("B-read", "jai-read-only", 7),
    ("B0", "jai-persistent-workflow-management", 11),
])
def test_prepare_local_projects_canonical_tools_and_unbound_client_config(tmp_path, profile, name, count):
    from routing.route import Catalogue

    existing = tmp_path / "claude_desktop_config.json"
    existing.write_text('{"mcpServers":{"other":{"command":"example"}}}')
    before = existing.read_bytes()
    output = tmp_path / "local runtime"
    digest = mcp_package.prepare_local(ROOT, output, profile=profile)
    raw = (output / "connection.json").read_bytes()
    descriptor = ir._decode(raw)
    expected = tool_matrix()["operations"]
    assert digest == ir._sha(raw)
    assert descriptor["qualification"] == "UNQUALIFIED" and descriptor["connection"] == "unbound"
    assert descriptor["client"]["transport"] == "stdio" and descriptor["execution_carrier"] is None
    assert len(descriptor["operations"]) == count
    assert descriptor["tools"] == {name: expected[name]["tool"] for name in descriptor["operations"]}
    assert set(descriptor["operations"]) == set(mcp_package.package_plan(ROOT, profile=profile)[0].required_tools)
    template = ir._decode((output / "listener.template.json").read_bytes())
    assert template["schema_version"] == "jai-web-mcp-local/1"
    assert template["scope"]["host"] == "local-mcp" and template["scope"]["surface"] == "stdio"
    assert not {"deployment", "secret_until", "tls_certificate", "tls_key", "idp_ca"} & template.keys()
    assert template["enrollment"] == {"subject": None, "client_id": None, "tenant": None}
    assert template["native"] is None and template["product_receipt"] is None
    assert set(Catalogue(output / "catalogue", descriptor["scope"]["artifact"]).index["commands"]) == {"stdio"}
    assert ir._decode((output / "client-config.json").read_bytes()) == {"mcpServers": {name: {
        "command": sys.executable, "args": ["-I", "-B", str(WEB / "local_mcp.py"),
                                            "--config", str(output / "listener.json")],
    }}}
    assert output.stat().st_mode & 0o777 == 0o700
    assert (output / "client-config.json").stat().st_mode & 0o777 == 0o600
    assert (output / "listener.template.json").stat().st_mode & 0o777 == 0o600
    assert not list((output / "state").iterdir()) and not (output / "listener.json").exists()
    assert existing.read_bytes() == before
    with pytest.raises(FileExistsError):
        mcp_package.prepare_local(ROOT, output, profile=profile)
    assert (output / "connection.json").read_bytes() == raw


@pytest.mark.parametrize("profile,python", [("B1", None), ("B-read", "python"), ("B-read", "/missing/python")])
def test_prepare_local_refuses_unsupported_profile_or_interpreter(tmp_path, profile, python):
    output = tmp_path / "local-runtime"
    with pytest.raises(ValueError):
        mcp_package.prepare_local(ROOT, output, profile=profile, python=python)
    assert not output.exists()


def test_prepare_local_cli_from_outside_checkout_without_pythonpath(tmp_path):
    from release_bundle import files

    assert WEB / "local_mcp.py" in set(files(ROOT))
    environment = dict(os.environ)
    environment.pop("PYTHONPATH", None)
    output = tmp_path / "local-runtime"
    result = subprocess.run([sys.executable, "-B", str(WEB / "mcp_package.py"), "--root", str(ROOT),
                             "prepare-local", "--output", str(output), "--python", sys.executable],
                            cwd=tmp_path, env=environment, capture_output=True, text=True, timeout=120)
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == ir._sha((output / "connection.json").read_bytes())


def test_prepare_local_rejects_mismatched_bootstrap_source(tmp_path):
    root = _clone(ROOT, tmp_path / "source")
    bootstrap = root / ".ai/setup/web/local_mcp.py"
    bootstrap.write_bytes(bootstrap.read_bytes() + b"\n# Unexpected bootstrap change.\n")
    output = tmp_path / "local-runtime"
    with pytest.raises(ValueError, match="running local preparation tool"):
        mcp_package.prepare_local(root, output)
    assert not output.exists()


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
    assert artifact.name == f"jai-read-only-mcp-{(ROOT / 'VERSION').read_text().strip()}-chatgpt.zip"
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


def test_verify_reads_exact_historical_archive_name_without_rewriting(plan, tmp_path):
    """The shared verify/bind reader accepts legacy pins and rejects mixed aliases."""
    files, adapter, options = plan
    result = archive.build(files, adapter, **options)
    historical = tmp_path / mcp_package._filename(adapter, legacy=True)
    current = tmp_path / mcp_package._filename(adapter)
    historical.write_bytes(result.archive)
    for name, raw in mcp_package._sidecars(result, adapter, legacy=True).items():
        (tmp_path / name).write_bytes(raw)
    before = {path.name: path.read_bytes() for path in tmp_path.iterdir()}
    assert mcp_package._verify(tmp_path, files, adapter, options) == result
    assert {path.name: path.read_bytes() for path in tmp_path.iterdir()} == before
    current.write_bytes(result.archive)
    with pytest.raises(ValueError, match="expected one platform-specific distribution"):
        mcp_package._verify(tmp_path, files, adapter, options)
    historical.unlink()
    with pytest.raises(ValueError, match="sidecar differs"):
        mcp_package._verify(tmp_path, files, adapter, options)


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
        assert capabilities["external_runtime"]["source_files"][".ai/setup/web/mcp_b0/sdk.py"] == ir._sha(
            (WEB / "mcp_b0/sdk.py").read_bytes())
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
    assert artifact == "jai-persistent-workflow-management-" + (ROOT / "VERSION").read_text().strip() + "-chatgpt.zip"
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
    assert artifact.name == "jai-governed-workflow-execution-26.12.4-preview-chatgpt.zip"
    with ZipFile(artifact) as packed:
        provider = ir._decode(packed.read("plugin.json"))
        assert provider["extensions"]["com.openai"]["interface"]["capabilities"] == []
        assert "apps" not in provider["extensions"]["com.openai"]
        assert ".app.json" not in packed.namelist()
        capabilities = ir._decode(packed.read(mcp_package.chatgpt.ChatGPTGovernedPreviewAdapter.capability_path))
        assert capabilities["operations"] == {}
        assert capabilities["connection"] == "unbound"
        assert capabilities["source_release"] == (ROOT / "VERSION").read_text().strip()
        for module in ("native_jobs", "native_execution", "native_base", "registry"):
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


def test_governed_preview_cannot_prepare_remote_runtime(tmp_path):
    """The historical inspection preview cannot create an active connection plan."""
    with pytest.raises(SystemExit) as result:
        mcp_package.main(["--root", str(ROOT), "--product", "governed-workflow-execution-preview",
                          "prepare-runtime", "--provider", "anthropic", "--surface", "claude-web",
                          "--output", str(tmp_path / "not-created")])
    assert result.value.code == 2
    assert not list(tmp_path.iterdir())


def test_governed_candidate_is_unbound_and_pins_exact_local_tool_and_binding_contracts():
    from mcp_b0.registry import governed_tool_contracts

    plan, adapter, options = mcp_package.package_plan(ROOT, profile="B1", governed_candidate=True)
    package = archive.build(plan, adapter, **options)
    assert mcp_package._filename(adapter) == "jai-governed-workflow-execution-" + (ROOT / "VERSION").read_text().strip() + "-chatgpt.zip"
    assert package == archive.build(plan, adapter, **options)
    manifest = ir._decode(package.manifest)
    assert manifest["status"] == "PRODUCTION_CANDIDATE"
    assert manifest["release"] == (ROOT / "VERSION").read_text().strip()
    assert manifest["qualification"] == "UNQUALIFIED" and manifest["assurance"]["effective_capabilities"] == []
    with ZipFile(BytesIO(package.archive)) as packed:
        assert ".app.json" not in packed.namelist()
        capabilities = ir._decode(packed.read(adapter.capability_path))
        template = ir._decode(packed.read(adapter.binding_path))
        assert capabilities["release"] == capabilities["source_release"] == manifest["release"]
        assert capabilities["external_runtime"]["source_files"][".ai/setup/web/mcp_b0/sdk.py"] == ir._sha(
            (WEB / "mcp_b0/sdk.py").read_bytes())
        for path in (".ai/setup/web/carrier/claude.py", ".ai/runtime/tools/governed_claude_transport.py",
                     ".ai/runtime/tools/governed_claude_mcp_bridge.py"):
            assert capabilities["external_runtime"]["source_files"][path] == ir._sha((ROOT / path).read_bytes())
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
