# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Verify SABSA library operations and their report, evidence and traceability contracts."""

from argparse import Namespace
import json
from pathlib import Path
import shutil
import sys
import xml.etree.ElementTree as ET
from zipfile import ZipFile

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".ai/runtime/tools"))
import sabsa
import sabsa_authoring
import sabsa_exchange
import sabsa_input_gaps
import sabsa_publication_demo
from test_sabsa_authoring import package, _record_contract
from test_sabsa_input_gaps import assessment


@pytest.fixture(scope="module")
def example(tmp_path_factory):
    """Build the maintained fictional architecture once and retain the original for comparison."""
    return sabsa_publication_demo.build_example(tmp_path_factory.mktemp("example") / "documents")


@pytest.fixture
def library(tmp_path):
    """Create a fresh library with no owner approval or external dependencies."""
    lib = tmp_path / "library"
    sabsa.cmd_init(Namespace(lib=str(lib), name="Reading service", organisation="Example",
                             owner="Fictional owner", scope="Reading appointments"))
    return lib


def test_matrix_scaffolding_restores_only_missing_cells(library, capsys):
    """Keep authored content intact, show its provenance and distinguish unanswered cells."""
    cells = sabsa.load_cells(library)
    assert len(cells) == 36 and all(cell["status"] == "open" for cell in cells.values())
    authored = library / "matrix/contextual-what.md"
    authored.write_text("---\nbasis: assumed\n---\n\nOne branch serves this district.\n", encoding="utf-8")
    missing = library / "matrix/contextual-why.md"
    missing.unlink()
    errors, warnings = [], []
    checked = sabsa.check_cells(library, errors, warnings)
    assert checked["contextual", "what"]["answer"] == "One branch serves this district."
    assert checked["contextual", "why"]["status"] == "missing"
    assert any("assumed" in warning for warning in warnings)
    assert any("missing" in warning for warning in warnings)
    before = authored.read_bytes()
    sabsa.cmd_matrix(Namespace(lib=str(library), scaffold=True))
    assert "created 1 missing cell(s)" in capsys.readouterr().out
    assert authored.read_bytes() == before and missing.is_file()
    sabsa.cmd_questions(Namespace(lib=str(library)))
    assert "One branch serves this district." in capsys.readouterr().out
    authored.write_text("---\nstatus: not-applicable\nbasis: stated\n---\n", encoding="utf-8")
    sabsa.check_cells(library, errors, warnings)
    assert any("without a reason" in error for error in errors)
    assert any("no source is cited" in error for error in errors)


def test_scaffolded_question_appears_in_draft_model_and_cli_validation(library, capsys):
    """Keep the unresolved question visible and reject a settled assertion without provenance."""
    lib = str(library)
    target = Path(sabsa.cell_path(lib, "contextual", "why"))
    assert target == library / "matrix/contextual-why.md"
    target.unlink()
    sabsa.scaffold_cell(lib, "contextual", "why")
    assert sabsa.parse(target)["layer"] == "contextual"
    draft = sabsa.build_model(lib)
    assert draft["draft"] and not draft["approved"]
    assert draft["settled_cells"] == 0 and draft["open_cells"] == 36
    target.write_text("---\nbasis: stated\n---\n\nAvailability is required.\n", encoding="utf-8")
    assert sabsa.cmd_check(Namespace(lib=lib, json=True)) == 1
    report = json.loads(capsys.readouterr().out)
    assert any("contextual-why.md" in error and "no source is cited" in error for error in report["errors"])
    text = sabsa.run(sabsa.cmd_matrix, Namespace(lib=lib, scaffold=False))
    assert "(1/36 settled)" in text and not capsys.readouterr().out


def test_new_driver_assumptions_and_source_accounting(library, capsys):
    """Separate cited material and assumptions, preserving existing identities after a rejected edit."""
    lib = str(library)
    args = Namespace(lib=lib, type="driver", title="Branch capacity",
                     set=["statement=Reserve reading desks", "owner=Service lead", "basis=assumed"])
    assert sabsa.next_id(lib, "driver") == "BD-001"
    sabsa.cmd_new(args)
    assert sabsa.next_id(lib, "driver") == "BD-002"
    entries, errors = sabsa.load(lib)
    assert not errors
    source = library / entries["BD-001"]["_path"]
    before = source.read_bytes()
    with pytest.raises(sabsa.SabsaError, match="unknown field"):
        sabsa.cmd_new(Namespace(lib=lib, type="driver", title="Invalid", set=["unknown=value"]))
    assert source.read_bytes() == before and sabsa.next_id(lib, "driver") == "BD-002"
    assumptions = sabsa.questions(entries)
    assert assumptions["Contextual"][0][0] == "BD-001"
    assert sabsa.summary_of(entries["BD-001"]) == "Reserve reading desks"
    assert sabsa.layer_key(entries["BD-001"]) == "contextual"
    assert sabsa.aspect_of(entries["BD-001"]) == "what"
    (library / "00-sources/brief.md").write_text("Desk allocation", encoding="utf-8")
    (library / "00-sources/unused.md").write_text("Unrelated material", encoding="utf-8")
    args.set = ["statement=Allocate desks", "owner=Service lead", "basis=stated",
                "source=00-sources/brief.md#capacity"]
    sabsa.cmd_new(args)
    sabsa.cmd_sources(Namespace(lib=lib))
    report = capsys.readouterr().out
    assert "cited by 1: BD-002" in report and "NOT CITED" in report
    sabsa.cmd_questions(Namespace(lib=lib))
    questions = capsys.readouterr().out
    assert "BD-001" in questions and "BD-002" not in questions
    assert sabsa.cmd_approval(Namespace(lib=lib)) == 1
    assert "no owner approval record" in capsys.readouterr().out


