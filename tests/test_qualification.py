# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Test qualification selection, execution accounting and refusal boundaries."""
import json
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace

import pytest

from scripts import qualification


def _sample():
    nodes = [(node, []) for node in sorted(qualification.SOCKET_CASES | qualification.SIX_LAYER)]
    nodes.extend([("tests/test_web_authentication.py::test_delivery[one]", ["idp"]),
                  ("tests/test_web_authentication.py::test_delivery[two]", ["idp"]),
                  ("tests/test_web_authentication.py::test_configuration", [])])
    modules = {node.split("::")[0]: {"category": "integration"} for node, _ in nodes}
    return nodes, {"modules": modules}


def test_partition_preserves_each_native_and_network_parameter():
    """Require the complete collection, with local-only prerequisites isolated."""
    nodes, catalog = _sample()
    plan = qualification.partition(nodes, catalog)
    assert set(plan["offline"]) == qualification.SIX_LAYER | {"tests/test_web_authentication.py::test_configuration"}
    assert set(plan["loopback"]) == qualification.SOCKET_CASES | {
        "tests/test_web_authentication.py::test_delivery[one]", "tests/test_web_authentication.py::test_delivery[two]"}
    assert qualification.reconcile(plan, plan["offline"], plan["loopback"]) == len(nodes)


@pytest.mark.parametrize("defect", ["duplicate", "unknown", "missing", "fixture", "native", "module"])
def test_partition_rejects_unclassified_or_incomplete_collection(defect):
    """Reject missing cases, ownership ambiguity and undeclared prerequisites."""
    nodes, catalog = _sample()
    if defect == "duplicate":
        nodes.append(nodes[0])
    elif defect == "unknown":
        nodes.append(("tests/test_unknown.py::test_missing", []))
    elif defect == "missing":
        nodes = [(node, fixtures) for node, fixtures in nodes if node not in qualification.SOCKET_CASES]
    elif defect == "fixture":
        nodes[-1] = (nodes[-1][0], ["network"])
    elif defect == "native":
        nodes = [(node, fixtures) for node, fixtures in nodes if not node.endswith("[claude]")]
    else:
        catalog["modules"]["tests/test_missing.py"] = {"category": "unit"}
    with pytest.raises(ValueError):
        qualification.partition(nodes, catalog)


@pytest.mark.parametrize("fixture", ["probe", "inspector", "http_server", "loopback_client", "tls_listener",
                                    "tunnel_certificates"])
def test_partition_rejects_unreviewed_transport_binding(fixture):
    """Known fixture names do not authorize an arbitrary module or transport."""
    nodes, catalog = _sample()
    nodes[-1] = (nodes[-1][0], [fixture])
    with pytest.raises(ValueError, match="Unclassified"):
        qualification.partition(nodes, catalog)


@pytest.mark.parametrize("module", ["tests/test_read_probe.py", "tests/test_workflow_listener.py",
                                    "tests/test_listener_storage.py"])
def test_certificate_material_does_not_itself_enable_network(module):
    """Only the actual listener fixture changes the execution environment."""
    nodes, catalog = _sample()
    catalog["modules"][module] = {"category": "integration"}
    local = module + "::test_certificates"
    network = module + "::test_listener"
    nodes.append((local, ["tunnel_certificates"]))
    if module == "tests/test_listener_storage.py":
        assert local in qualification.partition(nodes, catalog)["offline"]
        nodes.append((network, ["tunnel_probe"]))
        with pytest.raises(ValueError, match="Unclassified network fixture"):
            qualification.partition(nodes, catalog)
        return
    nodes.append((network, ["tunnel_certificates", "tunnel_probe"]))
    groups = qualification.partition(nodes, catalog)
    assert local in groups["offline"] and network in groups["loopback"]


def test_partition_rejects_direct_unclassified_socket_call(tmp_path, monkeypatch):
    """Inspect actual declarations without running a socket or interpreting example strings."""
    monkeypatch.setattr(qualification, "ROOT", tmp_path)
    sample = tmp_path / "test_new.py"
    sample.write_text('def test_new():\n    assert "socket.socket()" in message\n')
    plan = {"offline": ["test_new.py::test_new"], "loopback": []}
    qualification._check_transport_sources(plan)
    sample.write_text("def test_new():\n    socket.socket()\n")
    with pytest.raises(ValueError, match="Unclassified transport call"):
        qualification._check_transport_sources(plan)


