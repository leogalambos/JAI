# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Compose complete declarative agent application packages from verified Modular skills."""

from io import BytesIO
from pathlib import Path
import struct
from uuid import NAMESPACE_URL, uuid5
from zipfile import BadZipFile, ZIP_STORED, ZipFile

import ir
import distribution_naming
import lite_copilot_config as config
from adapters import copilot
from packaging_archive import _paths, _zip
from routing import route

FORMAT = 'copilot-declarative-agent/1.9'
APP_SCHEMA = 'https://developer.microsoft.com/json-schemas/teams/v1.28/MicrosoftTeams.schema.json'
AGENT_SCHEMA = 'https://developer.microsoft.com/json-schemas/copilot/declarative-agent/v1.9/schema.json'
MAX_APP_BYTES = config.MAX_APP_BYTES
_ICON_ROOT = '.ai/setup/web/adapters/copilot_assets/'
_LOGO = 'docs/assets/images/logo-mark.svg'
_ICON_SOURCE_SHA256 = '5ceb59deecc0335882cfefc9712ce7732b6acecbd1e6c76f7a7ca6c5e3c3823b'
_GENERATOR = '.ai/setup/web/adapters/copilot_agent.py'
_CONFIG = '.ai/setup/web/lite_copilot_config.py'
_MODULAR = '.ai/setup/web/lite_modular.py'
_NAMING = '.ai/setup/web/distribution_naming.py'
_PROJECT = 'https://leogalambos.github.io/JAI/'
_IDENTITY_ROOT = 'https://github.com/leogalambos/JAI/copilot-agents/'
_AGENT_MANIFEST = 'declarativeAgent.json'


def _assets(root):
    assets = {}
    for name, size in (('color.png', 192), ('outline.png', 32)):
        raw = route._read(root, _ICON_ROOT + name, route.MAX_BYTES)
        if (len(raw) < 33 or raw[:8] != b'\x89PNG\r\n\x1a\n' or raw[12:16] != b'IHDR'
                or struct.unpack('>II', raw[16:24]) != (size, size) or raw[25] != 6):
            raise ValueError(f'Copilot application icon {name} must be a {size}×{size} RGBA PNG')
        assets[name] = raw
    inputs = {path: ir._sha(route._read(root, path, route.MAX_BYTES)) for path in (_GENERATOR, _CONFIG, _MODULAR, _NAMING, _LOGO)}
    if (inputs[_GENERATOR] != ir._sha(Path(__file__).read_bytes())
            or inputs[_CONFIG] != ir._sha(Path(config.__file__).read_bytes())
            or inputs[_NAMING] != ir._sha(Path(distribution_naming.__file__).read_bytes())):
        raise ValueError('source Copilot agent generator differs from the loaded generator')
    if inputs[_LOGO] != _ICON_SOURCE_SHA256:
        raise ValueError('canonical JAI logo changed; regenerate Copilot app icons and update their source digest')
    inputs.update({_ICON_ROOT + name: ir._sha(raw) for name, raw in assets.items()})
    return assets, inputs


def _manifests(release, setup, folders):
    app_id = str(uuid5(NAMESPACE_URL, _IDENTITY_ROOT + setup.identifier))
    agent_id = str(uuid5(NAMESPACE_URL, _IDENTITY_ROOT + setup.identifier + '/agent'))
    app_version = '.'.join(str(int(part)) for part in release.split('.'))
    short_description = setup.description if len(setup.description) <= 80 else setup.name + ' advisory guidance and draft support.'
    application = {
        '$schema': APP_SCHEMA, 'manifestVersion': '1.28', 'version': app_version, 'id': app_id,
        'developer': {'name': 'Leo Galambos and Egothor team', 'websiteUrl': _PROJECT,
                      'privacyUrl': _PROJECT + 'getting-started/jai-lite-modular/#privacy-and-data-handling',
                      'termsOfUseUrl': _PROJECT + 'about/license-attribution/'},
        'name': {'short': setup.name, 'full': setup.name},
        'description': {'short': short_description, 'full': setup.description},
        'icons': {'color': 'color.png', 'outline': 'outline.png'}, 'accentColor': '#17263F',
        'copilotAgents': {'declarativeAgents': [{'id': agent_id, 'file': _AGENT_MANIFEST}]},
    }
    agent = {
        '$schema': AGENT_SCHEMA, 'version': 'v1.9', 'id': agent_id,
        'name': setup.name, 'description': setup.description, 'instructions': setup.instructions,
        'conversation_starters': [{'text': prompt} for prompt in setup.prompts],
        'agent_skills': [{'folder': './' + folder} for folder in folders],
    }
    return app_id, application, agent