def test_typed_trace_and_impact_distinguish_supplemental_dependencies(example, capsys):
    """Trace the fictional gateway through business justification and lateral dependencies."""
    lib = str(example)
    entries, errors, _ = sabsa.check(lib)
    assert not errors
    chain = ["SC-001", "SM-001", "SS-001", "CO-001", "BA-001", "BD-001"]
    assert sabsa.trace_chains(entries, "SC-001") == [chain]
    assert sabsa.business_parents(entries, "SS-001") == ["CO-001"]
    assert sabsa.parents(entries, "SS-001") == ["CO-001"]
    assert "DM-001" in sabsa.dependency_parents(entries, "SS-001")
    assert "SS-001" in sabsa.children(entries)["DM-001"]
    assert sabsa.reaches_driver(entries, "SC-001")
    changed = {**entries, "SS-001": {**entries["SS-001"], "objectives": "CO-999"}}
    assert not sabsa.reaches_driver(changed, "SC-001")
    assert sabsa.trace_chains(changed, "SC-001") == [chain[:3] + ["—"] * 3]
    assert sabsa.ids(" SC-001, , SM-001 ") == ["SC-001", "SM-001"]
    sabsa.cmd_trace(Namespace(lib=lib, id="BD-001"))
    impact = capsys.readouterr().out
    assert "downward:" in impact and "SC-001" in impact
    sabsa.cmd_view(Namespace(lib=lib, view="realisation"))
    assert " | ".join(chain) in capsys.readouterr().out
    sabsa.cmd_report(Namespace(lib=lib))
    report = capsys.readouterr().out
    assert " | ".join(chain) in report and "DRAFT / NOT APPROVED" in report
    assert "ME-001" in report and "EV-001" in report
    with pytest.raises(sabsa.SabsaError, match="no entry"):
        sabsa.cmd_trace(Namespace(lib=lib, id="SC-999"))


def test_lifecycle_rejects_an_invalid_transition_and_keeps_draft(example, tmp_path, capsys):
    """A proposed component cannot move directly to operation or change the source library."""
    library = tmp_path / "local"
    shutil.copytree(example, library)
    lib = str(library)
    entries, _ = sabsa.load(lib)
    component = library / entries["SC-001"]["_path"]
    before = component.read_bytes()
    args = Namespace(lib=lib, id="SC-001", state="operational", horizon=None,
                     predecessor=None, roadmap=None, valid_from=None, valid_until=None)
    with pytest.raises(sabsa.SabsaError, match="not allowed"):
        sabsa.cmd_lifecycle_set(args)
    assert component.read_bytes() == before
    args.state = "reviewed"
    sabsa.cmd_lifecycle_set(args)
    assert "status set to draft" in capsys.readouterr().out
    assert sabsa.parse(component)["status"] == "draft"
    assert sabsa.cmd_lifecycle(Namespace(lib=lib, id="SC-001")) == 0
    report = capsys.readouterr().out
    assert "lifecycle_state: reviewed" in report and "origin: local" in report
    assert (example / entries["SC-001"]["_path"]).read_bytes() == before


