# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Check release orchestration with disposable tags and offline publication tests."""
from hashlib import sha256
import json
from copy import deepcopy
import os
from pathlib import Path
import shutil
import subprocess

import jsonschema
import yaml
import pytest

from test_prepare_lite_modular_release import (REVISION, agent_fixture, configuration_fixture,
                                               export_fixture, lite_zip_fixture)
from test_sabsa_draft_release import draft_zip_fixture
from scripts import prepare_release as release
from scripts.prepare_lite_release import _asset, _json_bytes
from scripts.prepare_lite_modular_release import _verification_archive
from distribution_naming import distribution_filename


ROOT = Path(__file__).resolve().parents[1]


def test_publication_requires_release_tag_and_successful_validation_job():
    """A normal push/manual run cannot enter the release publication workflow."""
    source = (ROOT / '.github/workflows/release.yml').read_text()
    workflow = yaml.load(source, Loader=yaml.BaseLoader)
    assert workflow['on'] == {'push': {'tags': ['release@*']}}
    assert workflow['permissions']['contents'] == 'read'
    publish = workflow['jobs']['publish']
    assert publish['needs'] == 'validate'
    assert publish['permissions']['contents'] == 'write'
    validation = workflow['jobs']['validate']
    commands = '\n'.join(step.get('run', '') for step in validation['steps'])
    assert 'validate_release_tag.py --tag "$RELEASE_TAG"' in commands
    assert 'git merge-base --is-ancestor HEAD refs/remotes/origin/main' in commands
    assert 'git fetch' not in commands
    checkout = next(step for step in validation['steps'] if step.get('uses') == 'actions/checkout@v4')
    assert checkout['with']['fetch-depth'] == '0'
    assert commands.count('license_check.py .') == 1
    assert commands.count('generate_output_contract_docs.py --root . --check') == 1
    assert '-m pytest' not in commands
    assert 'requirements-ci.txt' not in commands
    assert 'apt-get' not in commands
    assert 'setup-qualification' not in source
    assert 'actions/setup-python@v5' in source
    python_setup = next(step for step in validation['steps']
                        if step.get('uses') == 'actions/setup-python@v5')
    assert python_setup['with']['python-version'] == '3.12'
    # A warm runner may download nothing, so publishing must not depend on a
    # cache directory existing for an optional post-job cache-save action.
    assert 'cache' not in python_setup['with']
    assert 'cache-dependency-path' not in python_setup['with']
    assert '-r requirements.txt' in commands
    assert int(validation['timeout-minutes']) <= 30
    assert 'release_bundle.py build --root . --dist dist' in commands
    assert commands.count('tools/generate_content_workflows.py --check') == 1
    source_validation = (ROOT / '.github/workflows/validate-library.yml').read_text()
    assert source_validation.count('tools/generate_content_workflows.py --check') == 1
    role_check = 'python3 tools/validate_role_library.py --root .'
    assert commands.count(role_check) == 1
    assert source_validation.count(role_check) == 1
    assert source_validation.count('generate_output_contract_docs.py --root . --check') == 1
    reference_check = 'tools/generate_reference_completion.py --root . --role-examples --check'
    assert commands.count(reference_check) == 1
    assert source_validation.count(reference_check) == 1
    assert 'release_ga.py' not in source
    assert 'QUALIFICATION-A-H.json' not in source
    publication = '\n'.join(step.get('run', '') for step in publish['steps'])
    assert 'sha256sum --strict -c "jai-release-$RELEASE_VERSION.sha256"' in publication
    assert 'gh release view' in publication
    assert '--verify-tag' in publication


def test_release_accepts_plain_and_annotated_tags_at_the_checked_out_commit(tmp_path):
    """The tag target selects the source independently of tag annotation content."""
    root = tmp_path / 'checkout'
    subprocess.run(['git', 'init', '-q', str(root)], check=True)

    def git(*args):
        return subprocess.check_output(
            ['git', '-c', 'user.name=Fixture', '-c', 'user.email=fixture@example.invalid', *args],
            cwd=root, text=True,
        ).strip()

    git('commit', '--allow-empty', '-qm', 'previous source')
    git('commit', '--allow-empty', '-qm', 'release source')
    git('update-ref', 'refs/remotes/origin/main', 'HEAD')
    git('tag', 'release@26.12.2', 'HEAD')
    git('tag', '-a', 'release@26.12.3', 'HEAD', '-m', 'JAI 26.12.3')
    git('tag', 'release@26.12.1', 'HEAD^')

    workflow = yaml.load((ROOT / '.github/workflows/release.yml').read_text(), Loader=yaml.BaseLoader)
    guard = next(step['run'] for step in workflow['jobs']['validate']['steps']
                 if step.get('name') == 'Require the tagged source on main')
    for tag, accepted in (
        ('release@26.12.2', True),
        ('release@26.12.3', True),
        ('release@26.12.1', False),
        ('release@26.12.0', False),
    ):
        result = subprocess.run(
            ['bash', '-c', guard], cwd=root, env={**os.environ, 'RELEASE_TAG': tag},
            capture_output=True, text=True,
        )
        assert (result.returncode == 0) is accepted, (tag, result.stderr)


def test_release_builds_and_verifies_chat_packages_in_the_tagged_run():
    """The release consumes its own verified build output and needs no prior run."""
    workflow = yaml.load((ROOT / '.github/workflows/release.yml').read_text(), Loader=yaml.BaseLoader)
    validation = workflow['jobs']['validate']
    steps = validation['steps']
    assert all(step.get('uses') != 'actions/download-artifact@v4' for step in steps)
    assert all('contents:trailers' not in step.get('run', '') for step in steps)
    assert 'actions' not in validation['permissions']

    version = next(step for step in steps if step.get('id') == 'version')
    lite = next(step for step in steps if step.get('name') == 'Build and verify Lite from the tagged source')
    read_only = next(step for step in steps if step.get('name') == 'Build and verify read-only access from the tagged source')
    assemble = next(step for step in steps if step.get('name') == 'Assemble release downloads')
    assert steps.index(version) < steps.index(lite) < steps.index(read_only) < steps.index(assemble)
    assert lite['env']['RELEASE_VERSION'] == '${{ steps.version.outputs.version }}'
    assert 'bash ./install.sh --export-chatgpt-lite "$lite"' in lite['run']
    assert '.ai/setup/web/lite_package.py --root . verify' in lite['run']
    assert 'scripts/prepare_lite_release.py --export-dir "$lite"' in lite['run']
    assert '--source-revision "$(git rev-parse HEAD)"' in lite['run']
    assert 'distribution_naming.py lite-complete "$RELEASE_VERSION"' in lite['run']
    assert 'sha256sum --strict -c "${archive%.zip}.sha256"' in lite['run']
    assert 'distribution_naming.py lite-complete "$RELEASE_VERSION"' in assemble['run']
    assert '"$RUNNER_TEMP/jai-release-lite/${lite_archive%.zip}"' in assemble['run']
    assert 'distribution_naming.py read-only "$RELEASE_VERSION"' in assemble['run']
    assert 'distribution_naming.py "$product" "$RELEASE_VERSION"' in assemble['run']
    assert 'bash ./install.sh --export-chatgpt-mcp-read-only "$read_only"' in read_only['run']
    assert 'sh ./read-only-chatgpt.sh verify-package --distribution "$read_only"' in read_only['run']


