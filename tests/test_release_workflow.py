# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Check release orchestration with disposable tags and offline publication tests."""
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import subprocess

import jsonschema
import yaml
import pytest

from test_prepare_lite_modular_release import REVISION, export_fixture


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
    assert int(validation['timeout-minutes']) <= 10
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
    assert 'sha256sum --strict -c "jai-chatgpt-lite-$RELEASE_VERSION.sha256"' in lite['run']
    assert '"$RUNNER_TEMP/jai-release-lite/jai-chatgpt-lite-$RELEASE_VERSION"' in assemble['run']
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
    assert 'for target in chatgpt-work standalone-skill; do' in build['run']
    assert 'modular="$RUNNER_TEMP/jai-lite-modular-$target"' in build['run']
    assert 'PYTHONHASHSEED=1 bash ./install.sh --export-jai-lite-modular "$modular" --modular-target "$target"' in build['run']
    assert 'PYTHONHASHSEED=2 python3 -B .ai/setup/web/lite_modular.py --root . verify' in build['run']
    assert '--directory "$modular" --target "$target"' in build['run']
    assert 'scripts/prepare_lite_modular_release.py assemble --directory "$dist"' in assemble['run']
    assert '--work-dir "$RUNNER_TEMP/jai-lite-modular-chatgpt-work"' in assemble['run']
    assert '--standalone-dir "$RUNNER_TEMP/jai-lite-modular-standalone-skill"' in assemble['run']
    assert '--source-revision "$RELEASE_SOURCE_REVISION"' in assemble['run']
    assert docs['env']['JAI_LITE_MODULAR_RELEASE_DIR'] == '${{ github.workspace }}/dist'