def test_reuse_requires_source_approval_and_binds_dependency_drift(library, example, tmp_path, capsys):
    """Import a selected component with its dependencies and detect a changed source snapshot."""
    source = tmp_path / "source"
    shutil.copytree(example, source)
    lib = str(library)
    args = Namespace(lib=lib, alias="shared", path=str(source), types=None, ids="SC-001",
                     allow_unapproved=False)
    sabsa.cmd_reuse_add(args)
    config, problems = sabsa.load_reuse_config(lib)
    assert not problems and config["libraries"][0]["require_approved"] is True
    errors, warnings = [], []
    sabsa.validate_reuse_config(lib, errors, warnings)
    assert any("not currently approved" in error for error in errors)
    entries, load_errors = sabsa.load(lib)
    assert not load_errors and entries["shared:SC-001"]["mechanisms"] == "shared:SM-001"
    assert sabsa.reaches_driver(entries, "shared:SC-001")
    assert sabsa.cmd_reuse(Namespace(lib=lib)) == 0
    assert "approval NOT OK" in capsys.readouterr().out
    before = sabsa.snapshot_sha256(lib)
    (source / "00-sources/example-brief.md").write_text("Revised brief", encoding="utf-8")
    assert sabsa.snapshot_sha256(lib) != before
    with pytest.raises(sabsa.SabsaError, match="already exists"):
        sabsa.cmd_reuse_add(args)
    assert sabsa.load_reuse_config(lib)[0] == config


def test_overlay_requires_a_valid_mapping_and_rejects_wrong_evidence(example, tmp_path, capsys):
    """A driver cannot substitute for measured evidence in a covered overlay."""
    library = tmp_path / "local"
    shutil.copytree(example, library)
    lib = str(library)
    args = Namespace(lib=lib, id="sample", title="Synthetic policy", version="1",
                     source="Local policy", evidence_required=True)
    sabsa.cmd_overlay_init(args)
    path = library / "overlays/sample.json"
    overlay = json.loads(path.read_text(encoding="utf-8"))
    overlay["mappings"] = [{"requirement": "R1", "status": "covered", "elements": "CO-001",
                            "evidence": "BD-001"}]
    path.write_text(json.dumps(overlay), encoding="utf-8")
    loaded, errors = sabsa.load_overlays(lib)
    assert not errors and loaded[0]["framework"]["id"] == "sample"
    entries, _ = sabsa.load(lib)
    sabsa.validate_overlays(lib, entries, errors, [])
    assert any("evidence must cite EV evidence" in error for error in errors)
    assert sabsa.cmd_overlays(Namespace(lib=lib)) == 1
    assert "evidence must cite EV evidence" in capsys.readouterr().out
    overlay["mappings"][0]["evidence"] = "EV-001"
    path.write_text(json.dumps(overlay), encoding="utf-8")
    assert sabsa.cmd_overlays(Namespace(lib=lib)) == 0
    assert "covered 1" in capsys.readouterr().out


def test_document_selection_and_template_diagnostics(library, tmp_path, monkeypatch, capsys):
    """Resolve local overrides first and expose missing template fields without publishing."""
    monkeypatch.setenv("AI_IT_HOME", str(tmp_path / "personal"))
    lib = str(library)
    templates = library / "templates"
    templates.mkdir()
    template = templates / "architecture.md"
    template.write_text("{{unknown_field}}", encoding="utf-8")
    assert sabsa.resolve_template(lib, "architecture")[0] == str(template)
    assert sabsa.resolve_reference_docx(lib) is None
    reference = templates / "reference.docx"
    reference.write_bytes(b"fixture path only")
    assert sabsa.resolve_reference_docx(lib) == str(reference)
    with pytest.raises(sabsa.SabsaError, match="does not exist"):
        sabsa.resolve_template(lib, "architecture", str(tmp_path / "absent.md"))
    rendered = sabsa.render_template("{{#items}}{{name}}{{/items}} {{missing}}",
                                     {"items": [{"name": "First"}, {"name": "Second"}]})
    assert rendered == ("FirstSecond ", ["missing"])
    args = Namespace(lib=lib, name="architecture", check=str(template), init=False, fields=False)
    assert sabsa.cmd_template(args) == 1
    assert "unknown fields: unknown_field" in capsys.readouterr().out
    sabsa.cmd_documents(Namespace(lib=lib))
    assert "SABSA document views" in capsys.readouterr().out
    sabsa.cmd_metamodel(Namespace())
    assert "| driver | BD | Contextual | what |" in capsys.readouterr().out


def test_migration_restores_missing_cell_without_overwriting_local_material(library, capsys):
    """Repair an incomplete matrix while retaining a locally authored cell."""
    target = library / "matrix/contextual-what.md"
    target.write_text("---\nbasis: assumed\n---\n\nA local statement.\n", encoding="utf-8")
    missing = library / "matrix/contextual-why.md"
    missing.unlink()
    before = target.read_bytes()
    sabsa.cmd_migrate(Namespace(lib=str(library)))
    assert "created 1 missing matrix cell(s)" in capsys.readouterr().out
    assert target.read_bytes() == before and missing.is_file()
    sabsa.cmd_suggest(Namespace(lib=str(library)))
    report = capsys.readouterr().out
    assert "library is empty" in report and "matrix/contextual-why.md" in report