def test_release_builds_and_verifies_modular_formats_before_assembly():
    """Each targeted installer export has exact verification and distinct records."""
    workflow = yaml.load((ROOT / '.github/workflows/release.yml').read_text(), Loader=yaml.BaseLoader)
    steps = workflow['jobs']['validate']['steps']
    build = next(step for step in steps if step.get('name') == 'Build and verify Lite Modular from the tagged source')
    assemble = next(step for step in steps if step.get('name') == 'Assemble release downloads')
    docs = next(step for step in steps if step.get('name') == 'Build public documentation')
    assert steps.index(build) < steps.index(assemble) < steps.index(docs)
    for step in (build, assemble):
        subprocess.run(['bash', '-n', '-c', step['run']], check=True)
    assert 'for target in chatgpt claude copilot; do' in build['run']
    assert 'modular="$RUNNER_TEMP/jai-lite-modular-$target"' in build['run']
    assert 'PYTHONHASHSEED=1 bash ./install.sh --export-jai-lite-modular "$modular" --modular-target "$target"' in build['run']
    assert 'PYTHONHASHSEED=2 python3 -B .ai/setup/web/lite_modular.py --root . verify' in build['run']
    assert '--directory "$modular" --target "$target"' in build['run']
    assert 'if [ "$target" = copilot ]; then' in build['run']
    assert 'export_agents=(--modular-agent recommended)' in build['run']
    assert 'verify_agents=(--agent-mode recommended)' in build['run']
    assert '"$target" "${export_agents[@]}"' in build['run']
    assert '"$target" "${verify_agents[@]}"' in build['run']
    assert 'scripts/prepare_lite_modular_release.py assemble --directory "$dist"' in assemble['run']
    assert '--work-dir "$RUNNER_TEMP/jai-lite-modular-chatgpt"' in assemble['run']
    assert '--standalone-dir "$RUNNER_TEMP/jai-lite-modular-claude"' in assemble['run']
    assert '--copilot-dir "$RUNNER_TEMP/jai-lite-modular-copilot"' in assemble['run']
    assert '--source-revision "$RELEASE_SOURCE_REVISION"' in assemble['run']
    assert docs['env']['JAI_LITE_MODULAR_RELEASE_DIR'] == '${{ github.workspace }}/dist'


def test_release_builds_both_draft_formats_before_selecting_admitted_assets():
    """The tagged workflow builds both candidates before common scoped admission."""
    workflow = yaml.load((ROOT / '.github/workflows/release.yml').read_text(), Loader=yaml.BaseLoader)
    steps = workflow['jobs']['validate']['steps']
    build = next(step for step in steps if step.get('name') == 'Build SABSA Draft layouts from the tagged source')
    assemble = next(step for step in steps if step.get('name') == 'Assemble release downloads')
    assert steps.index(build) < steps.index(assemble)
    assert 'for target in chatgpt claude; do' in build['run']
    assert '--export-jai-sabsa-draft "$draft/$target"' in build['run']
    assert '--sabsa-draft-target "$target" --sabsa-draft-release-names' in build['run']
    assert '--sabsa-draft-directory "$RUNNER_TEMP/jai-sabsa-draft"' in assemble['run']
    subprocess.run(['bash', '-n', '-c', build['run']], check=True)


def test_agent_component_pin_binds_all_embedded_skills_and_app_metadata():
    """Normalize the commit-derived IR in every embedded skill and retain all other bytes."""
    version = '27.01.4'
    modules = ['architecture', 'service-design']
    source_digest = 'a' * 64

    def app(ir_digest, *, modified=False):
        names = {module: f'jai-lite-modular-{module}-{version}-copilot' for module in modules}
        skills = {name + '.zip': lite_zip_fixture(name, source_digest, ir_digest,
                                                 b'Changed skill' if modified and module == modules[-1] else None)
                  for module, name in names.items()}
        return agent_fixture(version, modules, skills)[1]

    dirty_ir = 'b' * 64
    clean_ir = 'c' * 64
    dirty = app(dirty_ir)
    clean = app(clean_ir)
    assert dirty != clean
    pin = release.lite_component_digest(dirty, source_digest, dirty_ir, embedded_skills=True)
    assert release.lite_component_digest(clean, source_digest, clean_ir, embedded_skills=True) == pin
    assert release.lite_component_digest(app(clean_ir, modified=True), source_digest, clean_ir,
                                         embedded_skills=True) != pin
    changed = release._read_zip(clean)
    changed['declarativeAgent.json'] = b'{"instructions": "Changed app setup"}'
    assert release.lite_component_digest(_verification_archive(changed), source_digest, clean_ir,
                                         embedded_skills=True) != pin
    with pytest.raises(ValueError, match='catalogue source, IR'):
        release.lite_component_digest(clean, source_digest, dirty_ir, embedded_skills=True)
    with pytest.raises(ValueError, match='expected one Lite catalogue'):
        release.lite_component_digest(clean, source_digest, clean_ir)


