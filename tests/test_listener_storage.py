# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Check real local listener storage preconditions without opening a network listener."""
from hashlib import sha256
import json
from pathlib import Path
import ssl
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / '.ai/setup/web'))
from authentication.config import PRIVATE_TUNNEL
import workflow_listener
from mcp_b0 import read_probe
from test_local_mcp import _configuration, protected_tmp_path, tmp_path
from test_read_probe import tunnel_certificates
from test_web_mcp_b0 import _FixtureAuth, inputs, local, routing_bundle
from test_web_daemon import NOW


@pytest.mark.integration
def test_workflow_listener_requires_canonical_managed_storage(local, routing_bundle, tmp_path):
    """The local workflow service opens the exact managed store and refuses fixture substitution."""
    _, document, _ = _configuration('B-read', local, routing_bundle, tmp_path)
    scope = document['scope']
    files = []
    inputs = workflow_listener._scoped_inputs(document, scope, files, {})
    assert inputs[3] == tmp_path / 'draft'
    assert (inputs[3] / 'daemon.sqlite3').is_file()
    assert inputs[2].manifest['policy_sha256'] == scope['policy']
    auth = _FixtureAuth(local.callers.get)
    service = workflow_listener._scoped_service(
        inputs, scope, {'policy': {}}, set(), 'B-read', auth, None, lambda: NOW, NOW + 100)
    assert service._daemon._state.snapshot() == local.state.snapshot()
    storage = inputs[3]
    storage.chmod(0o755)
    try:
        with pytest.raises(ValueError, match='private and owned'):
            workflow_listener._scoped_service(
                inputs, scope, {'policy': {}}, set(), 'B-read', auth, None, lambda: NOW, NOW + 100)
    finally:
        storage.chmod(0o700)
    (inputs[3] / '.workflow-qualification').touch()
    with pytest.raises(ValueError, match='canonical managed state'):
        workflow_listener._scoped_inputs(document, scope, [], {})


@pytest.mark.integration
def test_read_probe_rejects_changed_sqlite_snapshot_before_serving(local, routing_bundle, tmp_path,
                                                                 tunnel_certificates, capsys):
    """A pinned local snapshot is required even in doctor mode, before any network use."""
    _, document, _ = _configuration('B-read', local, routing_bundle, tmp_path)
    trusted, adapter = tunnel_certificates
    cert, key = trusted
    leaf = ssl.PEM_cert_to_DER_cert(adapter[0].read_text())
    scope = document['scope']
    config = {
        'schema_version': 'jai-web-read-probe/1', 'profile': 'B-read',
        'deployment': {'schema_version': 'jai-web-deployment/1', 'auth_mode': PRIVATE_TUNNEL,
                       'exposure': 'private-tunnel', 'resource': 'https://127.0.0.1:8443/jai/mcp', 'port': 8443},
        'enrollment': {'subject': 'owner', 'tenant': 'tenant-a'},
        'pins': {'source': scope['source'], 'policy': scope['policy'], 'catalogue': scope['artifact'],
                 'state': sha256(local.state.snapshot()).hexdigest(), 'runtime': sha256(b'fixture').hexdigest()},
        'probe_until': NOW + 100, 'ir_directory': document['ir_directory'],
        'catalogue_directory': document['catalogue_directory'], 'state_directory': document['state_directory'],
        'tls_certificate': str(cert), 'tls_key': str(key),
        'tunnel': {'connection_id': 'synthetic-tunnel', 'access_boundary_sha256': sha256(b'fixture').hexdigest(),
                   'client_certificate': str(adapter[0]), 'client_certificate_sha256': sha256(leaf).hexdigest()},
    }
    path = tmp_path / 'probe.json'
    path.touch(mode=0o600)
    path.write_text(json.dumps(config))
    assert read_probe.main(['doctor', '--config', str(path)], clock=lambda: NOW) == 0
    assert 'B_READ_DOCTOR_OK' in capsys.readouterr().out
    config['pins']['state'] = '0' * 64
    path.write_text(json.dumps(config))
    with pytest.raises(ValueError, match='fixture state pin mismatch'):
        read_probe._listener(path, None, clock=lambda: NOW, approved_edge=False)
    assert read_probe.main(['doctor', '--config', str(path)], clock=lambda: NOW) == 2
