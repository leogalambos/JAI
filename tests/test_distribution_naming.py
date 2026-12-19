# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Verify the shared portable platform-specific filename contract."""

from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / '.ai/setup/web'))

from distribution_naming import distribution_filename, distribution_version, main, platform_archive_name, platform_stem


@pytest.mark.parametrize(('product', 'version', 'platform', 'module', 'status', 'expected'), [
    ('jai-sabsa-draft', '26.12.5', 'chatgpt', None, 'development',
     'jai-sabsa-draft-26.12.5-development-chatgpt'),
    ('jai-sabsa-draft', '26.12.5', 'claude', None, None, 'jai-sabsa-draft-26.12.5-claude'),
    ('jai-lite-modular', '26.12.5', 'copilot', 'architecture', None,
     'jai-lite-modular-architecture-26.12.5-copilot'),
    ('jai-lite-agent', '26.12.5', 'copilot', 'architecture', None,
     'jai-lite-agent-architecture-26.12.5-copilot'),
    ('a', '00.01.0', 'b', 'c', 'd', 'a-c-00.01.0-d-b'),
])
def test_platform_names(product, version, platform, module, status, expected):
    assert platform_stem(product, version, platform, module=module, status=status) == expected
    assert platform_archive_name(product, version, platform, module=module, status=status) == expected + '.zip'


@pytest.mark.parametrize(('product', 'version', 'platform', 'module', 'status'), [
    ('../product', '26.12.5', 'chatgpt', None, None),
    ('product', '26.13.5', 'chatgpt', None, None),
    ('product', '26.12.5', 'chat-gpt', None, None),
    ('product', '26.12.5', '', None, None),
    ('product', '26.12.5', 'chatgpt', '', None),
    ('product', '26.12.5', 'chatgpt', None, 'foo.zip'),
])
def test_platform_name_rejects_malformed_components(product, version, platform, module, status):
    with pytest.raises(ValueError, match='filename component'):
        platform_stem(product, version, platform, module=module, status=status)
    with pytest.raises(ValueError, match='filename component'):
        platform_archive_name(product, version, platform, module=module, status=status)


@pytest.mark.parametrize(('family', 'current', 'historical'), [
    ('lite-complete', 'jai-lite-complete-26.12.5-chatgpt.zip', 'jai-chatgpt-lite-26.12.5.zip'),
    ('read-only', 'jai-read-only-26.12.5-chatgpt.zip', 'jai-chatgpt-read-only-26.12.5.zip'),
    ('read-only-mcp', 'jai-read-only-mcp-26.12.5-chatgpt.zip', 'jai-chatgpt-mcp-26.12.5.zip'),
    ('persistent-workflow-management', 'jai-persistent-workflow-management-26.12.5-chatgpt.zip',
     'jai-persistent-workflow-management-26.12.5.zip'),
    ('governed-workflow-execution', 'jai-governed-workflow-execution-26.12.5-chatgpt.zip',
     'jai-governed-workflow-execution-26.12.5.zip'),
    ('governed-workflow-execution-preview', 'jai-governed-workflow-execution-26.12.5-preview-chatgpt.zip',
     'jai-governed-workflow-execution-preview-26.12.5.zip'),
])
def test_distribution_filename_contract(family, current, historical):
    assert distribution_filename(family, '26.12.5') == current
    assert distribution_filename(family, '26.12.5', legacy=True) == historical
    assert distribution_version(family, current, allow_legacy=False) == '26.12.5'
    assert distribution_version(family, historical) == '26.12.5'
    assert distribution_version(family, historical, allow_legacy=False) is None
    assert distribution_version(family, '../' + current) is None
    assert distribution_version(family, current.replace('26.12.5', '26.13.5')) is None
    assert distribution_version(family, current.replace('-chatgpt', '-claude')) is None


def test_distribution_filename_rejects_other_families_and_invalid_versions():
    with pytest.raises(ValueError, match='unknown platform distribution family'):
        distribution_filename('universal', '26.12.5')
    with pytest.raises(ValueError, match='unknown platform distribution family'):
        distribution_version('universal', 'ai-it-house-universal-26.12.5.zip')
    with pytest.raises(ValueError, match='filename component'):
        distribution_filename('lite-complete', '26.13.5', legacy=True)
    assert distribution_version('read-only', 'jai-read-only-mcp-26.12.5-chatgpt.zip') is None
    assert distribution_version('read-only-mcp', 'jai-read-only-26.12.5-chatgpt.zip') is None


def test_filename_cli(capsys):
    main(['lite-complete', '26.12.5'])
    assert capsys.readouterr().out == 'jai-lite-complete-26.12.5-chatgpt.zip\n'