@pytest.mark.parametrize(('version', 'modules', 'local_candidate'), [
    ('26.12.4', ['leadership'], False),
    ('27.01.4', ['architecture', 'quality-engineering', 'service-design'], False),
    ('26.12.4', ['leadership'], True),
])
def test_release_publication_includes_all_assets_in_the_public_create_call(tmp_path, monkeypatch, version, modules,
                                                                       local_candidate):
    """Exercise the candidate handoff and publish shell using a local GitHub CLI stub."""
    workflow = yaml.load((ROOT / '.github/workflows/release.yml').read_text(), Loader=yaml.BaseLoader)
    publish_steps = workflow['jobs']['publish']['steps']
    step = next(item for item in publish_steps if 'gh release create' in item.get('run', ''))
    download = next(item['with'] for item in publish_steps if item.get('uses') == 'actions/download-artifact@v4')
    upload = next(item['with'] for item in workflow['jobs']['validate']['steps']
                  if item.get('uses') == 'actions/upload-artifact@v4')
    assert download['name'] == upload['name']
    root = tmp_path / 'checkout'
    root.mkdir()
    subprocess.run(['git', 'init', '-q', str(root)], check=True)
    (root / '.gitignore').write_text('__pycache__/\n')
    (root / 'CHANGELOG.md').write_text(f'# Changelog\n\n## {version}\n\n### Version changes\n\n'
                                       'See [setup](docs/getting-started/deployment-options.md).\n\n'
                                       '## 00.00.0\n\nHistorical fixture.\n')
    (root / 'scripts').symlink_to(ROOT / 'scripts', target_is_directory=True)
    (root / '.ai/setup').mkdir(parents=True)
    web = root / '.ai/setup/web'
    web.mkdir()
    admitted_draft = not local_candidate and version == '26.12.4'
    for path in (ROOT / '.ai/setup/web').iterdir():
        if path.name not in {'inventory.py', '__pycache__', 'sabsa_draft_package.py'}:
            (web / path.name).symlink_to(path, target_is_directory=path.is_dir())
    synthetic_inventory = {'package': {'source_sha256': 'a' * 64}}
    (web / 'inventory.py').write_text('def compile_inventory(root):\n    return ' + repr(synthetic_inventory) + '\n')
    ir_digest = sha256(release._canonical_json(synthetic_inventory)).hexdigest()
    plan = root / release.QUALIFICATION
    plan.parent.mkdir(parents=True)
    distributions = {family: {'status': 'PASS', 'gates': dict.fromkeys(gates, 'PASS'),
                              'lineage': 'Synthetic fixture', 'artifact_sha256': {}}
                     for family, gates in release.FAMILIES.items()}
    draft_payloads = {}
    for family, (platform, _, _) in release.SABSA_DRAFT_FORMATS.items():
        distributions[family] = {'status': 'BLOCKED', 'platform': platform}
        if admitted_draft and platform == 'chatgpt':
            name = release._draft_name(version, family)
            raw = draft_zip_fixture(platform, 'a' * 64, ir_digest)
            draft_payloads[name] = raw
            distributions[family] = {'status': 'PASS', 'platform': platform,
                'gates': dict.fromkeys(release.SABSA_DRAFT_GATES, 'PASS'), 'lineage': 'Synthetic qualification fixture',
                'artifact_sha256': {name: sha256(raw).hexdigest()},
                'component_sha256': {name: release.sabsa_draft_component_digest(raw, 'a' * 64, ir_digest, platform=platform)}}
    # A disposable source-bound generator fixture exercises the actual release
    # assembler and restored-set verification without building unrelated products.
    (web / 'sabsa_draft_package.py').write_text(
        'import json, hashlib, subprocess\nfrom types import SimpleNamespace\n'
        f'archives={draft_payloads!r}\nversion={version!r}\nir_digest={ir_digest!r}\n'
        'def encode(value): return (json.dumps(value, indent=2, sort_keys=True)+"\\n").encode()\n'
        'def build_draft(root, *, development, targets):\n'
        '    assert not development and list(targets)==["chatgpt"]\n'
        '    revision=subprocess.check_output(["git", "-C", root, "rev-parse", "HEAD"], text=True).strip()\n'
        '    result={}\n'
        '    for name, raw in archives.items():\n'
        '        manifest=encode({"release":version,"source_revision":revision,"source_state":"clean",'
        '"source_digest":"a"*64,"ir_sha256":ir_digest,"profile":"C","host":"chatgpt","surface":"work"})\n'
        '        envelope=encode({"schema_version":"jai-web-package-envelope/1","artifact_digest":hashlib.sha256(raw).hexdigest(),'
        '"manifest_sha256":hashlib.sha256(manifest).hexdigest()})\n'
        '        result[name]=SimpleNamespace(archive=raw, manifest=manifest, envelope=envelope)\n'
        '    return result\n')
    # A source-matched decision can retain a historical external filename as
    # long as its exact bytes/component remain applicable to the new filename.
    legacy_pins = version == '26.12.4'
    for family, name in release._mcp_names(version).items():
        pin_name = release._mcp_names(version, legacy=legacy_pins)[family]
        distributions[family]['artifact_sha256'] = {pin_name: sha256(name.encode()).hexdigest()}
    lite_filename = distribution_filename('lite-complete', version)
    lite = lite_filename.removesuffix('.zip')
    lite_names = {'lite-complete': [lite],
                  'lite-modular': [f'jai-lite-modular-{module}-{version}{suffix}'
                                   for module in modules for suffix in ('-chatgpt', '-claude', '-copilot')]}
    for family, names in lite_names.items():
        expected_payloads = {name + '.zip': lite_zip_fixture(name, 'a' * 64, ir_digest) for name in names}
        if family == 'lite-complete' and legacy_pins:
            expected_payloads = {distribution_filename(family, version, legacy=True): expected_payloads[lite_filename]}
        if family == 'lite-modular':
            agent, raw = agent_fixture(version, modules, expected_payloads)
            expected_payloads[agent['archive']] = raw
        distributions[family]['artifact_sha256'] = {name: sha256(raw).hexdigest() for name, raw in expected_payloads.items()}
        distributions[family]['component_sha256'] = {name: release.lite_component_digest(
                                                         raw, 'a' * 64, ir_digest,
                                                         embedded_skills=release.modular._is_agent(name))
                                                     for name, raw in expected_payloads.items()}
    distributions['lite-modular']['configuration_sha256'] = {
        name: sha256(raw).hexdigest() for name, raw in configuration_fixture(version, modules).items()
    }
    original_plan = {'schema_version': 'jai-distribution-qualification/1', 'release': version,
                     'reviewed_source_sha256': release.reviewed_source_digest(root), 'distributions': distributions}
    plan.write_bytes(_json_bytes(original_plan))
    subprocess.run(['git', '-C', str(root), 'add', '.gitignore', 'CHANGELOG.md', 'scripts', '.ai/setup/web', release.QUALIFICATION], check=True)
    subprocess.run(['git', '-C', str(root), '-c', 'user.name=Fixture', '-c', 'user.email=fixture@example.invalid',
                    'commit', '--allow-empty', '-qm', 'Fixture source'], check=True)
    revision = subprocess.check_output(['git', '-C', str(root), 'rev-parse', 'HEAD'], text=True).strip()
    source_state = 'dirty' if local_candidate else 'clean'
    if local_candidate:
        (root / 'new-source.txt').write_text('Reviewed working-tree change')
        original_plan['reviewed_source_sha256'] = release.reviewed_source_digest(root)
        original_plan['distributions']['governed-workflow-execution']['status'] = 'BLOCKED'
        plan.write_bytes(_json_bytes(original_plan))
    candidate = tmp_path / 'jai-release-publication'
    candidate.mkdir()
    dist = tmp_path / 'dist'
    dist.mkdir()
    records = dist / 'verification'
    (records / 'universal').mkdir(parents=True)
    (records / 'universal/SBOM.spdx.json').write_text('{}')
    draft_exports = tmp_path / 'draft-exports'
    if admitted_draft:
        work_export = draft_exports / 'chatgpt'
        work_export.mkdir(parents=True)
        for name, raw in draft_payloads.items():
            stem = name.removesuffix('.zip')
            manifest = _json_bytes({'release': version, 'source_revision': revision, 'source_state': source_state,
                'source_digest': 'a' * 64, 'ir_sha256': ir_digest, 'profile': 'C', 'host': 'chatgpt', 'surface': 'work'})
            (work_export / name).write_bytes(raw)
            (work_export / (stem + '.manifest.json')).write_bytes(manifest)
            (work_export / (stem + '.envelope.json')).write_bytes(_json_bytes({'schema_version': 'jai-web-package-envelope/1',
                'artifact_digest': sha256(raw).hexdigest(), 'manifest_sha256': sha256(manifest).hexdigest()}))
            (work_export / (stem + '.sha256')).write_bytes(release._checksums({name: raw}))
        # A generated, unqualified Claude archive must not enter the asset set.
        (draft_exports / 'claude').mkdir()
        (draft_exports / 'claude' / f'jai-sabsa-draft-{version}-claude.zip').write_bytes(
            draft_zip_fixture('claude', 'a' * 64, ir_digest))
    universal = f'ai-it-house-universal-{version}'
    (dist / (universal + '.zip')).write_bytes(_verification_archive({
        universal + '/.ai/setup/source-identity.json': _json_bytes({'package': {
            'release': version, 'revision': revision, 'state': source_state, 'source_sha256': 'a' * 64}}),
    }))
    (records / 'universal' / (universal + '.sha256')).write_bytes(
        release._checksums({universal + '.zip': (dist / (universal + '.zip')).read_bytes()}))
    (dist / (lite + '.zip')).write_bytes(lite_zip_fixture(lite, 'a' * 64, ir_digest))
    (records / 'lite').mkdir()
    lite_records = records / 'lite'
    for suffix in ('manifest.json', 'envelope.json', 'sha256', 'release-notes.md', 'spdx.json'):
        (lite_records / (lite + '.' + suffix)).write_bytes(suffix.encode())
    (lite_records / (lite + '.release-manifest.json')).write_bytes(_json_bytes({
        'release': version, 'provenance': {'baseline_revision': revision, 'source_state': source_state,
                                          'canonical_source_sha256': 'a' * 64, 'ir_sha256': ir_digest},
        'artifacts': [_asset(path) for path in [*lite_records.iterdir(), dist / (lite + '.zip')]],
    }))
    for family, name in release._mcp_names(version).items():
        profile = {'read-only': 'B-read', 'persistent-workflow-management': 'B0', 'governed-workflow-execution': 'B1'}[family]
        payload = name.encode()
        manifest = _json_bytes({'release': version, 'source_revision': revision, 'source_state': source_state, 'source_digest': 'a' * 64,
                                'ir_sha256': ir_digest, 'profile': profile, 'host': 'chatgpt', 'surface': 'work'})
        data = {'manifest.json': manifest, 'envelope.json': _json_bytes({
            'artifact_digest': sha256(payload).hexdigest(), 'manifest_sha256': sha256(manifest).hexdigest()}),
            'sbom.cdx.json': b'{}'}
        data['SHA256SUMS'] = release._checksums(data | {name: payload})
        (records / family).mkdir()
        for path, raw in data.items():
            (records / family / path).write_bytes(raw)
        if family == 'read-only':
            (dist / distribution_filename('read-only', version)).write_bytes(_verification_archive(data | {name: payload}))
        else:
            (dist / name).write_bytes(payload)
    work, skills, copilot = tmp_path / 'work', tmp_path / 'skills', tmp_path / 'copilot'
    export_fixture(work, version, 'chatgpt', modules, revision=revision, source_state=source_state, ir_digest=ir_digest, canonical_lite=True)
    export_fixture(skills, version, 'claude', modules, revision=revision, source_state=source_state,
                   ir_digest=ir_digest, canonical_lite=True)
    export_fixture(copilot, version, 'copilot', modules, revision=revision, source_state=source_state,
                   ir_digest=ir_digest, canonical_lite=True)
    subprocess.run([
        'python3', '-B', str(ROOT / 'scripts/prepare_lite_modular_release.py'), 'assemble',
        '--work-dir', str(work), '--standalone-dir', str(skills), '--copilot-dir', str(copilot), '--directory', str(dist),
        '--release', version, '--source-revision', revision,
        *(['--local-candidate'] if local_candidate else []),
    ], capture_output=True, text=True, check=True)
    actual_component_pins = [release.lite_component_pins(path) for path in (work, skills, copilot)]
    for key in ('artifact_sha256', 'component_sha256'):
        assert actual_component_pins[0][key] | actual_component_pins[1][key] | actual_component_pins[2][key] == distributions['lite-modular'][key]
    assert actual_component_pins[2]['configuration_sha256'] == distributions['lite-modular']['configuration_sha256']
    extra = records / 'unreviewed-record.txt'
    extra.write_text('unexpected record')
    with pytest.raises(ValueError, match='verification record inventory'):
        release.assemble(root, dist, version, revision, local_candidate=local_candidate,
                         sabsa_draft_directory=draft_exports)
    extra.unlink()
    # A source-matched record must also pin each generated setup document.
    wrong_pins = deepcopy(original_plan)
    configuration = next(iter(wrong_pins['distributions']['lite-modular']['configuration_sha256']))
    wrong_pins['distributions']['lite-modular']['configuration_sha256'][configuration] = 'f' * 64
    # Isolate pin enforcement from the independent clean-checkout gate, which
    # would reject changing the tracked qualification record itself.
    _, decisions = release.qualification(root, version)
    # A legacy singleton name is accepted only for its exact family/version.
    # Mixed spellings, the read-only wrapper, and another release are not pin aliases.
    mixed_lite = deepcopy(original_plan)
    lite_row = mixed_lite['distributions']['lite-complete']
    for key in ('artifact_sha256', 'component_sha256'):
        existing, digest = next(iter(lite_row[key].items()))
        alias = distribution_filename('lite-complete', version, legacy=existing == lite_filename)
        lite_row[key][alias] = digest
    plan.write_bytes(_json_bytes(mixed_lite))
    assert release.qualification(root, version)[1]['lite-complete'] == 'BLOCKED'
    wrong_nested_pin = deepcopy(original_plan)
    digest = next(iter(wrong_nested_pin['distributions']['read-only']['artifact_sha256'].values()))
    wrong_nested_pin['distributions']['read-only']['artifact_sha256'] = {
        distribution_filename('read-only', version, legacy=legacy_pins): digest}
    plan.write_bytes(_json_bytes(wrong_nested_pin))
    assert release.qualification(root, version)[1]['read-only'] == 'BLOCKED'
    wrong_version = deepcopy(original_plan)
    digest = next(iter(wrong_version['distributions']['persistent-workflow-management']['artifact_sha256'].values()))
    wrong_version['distributions']['persistent-workflow-management']['artifact_sha256'] = {
        distribution_filename('persistent-workflow-management', '26.01.1', legacy=legacy_pins): digest}
    plan.write_bytes(_json_bytes(wrong_version))
    assert release.qualification(root, version)[1]['persistent-workflow-management'] == 'BLOCKED'
    plan.write_bytes(_json_bytes(original_plan))
    # The compatible external name must not hide an archive/component digest mismatch.
    bad_archive = deepcopy(original_plan)
    pin_name = next(iter(bad_archive['distributions']['read-only']['artifact_sha256']))
    bad_archive['distributions']['read-only']['artifact_sha256'][pin_name] = 'f' * 64
    with monkeypatch.context() as patch:
        patch.setattr(release, '_admission', lambda *args, **kwargs: (bad_archive, decisions))
        with pytest.raises(ValueError, match='read-only: archive differs from the qualified candidate'):
            release.assemble(root, dist, version, revision, local_candidate=local_candidate,
                             sabsa_draft_directory=draft_exports)
    bad_component = deepcopy(original_plan)
    pin_name = next(iter(bad_component['distributions']['lite-complete']['component_sha256']))
    bad_component['distributions']['lite-complete']['component_sha256'][pin_name] = 'f' * 64
    with monkeypatch.context() as patch:
        patch.setattr(release, '_admission', lambda *args, **kwargs: (bad_component, decisions))
        with pytest.raises(ValueError, match='lite-complete: archive differs from the qualified components'):
            release.assemble(root, dist, version, revision, local_candidate=local_candidate,
                             sabsa_draft_directory=draft_exports)
    # Even a checksum-consistent legacy wrapper is not a canonical new download.
    readonly_path = dist / distribution_filename('read-only', version)
    readonly_raw = readonly_path.read_bytes()
    renamed_nested = release._read_zip(readonly_raw)
    renamed_nested[distribution_filename('read-only-mcp', version, legacy=True)] = renamed_nested.pop(
        distribution_filename('read-only-mcp', version))
    renamed_nested.pop('SHA256SUMS')
    renamed_nested['SHA256SUMS'] = release._checksums(renamed_nested)
    readonly_path.write_bytes(_verification_archive(renamed_nested))
    with pytest.raises(ValueError, match='read-only archive inventory mismatch'):
        release.assemble(root, dist, version, revision, local_candidate=local_candidate,
                         sabsa_draft_directory=draft_exports)
    readonly_path.write_bytes(readonly_raw)
    with monkeypatch.context() as patch:
        patch.setattr(release, '_admission', lambda *args, **kwargs: (wrong_pins, decisions))
        with pytest.raises(ValueError, match='Copilot setup documents differ from the qualified components'):
            release.assemble(root, dist, version, revision, local_candidate=local_candidate,
                             sabsa_draft_directory=draft_exports)
    agent_pins = deepcopy(original_plan)
    agent_name = next(name for name in agent_pins['distributions']['lite-modular']['component_sha256']
                      if release.modular._is_agent(name))
    agent_pins['distributions']['lite-modular']['component_sha256'][agent_name] = 'f' * 64
    with monkeypatch.context() as patch:
        patch.setattr(release, '_admission', lambda *args, **kwargs: (agent_pins, decisions))
        with pytest.raises(ValueError, match='archive differs from the qualified components'):
            release.assemble(root, dist, version, revision, local_candidate=local_candidate,
                             sabsa_draft_directory=draft_exports)
    # A prior skill-only qualification must not admit complete agent publication.
    missing_agent = deepcopy(original_plan)
    for key in ('artifact_sha256', 'component_sha256'):
        missing_agent['distributions']['lite-modular'][key].pop(agent_name)
    plan.write_bytes(_json_bytes(missing_agent))
    _, missing_decisions = release.qualification(root, version)
    assert missing_decisions['lite-modular'] == 'BLOCKED'
    # A prospective source qualification cannot silently omit a platform decision.
    missing_draft = deepcopy(original_plan)
    missing_draft['distributions'].pop('sabsa-draft-claude')
    plan.write_bytes(_json_bytes(missing_draft))
    with pytest.raises(ValueError, match='complete reviewed release source'):
        release.qualification(root, version)
    # Reconstitute the precise reviewed fixture contents for the next source-state gate.
    plan.write_bytes(_json_bytes(original_plan))
    if admitted_draft:
        name = next(iter(draft_payloads))
        qualified = deepcopy(original_plan)
        qualified['distributions']['sabsa-draft-chatgpt']['component_sha256'][name] = 'f' * 64
        with monkeypatch.context() as patch:
            patch.setattr(release, '_admission', lambda *args, **kwargs: (qualified, decisions))
            with pytest.raises(ValueError, match='sabsa-draft-chatgpt: archive differs from the qualified components'):
                release.assemble(root, dist, version, revision, sabsa_draft_directory=draft_exports)
        envelope = draft_exports / 'chatgpt' / name.replace('.zip', '.envelope.json')
        original_envelope = envelope.read_bytes()
        envelope.write_bytes(b'{}')
        with pytest.raises(ValueError, match='sabsa-draft-chatgpt: archive or verification records differ'):
            release.assemble(root, dist, version, revision, sabsa_draft_directory=draft_exports)
        envelope.write_bytes(original_envelope)
        assert not (dist / name).exists()
    assets = release.assemble(root, dist, version, revision, local_candidate=local_candidate,
                              sabsa_draft_directory=draft_exports)
    assert {name for name in assets if name.startswith('jai-sabsa-draft-')} == set(draft_payloads)
    for family in ('lite-complete', 'read-only', 'persistent-workflow-management', 'governed-workflow-execution'):
        assert distribution_filename(family, version) in assets
        assert distribution_filename(family, version, legacy=True) not in assets
    assert distribution_filename('read-only-mcp', version) not in assets
    assert distribution_filename('read-only-mcp', version, legacy=True) not in assets
    checksum = f'jai-release-{version}.sha256'
    checksum_text = (dist / checksum).read_text()
    # The upload paths share dist/ as their common root.
    for pattern in upload['path'].splitlines():
        for path in tmp_path.glob(pattern):
            if path.is_file():
                shutil.copyfile(path, candidate / path.name)
    assert set(assets) == {path.name for path in candidate.iterdir()}
    assert release.verify(root, candidate, version, revision, local_candidate=local_candidate) == assets
    extra_alias = candidate / distribution_filename('lite-complete', version, legacy=True)
    shutil.copyfile(candidate / lite_filename, extra_alias)
    with pytest.raises(ValueError, match='candidate inventory does not match the complete public release'):
        release.verify(root, candidate, version, revision, local_candidate=local_candidate)
    extra_alias.unlink()
    with pytest.raises(ValueError, match="qualification does not identify"):
        release.verify(root, candidate, "00.01.0", revision, local_candidate=local_candidate)
    if local_candidate:
        # A dirty candidate can be inventoried even with an explicit unqualified distribution,
        # but the same bundle cannot become a public release or claim a clean source revision.
        verification = release._read_zip((candidate / f'jai-release-{version}.verification.zip').read_bytes())
        manifest = json.loads(verification['RELEASE-MANIFEST.json'])
        assert manifest['schema_version'] == 'jai-local-release-candidate/1'
        assert manifest['source_state'] == 'dirty'
        assert manifest['qualification_decisions']['governed-workflow-execution'] == 'BLOCKED'
        assert 'release_tag' not in manifest
        with pytest.raises(ValueError, match="selected clean source revision"):
            release.verify(root, candidate, version, revision)
        return
    event_path = tmp_path / 'event.json'
    event_path.write_text(json.dumps({'ref': 'refs/tags/release@' + version, 'after': revision,
                                     'repository': {'full_name': 'leogalambos/JAI'}, 'sender': {'login': 'leogalambos'},
                                     'deleted': False}))
    gh = tmp_path / 'gh'
    gh.write_text("""#!/bin/sh
[ "$1 $2" = "release view" ] && exit 1
if [ "$1" = api ]; then
    if [ "$2" = "repos/$GH_REPO" ]; then
        printf '{"full_name":"%s","private":%s}\\n' "$GH_REPO" "$GH_PRIVATE"
        exit
    fi
    [ "$2" = "repos/$GH_REPO/commits/refs%%2Ftags%%2F$RELEASE_TAG" ] || exit 3
    printf '{"sha":"%s","author":{"login":"leogalambos"},"committer":{"login":"%s"},"commit":{"verification":{"verified":%s}}}\\n' "$GH_TAG_SOURCE" "$GH_COMMITTER" "$GH_VERIFIED"
    exit
fi
printf '%s\\n' "$@" > "$GH_CAPTURE"
""".replace('%%2F', '%2F'))
    gh.chmod(0o755)
    capture = tmp_path / 'arguments'
    env = {**os.environ, 'PATH': f'{tmp_path}{os.pathsep}{os.environ["PATH"]}',
           'GH_CAPTURE': str(capture), 'RUNNER_TEMP': str(tmp_path), 'GITHUB_WORKSPACE': str(root),
           'GITHUB_EVENT_PATH': str(event_path), 'GITHUB_EVENT_NAME': 'push', 'GITHUB_ACTOR': 'leogalambos',
           'RELEASE_TAG': f'release@{version}', 'RELEASE_VERSION': version, 'GH_PRIVATE': 'false', 'GH_VERIFIED': 'true', 'GH_COMMITTER': 'leogalambos',
           'RELEASE_SOURCE_REVISION': revision, 'GH_REPO': 'leogalambos/JAI', 'GH_TAG_SOURCE': revision,
           'RELEASE_CHECKSUM_SHA256': sha256((dist / checksum).read_bytes()).hexdigest()}

    def publish():
        return subprocess.run(['bash', '-c', step['run']], cwd=root, env=env,
                              capture_output=True, text=True)

    for key in ('PATH', 'GH_REPO', 'GH_TAG_SOURCE', 'GH_PRIVATE', 'GH_VERIFIED', 'GH_COMMITTER', 'RELEASE_TAG'):
        monkeypatch.setenv(key, env[key])
    release.authorize(root, version, revision, "leogalambos/JAI", event_path, "push", "leogalambos")
    with pytest.raises(ValueError, match="distribution destination"):
        release.authorize(root, version, revision, "other/JAI", event_path, "push", "leogalambos")
    result = publish()
    assert result.returncode == 0, result.stdout + result.stderr
    arguments = capture.read_text().splitlines()
    assert arguments[:3] == ['release', 'create', f'release@{version}']
    assert arguments[arguments.index('--verify-tag') + 1:arguments.index('--title')] == ['--latest']
    assert arguments[3:arguments.index('--verify-tag')] == assets
    assert set(configuration_fixture(version, modules)) <= set(assets)
    assert agent_name in assets
    assert not any(name.endswith(('.manifest.json', '.envelope.json', '.catalogue.json')) for name in assets)
    notes = Path(arguments[arguments.index('--notes-file') + 1]).read_text()
    assert f'jai-lite-modular-{version}.modules.md' in notes
    assert f'jai-release-{version}.verification.zip' in notes
    assert (f'jai-sabsa-draft-{version}-chatgpt.zip' in notes) == admitted_draft
    assert f'jai-sabsa-draft-{version}-claude.zip' not in notes
    for family in ('lite-complete', 'read-only', 'persistent-workflow-management', 'governed-workflow-execution'):
        assert distribution_filename(family, version) in notes
        assert distribution_filename(family, version, legacy=True) not in notes
    assert 'getting-started/jai-lite-modular.md' in notes
    assert 'complete preconfigured' in notes
    assert '### Version changes' in notes
    assert f'https://github.com/leogalambos/JAI/blob/release@{version}/docs/getting-started/deployment-options.md' in notes
    assert 'Historical fixture.' not in notes
    capture.unlink()

    for key, invalid in [('GH_TAG_SOURCE', 'b' * 40), ('GH_VERIFIED', 'false'), ('GH_PRIVATE', 'true'), ('GH_COMMITTER', 'outsider'),
                         ('GITHUB_ACTOR', 'outsider'), ('GH_REPO', 'other/JAI')]:
        old = env[key]
        env[key] = invalid
        result = publish()
        assert result.returncode != 0, key
        assert not capture.exists()
        env[key] = old

    verification_file = f'jai-release-{version}.verification.zip'
    (candidate / verification_file).write_bytes(b'changed asset')
    assert publish().returncode != 0
    assert not capture.exists()
    shutil.copyfile(dist / verification_file, candidate / verification_file)
    (candidate / checksum).write_text(''.join(line for line in checksum_text.splitlines(keepends=True)
                                             if not line.endswith(f'  {verification_file}\n')))
    assert publish().returncode != 0
    assert not capture.exists()
    shutil.copyfile(dist / checksum, candidate / checksum)
    (candidate / verification_file).unlink()
    assert publish().returncode != 0
    assert not capture.exists()
    shutil.copyfile(dist / verification_file, candidate / verification_file)
    original_plan['distributions']['governed-workflow-execution']['gates']['E'] = 'FAIL'
    plan.write_bytes(_json_bytes(original_plan))
    _, decisions = release.qualification(root, version)
    assert decisions['governed-workflow-execution'] == 'BLOCKED'
    assert all(decisions[key] == 'PASS' for key in release.FAMILIES if key != 'governed-workflow-execution')
    assert decisions['sabsa-draft-chatgpt'] == ('PASS' if admitted_draft else 'BLOCKED')
    assert decisions['sabsa-draft-claude'] == 'BLOCKED'
    assert publish().returncode != 0
    assert not capture.exists()