def test_authoring_contract_validates_the_selected_cell_and_preserves_input(package, capsys):
    """Compare native API and command output, reject wrong coordinates and incomplete matrices."""
    manifest = _record_contract(package)
    record = {"cell_id": "L1.1", "objective": {"review_date": "2026-12-08"}}
    path = manifest.parent / "record.json"
    path.write_text(json.dumps(record), encoding="utf-8")
    args = Namespace(manifest=str(manifest), cell="L1.1", section=None, record=str(path))
    contract = sabsa_authoring.load_cell(manifest, "L1.1")
    sabsa.cmd_authoring_contract(args)
    assert json.loads(capsys.readouterr().out) == contract
    sabsa.cmd_check_authoring_record(args)
    assert "meets the selected cell schema" in capsys.readouterr().out
    with pytest.raises(ValueError, match="identify the selected cell"):
        sabsa_authoring.validate_record(contract, {**record, "cell_id": "L1.2"})
    with pytest.raises(ValueError, match="exactly 36"):
        sabsa_authoring.compile_contract(manifest)
    with pytest.raises(sabsa.SabsaError, match="exactly 36"):
        sabsa.cmd_compile_authoring_contract(args)
    assert json.loads(path.read_text(encoding="utf-8")) == record


def test_input_gap_preview_keeps_approval_blocked(library, assessment, capsys):
    """A missing calendar blocks the dependent service even after an omission decision."""
    path, data = assessment
    preview = sabsa_input_gaps.assess(data, [])
    service = next(item for item in preview["outputs"] if item["id"] == "service")
    assert service["creation_blocked_by"] == ["calendar"]
    assert service["approval_blocked_by"] == ["calendar"]
    args = Namespace(lib=str(library), assessment=str(path), record=False, continue_without=[],
                     expect_source_basis=None, json=True)
    sabsa.cmd_input_gaps(args)
    report = json.loads(capsys.readouterr().out)
    assert report["outputs"] == preview["outputs"] and not report["recorded"]
    with pytest.raises(ValueError, match="unresolved input"):
        sabsa_input_gaps.assess(data, ["branches"])
    omitted = sabsa_input_gaps.assess(data, ["calendar"])
    service = next(item for item in omitted["outputs"] if item["id"] == "service")
    assert service["creation"] == "omit" and service["approval_blocked_by"] == ["calendar"]


def test_docx_layout_preserves_architecture_and_rebuilds_contents(tmp_path):
    """Use a minimal local Word package to verify table width, bookmarks and preserved parts."""
    namespace = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
    ns = {"w": namespace}
    cells = "".join(f"<w:tc><w:p><w:r><w:t>{name}</w:t></w:r></w:p></w:tc>"
                    for name in ("ID", "Driver", "Risk", "Control", "Measure"))
    xml = f"""<w:document xmlns:w="{namespace}"><w:body>
    <w:p><w:pPr><w:pStyle w:val="Heading1"/></w:pPr>
    <w:bookmarkStart w:name="architecture"/><w:r><w:t>Service design</w:t></w:r></w:p>
    <w:tbl><w:tr>{cells}</w:tr></w:tbl><w:sectPr/></w:body></w:document>"""
    path = tmp_path / "example.docx"
    with ZipFile(path, "w") as archive:
        archive.writestr("word/document.xml", xml)
        archive.writestr("word/styles.xml", b"fixture style data")
    sabsa_exchange.format_docx(path)
    with ZipFile(path) as archive:
        document = ET.fromstring(archive.read("word/document.xml"))
    assert len(document.findall('.//w:gridCol', ns)) == 5
    assert document.find('.//w:pgSz[@w:orient="landscape"]', ns) is not None
    sabsa_exchange.format_narrative_docx(path, {
        "title": "Reading service", "viewpoint": "Logical", "organisation": "Example",
        "owner": "Fictional owner", "version": "1", "scope": "Reading appointments", "approval": "DRAFT"})
    with ZipFile(path) as archive:
        document = ET.fromstring(archive.read("word/document.xml"))
        assert archive.read("word/styles.xml") == b"fixture style data"
    assert document.find('.//w:hyperlink[@w:anchor="architecture"]', ns) is not None
    text = "".join(document.itertext())
    assert "Status: DRAFT" in text and "Service design" in text and "Measure" in text


@pytest.mark.parametrize("operation", [sabsa_exchange.format_docx, sabsa_exchange.format_narrative_docx])
def test_docx_formatter_rejects_malformed_package_without_replacement(tmp_path, operation):
    """A malformed Word document fails before the formatter rewrites the archive."""
    path = tmp_path / "broken.docx"
    with ZipFile(path, "w") as archive:
        archive.writestr("word/document.xml", "<broken>")
    before = path.read_bytes()
    options = ({},) if operation is sabsa_exchange.format_narrative_docx else ()
    with pytest.raises(ET.ParseError):
        operation(path, *options)
    assert path.read_bytes() == before