@pytest.mark.parametrize(('version', 'modules'), [
    ('26.12.3', ['leadership']),
    ('27.01.4', ['architecture', 'quality-engineering', 'service-design']),
])
def test_release_publication_includes_all_assets_in_the_public_create_call(tmp_path, version, modules):
    """Exercise the candidate handoff and publish shell using a local GitHub CLI stub."""
    workflow = yaml.load((ROOT / '.github/workflows/release.yml').read_text(), Loader=yaml.BaseLoader)
    publish_steps = workflow['jobs']['publish']['steps']
    step = next(item for item in publish_steps if 'run' in item)
    download = next(item['with'] for item in publish_steps if item.get('uses') == 'actions/download-artifact@v4')
    upload = next(item['with'] for item in workflow['jobs']['validate']['steps']
                  if item.get('uses') == 'actions/upload-artifact@v4')
    assert download['name'] == upload['name']
    candidate = tmp_path / download['path']
    candidate.mkdir()
    dist = tmp_path / 'dist'
    dist.mkdir()
    (tmp_path / 'scripts').symlink_to(ROOT / 'scripts', target_is_directory=True)
    assets = [
        f'ai-it-house-universal-{version}.zip',
        f'jai-chatgpt-lite-{version}.zip',
        f'jai-chatgpt-read-only-{version}.zip',
    ]
    for name in assets:
        (dist / name).write_bytes(name.encode())
    work = tmp_path / 'work'
    skills = tmp_path / 'skills'
    export_fixture(work, version, 'chatgpt-work', modules)
    export_fixture(skills, version, 'standalone-skill', modules)
    assembled = subprocess.run([
        'python3', '-B', str(ROOT / 'scripts/prepare_lite_modular_release.py'), 'assemble',
        '--work-dir', str(work), '--standalone-dir', str(skills), '--directory', str(dist),
        '--release', version, '--source-revision', REVISION,
    ], capture_output=True, text=True, check=True)
    modular_assets = assembled.stdout.splitlines()
    assets.extend(modular_assets)
    checksum = f'jai-release-{version}.sha256'
    checksum_text = ''.join(f'{sha256((dist / file).read_bytes()).hexdigest()}  {file}\n'
                            for file in assets)
    (dist / checksum).write_text(checksum_text)
    # The upload paths share dist/ as their common root. Download restores
    # each matched path relative to that root.
    for pattern in upload['path'].splitlines():
        for path in tmp_path.glob(pattern):
            if path.is_file():
                restored = candidate / path.relative_to(dist)
                restored.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(path, restored)
    assert all((candidate / name).is_file() for name in (*assets, checksum))
    gh = tmp_path / 'gh'
    gh.write_text(
        '#!/bin/sh\n'
        '[ "$1 $2" = "release view" ] && exit 1\n'
        'if [ "$1" = api ]; then\n'
        '    [ "$2" = "repos/$GH_REPO/commits/refs%2Ftags%2F$RELEASE_TAG" ] || exit 3\n'
        '    printf "%s\\n" "$GH_TAG_SOURCE"\n'
        '    exit\n'
        'fi\n'
        'printf "%s\\n" "$@" > "$GH_CAPTURE"\n'
    )
    gh.chmod(0o755)
    capture = tmp_path / 'arguments'
    env = {**os.environ, 'PATH': f'{tmp_path}{os.pathsep}{os.environ["PATH"]}',
           'GH_CAPTURE': str(capture), 'RUNNER_TEMP': str(tmp_path),
           'RELEASE_TAG': f'release@{version}', 'RELEASE_VERSION': version,
           'RELEASE_SOURCE_REVISION': REVISION, 'GH_REPO': 'leogalambos/JAI', 'GH_TAG_SOURCE': REVISION}

    def publish():
        return subprocess.run(['bash', '-c', step['run']], cwd=tmp_path, env=env,
                              capture_output=True, text=True)

    result = publish()
    assert result.returncode == 0, result.stdout + result.stderr
    arguments = capture.read_text().splitlines()
    assert arguments[:3] == ['release', 'create', f'release@{version}']
    expected_visibility = '--draft' if version == '26.12.3' else '--latest'
    assert arguments[arguments.index('--verify-tag') + 1:arguments.index('--title')] == [expected_visibility]
    assert arguments[3:arguments.index('--verify-tag')] == assets + [checksum]
    notes = Path(arguments[arguments.index('--notes-file') + 1]).read_text()
    assert f'jai-lite-modular-{version}.modules.md' in notes
    assert 'getting-started/jai-lite-modular.md' in notes
    capture.unlink()

    env['GH_TAG_SOURCE'] = 'b' * 40
    result = publish()
    assert result.returncode != 0 and 'Release tag no longer identifies' in result.stdout
    assert not capture.exists()
    env['GH_TAG_SOURCE'] = REVISION

    verification_file = next(name for name in modular_assets if name.endswith('.envelope.json'))
    (candidate / verification_file).write_bytes(b'changed asset')
    result = publish()
    assert result.returncode != 0 and f'{verification_file}: FAILED' in result.stdout
    assert not capture.exists()

    # A missing checksum row is rejected even if the corresponding asset survived upload.
    shutil.copyfile(dist / verification_file, candidate / verification_file)
    (candidate / checksum).write_text(''.join(line for line in checksum_text.splitlines(keepends=True)
                                             if not line.endswith(f'  {verification_file}\n')))
    result = publish()
    assert result.returncode != 0 and 'aggregate checksums must list every modular release asset' in result.stderr
    assert not capture.exists()
    (candidate / verification_file).unlink()
    result = publish()
    assert result.returncode != 0 and 'Modular release rejected' in result.stderr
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
        'publication_requires_manual_approval': False, 'attestation': 'github-oidc-if-supported'}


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
    assert steps[-1]['with']['name'] == 'jai-chatgpt-lite-${{ steps.version.outputs.version }}'
    assert steps[-1]['with']['path'] == (
        '${{ steps.version.outputs.export_dir }}/jai-chatgpt-lite-${{ steps.version.outputs.version }}.*'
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


def test_persistent_workflow_candidate_is_reproducible_and_separate_from_publication():
    """The clean-source candidate uses the installer and has an isolated upload path."""
    workflow = yaml.load((ROOT / '.github/workflows/release.yml').read_text(), Loader=yaml.BaseLoader)
    candidate = workflow['jobs']['persistent-workflow-candidate']
    assert candidate['permissions'] == {'contents': 'read'}
    command = next(step['run'] for step in candidate['steps']
                   if step.get('name') == 'Build and verify the persistent workflow candidate')
    subprocess.run(['bash', '-n', '-c', command], check=True)
    assert 'git status --porcelain --untracked-files=all' in command
    assert 'scripts/versioning.py check' in command
    assert 'PYTHONHASHSEED=1 bash ./install.sh --export-chatgpt-persistent-workflow-management' in command
    assert 'PYTHONHASHSEED=2 python3 -B .ai/setup/web/mcp_package.py' in command
    assert '--product persistent-workflow-management build --distribution "$rebuild"' in command
    assert '--product persistent-workflow-management verify --distribution "$candidate"' in command
    assert 'diff -r "$candidate" "$rebuild"' in command and 'sha256sum --strict -c SHA256SUMS' in command
    upload = next(step['with'] for step in candidate['steps'] if step.get('uses') == 'actions/upload-artifact@v4')
    assert upload['name'] == 'jai-persistent-workflow-management-${{ needs.validate.outputs.version }}-candidate'
    assert upload['path'] == '${{ runner.temp }}/jai-persistent-workflow-management/'

    validate = workflow['jobs']['validate']
    assemble = next(step['run'] for step in validate['steps'] if step.get('name') == 'Assemble release downloads')
    assert 'scripts/assemble_read_only_download.py --export-dir "$read_only"' in assemble
    public = workflow['jobs']['publish']
    assert public['needs'] == 'validate'
    download = next(step['with'] for step in public['steps'] if step.get('uses') == 'actions/download-artifact@v4')
    assert download['name'] == 'jai-release-candidate' and download['name'] != upload['name']
    publish = next(step['run'] for step in public['steps'] if 'gh release create' in step.get('run', ''))
    assert 'jai-persistent-workflow-management-' not in publish.split('gh release create', 1)[1]