def test_current_release_policy_requires_real_sources_not_archived_development_results():
    """The active policy describes the current pipeline and validates structurally."""
    policy = json.loads((ROOT / '.ai/runtime/release/release-policy.json').read_text())
    schema = json.loads((ROOT / '.ai/runtime/schema/contracts/auto-release-policy-v2.schema.json').read_text())
    jsonschema.Draft202012Validator(schema).validate(policy)
    assert set(policy['required_gates']) == {
        'source-contracts', 'local-offline-tests', 'public-documentation', 'archive-integrity'}
    assert 'VERSION' in policy['required_release_files']
    assert not set(policy['required_release_files']) & {
        'VALIDATION.md', 'QUALIFICATION-A-H.json', 'COMPATIBILITY.json', 'PROVENANCE.json'}
    assert policy['signing'] == {
        'mode': 'automated-ci-release', 'private_key_in_package': False,
        'publication_requires_manual_approval': False, 'attestation': 'github-oidc-if-supported',
        'source_commit_signature_required': True, 'detached_distribution_signature_required': False,
        'separate_tag_signature_required': False}
    assert policy['publication'] == {'authorization': 'owner-release-tag-push', 'repository': 'leogalambos/JAI',
                                     'visibility': 'public', 'draft': False, 'clean_tagged_source': True}
    for field, key, value in [('publication', 'draft', True), ('signing', 'source_commit_signature_required', False),
                              ('signing', 'detached_distribution_signature_required', True)]:
        invalid = deepcopy(policy)
        invalid[field][key] = value
        assert not jsonschema.Draft202012Validator(schema).is_valid(invalid)
    invalid = deepcopy(policy)
    invalid.pop('publication')
    assert not jsonschema.Draft202012Validator(schema).is_valid(invalid)