def _skill_members(catalogue, row, files):
    name = row['archive']
    stem = name.removesuffix('.zip')
    try:
        raw, manifest, envelope = (files[name], files[stem + '.manifest.json'], files[stem + '.envelope.json'])
        identity, digest = ir._decode(manifest), ir._decode(envelope)
        if (len(raw) != row['archive_bytes'] or len(raw) > copilot.MAX_ARCHIVE_BYTES
                or ir._sha(raw) != row['archive_sha256']
                or digest['artifact_digest'] != row['archive_sha256'] or digest['manifest_sha256'] != ir._sha(manifest)
                or identity['format'] != 'copilot-skills/1' or identity['host'] != 'copilot' or identity['surface'] != 'skill'
                or identity['release'] != catalogue['release'] or identity['source_revision'] != catalogue['source']['revision']
                or identity['source_state'] != catalogue['source']['state']
                or identity['source_digest'] != catalogue['source']['source_sha256'] or identity['ir_sha256'] != catalogue['ir_sha256']):
            raise ValueError('identity or digest mismatch')
        with ZipFile(BytesIO(raw)) as zipped:
            entries = zipped.infolist()
            if (not 1 <= len(entries) == row['members'] <= copilot.MAX_MEMBERS
                    or sum(item.file_size for item in entries) > copilot.MAX_ARCHIVE_BYTES
                    or any(item.file_size > copilot.MAX_FILE_BYTES or item.compress_type != ZIP_STORED for item in entries)):
                raise ValueError('skill member budget or ZIP encoding differs')
            _paths((item.filename for item in entries), emitted=True)
            if any(item.filename.count('/') > copilot.MAX_DIRECTORY_DEPTH for item in entries):
                raise ValueError('skill directory depth exceeds two')
            members = {item.filename: zipped.read(item) for item in entries}
        member_records = {file['path']: file for file in identity['files']}
        if (not {'SKILL.md', 'LICENSE.txt'} <= members.keys() or set(member_records) != members.keys()
                or len(member_records) != len(identity['files'])
                or any(member_records[path]['sha256'] != ir._sha(data) for path, data in members.items())):
            raise ValueError('skill members differ from their provenance manifest')
        folder = 'skills/' + row['skill_name']
        if row['skill_name'] != 'jai-lite-modular-' + row['id']:
            raise ValueError('skill identity differs from module')
        provenance = {'module': row['id'], 'archive': name, 'archive_sha256': ir._sha(raw),
                      'manifest_sha256': ir._sha(manifest), 'envelope_sha256': ir._sha(envelope),
                      'folder': folder, 'members': len(members)}
        return members, member_records, provenance
    except (KeyError, BadZipFile, ValueError, OSError, TypeError) as error:
        raise ValueError(f'Copilot skill archive {name} is inconsistent: {error}') from error