@pytest.mark.parametrize(("source", "node"), [
    ("class TestClient:\n    def test_read(self):\n        socket.socket()\n", "TestClient::test_read"),
    ("import httpx\ndef test_read():\n    httpx.get(url)\n", "test_read"),
    ("import httpx as client\ndef test_read():\n    client.Client()\n", "test_read"),
    ("from httpx import AsyncClient as Client\nasync def test_read():\n    Client()\n", "test_read"),
    ("import httpx2\ndef test_read():\n    httpx2.AsyncClient()\n", "test_read"),
])
def test_unclassified_methods_and_http_clients_fail_closed(tmp_path, monkeypatch, source, node):
    """Only an already reviewed loopback identity can contain a direct transport operation."""
    monkeypatch.setattr(qualification, "ROOT", tmp_path)
    sample = tmp_path / "test_new.py"
    sample.write_text(source)
    case = "test_new.py::" + node
    with pytest.raises(ValueError, match="Unclassified transport call"):
        qualification._check_transport_sources({"offline": [case], "loopback": []})
    qualification._check_transport_sources({"offline": [], "loopback": [case]})


def test_explicit_in_memory_transport_stays_offline(tmp_path, monkeypatch):
    """A local mock transport and response objects need no network capability."""
    monkeypatch.setattr(qualification, "ROOT", tmp_path)
    sample = tmp_path / "test_new.py"
    sample.write_text(
        "import httpx2\ndef test_read():\n    httpx2.Response(200)\n"
        "    httpx2.AsyncClient(transport=httpx2.MockTransport(handler))\n")
    plan = {"offline": ["test_new.py::test_read"], "loopback": []}
    qualification._check_transport_sources(plan)
    sample.write_text(sample.read_text().replace("transport=httpx2.MockTransport(handler)", ""))
    with pytest.raises(ValueError, match="Unclassified transport call"):
        qualification._check_transport_sources(plan)


@pytest.mark.parametrize("defect", ["loss", "overlap", "duplicate", "extra", "empty", "wrong-phase"])
def test_reconciliation_requires_exact_execution(defect):
    """Preserve identity even when totals alone would appear plausible."""
    plan = {"offline": ["a", "b"], "loopback": ["c"]}
    offline, loopback = ["a", "b"], ["c"]
    if defect == "loss":
        offline.pop()
    elif defect == "overlap":
        plan["loopback"] = loopback = ["b"]
    elif defect == "duplicate":
        offline.append("b")
    elif defect == "extra":
        loopback.append("d")
    elif defect == "empty":
        loopback.clear()
    else:
        offline, loopback = loopback, offline
    with pytest.raises(ValueError):
        qualification.reconcile(plan, offline, loopback)


def test_plugin_options_require_plan_and_phase():
    """Parse real argument definitions and reject an unclassified phase."""
    import argparse
    parser = argparse.ArgumentParser()
    parser.addoption = parser.add_argument
    qualification.pytest_addoption(parser)
    args = parser.parse_args(["--qualification-plan", "plan.json", "--qualification-phase", "collect"])
    assert args.qualification_plan == Path("plan.json")
    with pytest.raises(SystemExit):
        parser.parse_args(["--qualification-plan", "plan.json", "--qualification-phase", "other"])


def test_collection_rejects_drift_before_deselection(tmp_path, monkeypatch):
    """Simulate a changed parameter between collection and execution."""
    nodes, catalog = _sample()
    monkeypatch.setattr(qualification.test_selection, "load_catalog", lambda root: catalog)
    options = {"qualification_phase": "collect", "qualification_plan": tmp_path / "plan.json"}
    config = SimpleNamespace(getoption=options.get)
    items = [SimpleNamespace(nodeid=node, fixturenames=fixtures) for node, fixtures in nodes]
    qualification.pytest_collection_modifyitems(config, items)
    assert len(items) == len(nodes)
    assert json.loads(options["qualification_plan"].read_text()) == qualification.partition(nodes, catalog)
    options["qualification_phase"] = "offline"
    items[-1].nodeid += "[changed]"
    with pytest.raises(pytest.UsageError, match="changed"):
        qualification.pytest_collection_modifyitems(config, items)


@pytest.mark.parametrize("outcome", ["passed", "failed", "skipped", "missing"])
def test_session_finish_requires_completed_calls(tmp_path, monkeypatch, outcome):
    """A skipped, missing or failed node cannot satisfy qualification."""
    options = {"qualification_phase": "offline", "qualification_plan": tmp_path / "plan.json"}
    item = SimpleNamespace(nodeid="tests/test_sample.py::test_case")
    session = SimpleNamespace(config=SimpleNamespace(getoption=options.get), items=[item], exitstatus=0)
    # Restore the live recorder before pytest reports this test's own call.
    with monkeypatch.context() as simulation:
        simulation.setattr(qualification, "_results", [])
        if outcome != "missing":
            report = SimpleNamespace(nodeid=item.nodeid, when="call", outcome=outcome, passed=outcome == "passed")
            qualification.pytest_runtest_logreport(report)
        qualification.pytest_sessionfinish(session, 0)
    records = json.loads((tmp_path / "offline-results.json").read_text())
    assert records == ([] if outcome == "missing" else [[item.nodeid, "call", outcome]])
    assert (session.exitstatus == 0) == (outcome == "passed")