def test_lite_dispatch_checks_dispatched_source_and_only_uploads_the_verified_distribution():
    source = (ROOT / '.github/workflows/release-lite.yml').read_text(encoding='utf-8')
    workflow = yaml.load(source, Loader=yaml.BaseLoader)
    assert set(workflow['on']) == {'workflow_dispatch'}
    inputs = workflow['on']['workflow_dispatch']['inputs']
    assert set(inputs) == {'qualified_zip_sha256', 'qualification_scope_sha256'}
    assert all(value['required'] == 'false' for value in inputs.values())
    assert workflow['permissions'] == {'contents': 'read'}
    assert set(workflow['jobs']) == {'prepare'}
    preparation = workflow['jobs']['prepare']
    assert 'permissions' not in preparation
    steps = preparation['steps']
    checkout = next(step for step in steps if step.get('uses') == 'actions/checkout@v4')
    assert checkout['with'] == {'ref': '${{ github.sha }}', 'persist-credentials': 'false'}

    commands = '\n'.join(step.get('run', '') for step in steps)
    assert 'gh release' not in commands
    assert 'git push' not in commands
    assert commands.index('git rev-parse HEAD') < commands.index('bash ./install.sh --export-chatgpt-lite')
    assert commands.index('versioning.py check --root . --tag "release@$version"') < commands.index(
        'bash ./install.sh --export-chatgpt-lite')
    assert commands.index('sha256sum --strict -c SHA256SUMS') < commands.index(
        '.ai/setup/web/lite_package.py --root . verify') < commands.index('scripts/prepare_lite_release.py')
    assemble = next(step for step in steps if 'scripts/prepare_lite_release.py' in step.get('run', ''))
    assert assemble['env']['QUALIFIED_ZIP_SHA256'] == '${{ inputs.qualified_zip_sha256 }}'
    assert assemble['env']['QUALIFICATION_SCOPE_SHA256'] == '${{ inputs.qualification_scope_sha256 }}'
    assert '--qualified-zip-sha256 "$QUALIFIED_ZIP_SHA256"' in assemble['run']
    assert '--qualification-scope-sha256 "$QUALIFICATION_SCOPE_SHA256"' in assemble['run']

    assert steps[-1]['uses'] == 'actions/upload-artifact@v4'
    assert 'distribution_naming.py lite-complete "$version"' in commands
    assert steps[-1]['with']['name'] == '${{ steps.version.outputs.stem }}'
    assert steps[-1]['with']['path'] == (
        '${{ steps.version.outputs.export_dir }}/${{ steps.version.outputs.stem }}.*'
    )
    assert 'git status --porcelain' in commands
    assert 'scripts/prepare_lite_release.py --verify' in commands
    assert 'tests/test_installer_lite.py' in commands
    assert steps[-1]['with']['if-no-files-found'] == 'error'