def _app(catalogue, setup, rows, files, assets, inputs):
    members = dict(assets)
    provenance, member_records = [], []
    for identifier in setup.modules:
        skill, records, entry = _skill_members(catalogue, rows[identifier], files)
        provenance.append(entry)
        folder = entry['folder']
        for path, raw in skill.items():
            embedded_path = folder + '/' + path
            if embedded_path in members:
                raise ValueError(f'embedded Copilot skill member collision: {embedded_path}')
            members[embedded_path] = raw
            member_records.append(records[path] | {'path': embedded_path, 'skill_archive': entry['archive']})
    count = sum(item['members'] for item in provenance)
    if not 1 <= len(provenance) <= config._MAX_AGENT_SKILLS or count > config._PLANNING_FILES:
        raise ValueError(f'complete Copilot agent {setup.identifier} exceeds the 8-skill or 300-file planning budget')
    app_id, application, agent = _manifests(catalogue['release'], setup, [item['folder'] for item in provenance])
    members.update({'manifest.json': ir.encode(application), _AGENT_MANIFEST: ir.encode(agent)})
    for name in ('manifest.json', _AGENT_MANIFEST, *assets):
        sources = {_GENERATOR: inputs[_GENERATOR], _CONFIG: inputs[_CONFIG]}
        if name in assets:
            sources.update({_LOGO: inputs[_LOGO], _ICON_ROOT + name: inputs[_ICON_ROOT + name]})
        member_records.append({'path': name, 'logical_path': name, 'sha256': ir._sha(members[name]),
                               'sources': sources, 'license': 'BSD-4-Clause'})
    _paths(members, emitted=True)
    # Compare the actual embedded wire size, including longer paths and root
    # metadata. Skill member counts exclude the four app-level resources.
    projected_size = 22 + sum(len(data) + 76 + 2 * len(path.encode('utf-8')) for path, data in members.items())
    if projected_size > MAX_APP_BYTES:
        detail = ', '.join(f'{key} ({rows[key]["archive_bytes"]} bytes)' for key in setup.modules)
        raise ValueError(f'complete Copilot agent {setup.identifier} exceeds 10 MB app package limit '
                         f'({projected_size} bytes): {detail}')
    raw = _zip(members)
    if len(raw) != projected_size:
        raise ValueError(f'complete Copilot agent {setup.identifier} ZIP size differs from the stored member projection')
    source = catalogue['source']
    manifest = ir.encode({
        'schema_version': 'jai-copilot-agent-package/1', 'status': 'PREVIEW', 'qualification': 'UNQUALIFIED',
        'host': 'copilot', 'surface': 'declarative-agent', 'format': FORMAT,
        'release': catalogue['release'], 'source_revision': source['revision'], 'source_state': source['state'],
        'source_digest': source['source_sha256'], 'ir_sha256': catalogue['ir_sha256'],
        'policy_sha256': catalogue['policy_sha256'], 'agent_id': setup.identifier, 'application_id': app_id,
        'kind': setup.kind, 'modules': list(setup.modules), 'skill_members': count,
        'build_inputs': inputs, 'embedded_skills': provenance, 'files': sorted(member_records, key=lambda row: row['path']),
        'provider_schemas': {'app': APP_SCHEMA, 'declarative_agent': AGENT_SCHEMA},
        'unavailable_features': ['native-governance', 'formal-acceptance', 'live-provider-interoperability'],
    })
    digest = ir._sha(raw)
    envelope = ir.encode({'schema_version': 'jai-web-package-envelope/1', 'artifact_digest': digest,
                          'manifest_sha256': ir._sha(manifest)})
    name = distribution_naming.platform_stem('jai-lite-agent', catalogue['release'], 'copilot', module=setup.identifier)
    row = {'id': setup.identifier, 'kind': setup.kind, 'name': setup.name, 'modules': list(setup.modules),
           'application_id': app_id, 'archive': name + '.zip', 'archive_sha256': digest, 'archive_bytes': len(raw),
           'members': len(members), 'skill_members': count}
    return row, {name + '.zip': raw, name + '.manifest.json': manifest, name + '.envelope.json': envelope}


def build_agents(root, catalogue, files, mode):
    """Build verified complete Copilot agent ZIPs and provenance sidecars offline.

    Args:
        root: Trusted JAI source checkout or full source archive.
        catalogue: Generated Copilot Modular catalogue for its exact skill export.
        files: Byte mapping containing the corresponding verified skill ZIPs and sidecars.
        mode: 'selected' for one agent or 'recommended' for the complete thematic family.
    Returns:
        Ordered agent catalogue rows and a flat byte mapping of ZIPs and verification sidecars.
    Raises:
        ValueError, OSError: Artifact integrity, agent identity, size or skill capacity fails.
    """
    assets, inputs = _assets(Path(root))
    modules = {row['id']: row for row in catalogue['modules']}
    agent_rows, output = [], {}
    for setup in config.agent_configurations(catalogue, mode):
        row, packages = _app(catalogue, setup, modules, files, assets, inputs)
        if output.keys() & packages.keys() or any(other['application_id'] == row['application_id'] for other in agent_rows):
            raise ValueError(f'Copilot complete agent identity collision: {row["id"]}')
        agent_rows.append(row)
        output.update(packages)
    return agent_rows, output