@pytest.mark.parametrize(("phase", "when", "reason", "accepted"), [
    ("offline", "setup", "Windows case-insensitive path behavior requires native Windows", True),
    ("offline", "setup", "other dependency missing", False),
    ("offline", "call", "Windows case-insensitive path behavior requires native Windows", False),
    ("loopback", "setup", "Windows case-insensitive path behavior requires native Windows", False),
])
def test_only_exact_windows_setup_skip_is_accounted(tmp_path, monkeypatch, phase, when, reason, accepted):
    """Preserve the Windows prerequisite without crediting a successful call."""
    options = {"qualification_phase": phase, "qualification_plan": tmp_path / "plan.json"}
    item = SimpleNamespace(nodeid=qualification.WINDOWS_CASE)
    session = SimpleNamespace(config=SimpleNamespace(getoption=options.get), items=[item], exitstatus=0)
    report = SimpleNamespace(nodeid=item.nodeid, when=when, outcome="skipped", passed=False,
                             longrepr=("test_fabric_explorer_helper.py", 155, "Skipped: " + reason))
    # Restore the live recorder and platform before pytest reports this test.
    with monkeypatch.context() as simulation:
        simulation.setattr(qualification, "_results", [])
        simulation.setattr(qualification.sys, "platform", "linux")
        qualification.pytest_runtest_logreport(report)
        qualification.pytest_sessionfinish(session, 0)
    records = json.loads((tmp_path / f"{phase}-results.json").read_text())
    assert records == [[item.nodeid, when, "requires-windows" if reason == qualification._WINDOWS_REASON
                        and when == "setup" else "skipped"]]
    assert (session.exitstatus == 0) == accepted
    assert not any(row[-1] == "passed" for row in records)


def test_accounting_rejects_unrelated_or_wrong_platform_skip(monkeypatch):
    """A platform exception cannot admit a second case or a missing Windows run."""
    monkeypatch.setattr(qualification.sys, "platform", "linux")
    with pytest.raises(ValueError, match="Unsuccessful"):
        qualification._accounted([["tests/test_else.py::test_other", "setup", "requires-windows"]], "offline")
    monkeypatch.setattr(qualification.sys, "platform", "win32")
    with pytest.raises(ValueError, match="Unsuccessful"):
        qualification._accounted([[qualification.WINDOWS_CASE, "setup", "requires-windows"]], "offline")


def test_main_blocks_without_evidence_and_inspector(capsys):
    """Refuse execution before starting a gate when prerequisites are missing."""
    assert qualification.main(["--phase", "offline"]) == 2
    assert "private evidence" in capsys.readouterr().err


@pytest.mark.parametrize("classification", ["known", "unknown"])
def test_dry_run_diagnostic_never_echoes_private_output(monkeypatch, capsys, classification):
    """Expose the known failing module and exit code without raw logs or parameters."""
    def failed_collection(directory, name, command):
        module = "tests/test_read_probe.py" if classification == "known" else "tests/private.py"
        (directory / "collection.log").write_text(
            "Authorization: fixture-token\n"
            f"ERROR: Unclassified transport fixture: {module}::test_case[fixture-token]\n")
        (directory / "collection.json").write_text('{"exit": 2}')
        raise ValueError("private diagnostic fixture-token")

    monkeypatch.setattr(qualification, "_gate", failed_collection)
    assert qualification.main(["--phase", "offline", "--dry-run"]) == 2
    diagnostic = capsys.readouterr().err
    assert "Collection exited 2" in diagnostic
    assert "fixture-token" not in diagnostic and "private.py" not in diagnostic
    assert ("Unclassified transport fixture in tests/test_read_probe.py" in diagnostic) == (classification == "known")


def test_gate_retains_real_subprocess_result_and_refuses_overwrite(tmp_path):
    """Use a real isolated child process without any service or network."""
    command = [sys.executable, "-c", "print('fixture'); raise SystemExit(7)"]
    with pytest.raises(ValueError, match="exited 7"):
        qualification._gate(tmp_path, "fixture", command, env={})
    assert (tmp_path / "fixture.log").read_text().strip() == "fixture"
    record = json.loads((tmp_path / "fixture.json").read_text())
    assert record["exit"] == 7 and record["command"] == command
    with pytest.raises(FileExistsError):
        qualification._gate(tmp_path, "fixture", command, env={})


def test_cli_rejects_invalid_phase_in_real_process():
    """The executable entry point never dispatches an unsupported phase."""
    result = subprocess.run([sys.executable, str(qualification.__file__), "--phase", "external"],
                            capture_output=True, text=True, timeout=30)
    assert result.returncode == 2
    assert "invalid choice" in result.stderr