def test_pages_build_checks_generated_catalogues_and_runs_on_their_source_changes():
    """Either public publishing path must reject a stale canonical projection."""
    source = (ROOT / '.github/workflows/pages.yml').read_text()
    workflow = yaml.load(source, Loader=yaml.BaseLoader)
    for event in ('push', 'pull_request'):
        paths = workflow['on'][event]['paths']
        for dependency in ('tools/generate_output_contract_docs.py',
                           'scripts/render_lite_modular_catalogue.py',
                           '.ai/setup/web/**',
                           'tools/generate_workflow_diagrams.py',
                           'tools/content_catalog_definitions.py',
                           'tools/content_reference_definitions.py',
                           'tools/generate_content_catalog.py',
                           'tools/generate_content_workflows.py',
                           'tools/generate_role_output_guidance.py',
                           'tools/generate_reference_completion.py',
                           'tools/extended_reference_definitions.py',
                           'tools/professional_output_refinements.py',
                           'tools/workflow_professional_definitions.py',
                           '.ai/runtime/content/**',
                           '.ai/runtime/artifacts/contracts/**',
                           '.ai/runtime/tools/content_spec.py',
                           '.ai/role-library/**',
                           'tools/compose_role_library.py',
                           'tools/generate_infrastructure_guidance.py',
                           '.ai/runtime/knowledge/infrastructure-role-guidance.json',
                           '.ai/runtime/tools/infrastructure_workflow_definitions.py',
                           '.ai/runtime/tools/content_workflow.py'):
            assert dependency in paths
    steps = workflow['jobs']['build']['steps']
    commands = '\n'.join(step.get('run', '') for step in steps)
    for generator in ('generate_output_contract_docs.py', 'generate_workflow_diagrams.py'):
        assert commands.count(f'python tools/{generator} --root . --check') == 1
    assert commands.count('python tools/generate_reference_completion.py --root . --role-examples --check') == 1
    for generator in ('generate_content_workflows.py', 'generate_infrastructure_guidance.py'):
        assert commands.count(f'python tools/{generator} --check') == 1
    assert '-r requirements.txt' in commands
    assert '-r requirements-ci.txt' not in commands
    assert '-m pytest' not in commands
    assert 'continue-on-error' not in source
    setup = next(step for step in steps if step.get('uses') == 'actions/setup-python@v5')
    assert 'cache' not in setup['with']
    assert workflow['jobs']['deploy']['needs'] == 'build'


def test_release_ancestry_uses_checkout_history_without_network_or_remote_credentials(tmp_path):
    root = tmp_path / 'ancestry-checkout'
    subprocess.run(['git', 'init', '-q', '-b', 'main', str(root)], check=True)
    def git(*args, check=True):
        return subprocess.run(['git', *args], cwd=root, check=check, capture_output=True, text=True)
    (root / 'source').write_text('baseline')
    git('add', 'source')
    git('-c', 'user.name=Fixture', '-c', 'user.email=fixture@example.invalid', 'commit', '-qm', 'main baseline')
    git('remote', 'add', 'origin', 'ssh://unusable.invalid/never-contact-this-repository')
    git('update-ref', 'refs/remotes/origin/main', 'HEAD')
    workflow = yaml.load((ROOT / '.github/workflows/release.yml').read_text(), Loader=yaml.BaseLoader)
    guard = next(step['run'] for step in workflow['jobs']['validate']['steps']
                 if step.get('name') == 'Require the tagged source on main')
    def check_guard(tag):
        return subprocess.run(
            ['bash', '-c', guard], cwd=root, env={**os.environ, 'RELEASE_TAG': tag},
            capture_output=True, text=True,
        ).returncode

    git('tag', 'release@26.12.1')
    assert check_guard('release@26.12.1') == 0
    (root / 'source').write_text('unmerged candidate')
    git('add', 'source')
    git('-c', 'user.name=Fixture', '-c', 'user.email=fixture@example.invalid', 'commit', '-qm', 'unmerged candidate')
    git('tag', 'release@26.12.2')
    assert check_guard('release@26.12.2') == 1
    git('update-ref', '-d', 'refs/remotes/origin/main')
    assert check_guard('release@26.12.2') != 0


def test_persistent_and_governed_workflow_candidates_are_reproducible_and_published():
    """The clean-source builds share the ordinary release inventory and validation."""
    workflow = yaml.load((ROOT / '.github/workflows/release.yml').read_text(), Loader=yaml.BaseLoader)
    assert set(workflow['jobs']) == {'validate', 'publish'}
    validate = workflow['jobs']['validate']
    command = next(step['run'] for step in validate['steps']
                   if step.get('name') == 'Build and verify workflow management and governed execution from the tagged source')
    subprocess.run(['bash', '-n', '-c', command], check=True)
    assert 'for product in persistent-workflow-management governed-workflow-execution' in command
    assert 'flag=--export-chatgpt-persistent-workflow-management' in command
    assert 'flag=--export-jai-governed-workflow-execution' in command
    assert 'PYTHONHASHSEED=1 bash ./install.sh "$flag" "$candidate"' in command
    assert 'PYTHONHASHSEED=2 python3 -B .ai/setup/web/mcp_package.py' in command
    assert '--product "$product" build --distribution "$rebuild"' in command
    assert '--product "$product" verify --distribution "$candidate"' in command
    assert 'diff -r "$candidate" "$rebuild"' in command and 'sha256sum --strict -c SHA256SUMS' in command
    assemble = next(step['run'] for step in validate['steps'] if step.get('name') == 'Assemble release downloads')
    assert 'scripts/assemble_read_only_download.py --export-dir "$read_only"' in assemble
    assert 'scripts/prepare_release.py assemble' in assemble
    assert 'distribution_naming.py "$product" "$RELEASE_VERSION"' in assemble
    assert 'cp -- "$candidate/$archive" "$dist/"' in assemble
    subprocess.run(['bash', '-n', '-c', assemble], check=True)
    assert 'python3 -m zipfile -e "$dist/$universal.zip" "$universal_source"' in assemble
    assert 'for product in read-only persistent-workflow-management; do' in assemble
    assert 'python3 -B "$source/.ai/setup/web/mcp_package.py" --root "$source" --product "$product"' in assemble
    assert 'prepare-runtime --provider anthropic --surface claude-web' in assemble
    assert '--output "$RUNNER_TEMP/jai-remote-$product"' in assemble
    assert 'prepare-local --output "$RUNNER_TEMP/jai-local-$product"' in assemble
    public = workflow['jobs']['publish']
    assert public['needs'] == 'validate'
    publish = next(step['run'] for step in public['steps'] if 'gh release create' in step.get('run', ''))
    assert 'scripts/prepare_release.py verify' in publish
    assert 'scripts/prepare_release.py" authorize' in publish
    assert '"${release_assets[@]}"' in publish
    assert '--draft' not in publish
    assert 'local MCP clients' in publish and 'standard input/output (stdio)' in publish
    assert 'Actual Claude client activation and connectivity remain' in publish


def test_lite_commit_dependent_catalogue_pin_preserves_all_other_bytes():
    """A clean commit can rebind IR identity without qualifying changed professional content."""
    first = lite_zip_fixture('module', 'a' * 64, 'b' * 64)
    second = lite_zip_fixture('module', 'a' * 64, 'c' * 64)
    assert first != second
    assert release.lite_component_digest(first, 'a' * 64, 'b' * 64) == release.lite_component_digest(second, 'a' * 64, 'c' * 64)
    changed = lite_zip_fixture('module', 'a' * 64, 'c' * 64, payload=b'changed')
    assert release.lite_component_digest(changed, 'a' * 64, 'c' * 64) != release.lite_component_digest(first, 'a' * 64, 'b' * 64)
    with pytest.raises(ValueError, match='catalogue source, IR or dependent'):
        release.lite_component_digest(first, 'a' * 64, 'c' * 64)
