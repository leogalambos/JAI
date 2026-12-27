# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
# https://www.egothor.org
"""Small, offline regressions for homepage source URLs and release tag rules."""
from __future__ import annotations

import hashlib
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]


import hooks.jai_repository_links as links
import scripts.validate_release_tag as tags


def test_reviewed_source_digest_binds_public_bytes_and_mode(tmp_path, monkeypatch):
    """Keep the review record outside its own digest and detect changes to public sources."""
    import scripts.prepare_release as release

    source = tmp_path / 'example.py'
    source.write_bytes(b'original')
    source.chmod(0o600)
    listing = ('example.py\0' + release.QUALIFICATION + '\0example.py\0').encode()
    monkeypatch.setattr(release.subprocess, 'check_output', lambda *args, **kwargs: listing)
    digest = release.reviewed_source_digest(tmp_path)
    expected = {'example.py': {'sha256': hashlib.sha256(b'original').hexdigest(), 'executable': False}}
    assert digest == hashlib.sha256(release._json_bytes(expected)).hexdigest()
    source.chmod(0o700)
    assert release.reviewed_source_digest(tmp_path) != digest
    source.chmod(0o600)
    source.write_bytes(b'changed')
    assert release.reviewed_source_digest(tmp_path) != digest


class SourceHomeCtaTests(unittest.TestCase):
    def test_homepage_urls_preserve_source_links_and_current_entry_routes(self):
        raw = (ROOT / 'docs/index.md').read_text(encoding='utf-8')
        self.assertIn('ai-home-actions-v31', raw)
        self.assertIn('Download JAI', raw)
        repository_href = 'href="https://github.com/__JAI_GITHUB_REPOSITORY__"'
        self.assertEqual(raw.count(repository_href), 1)
        rendered = links.expand_homepage(raw, 'some-owner/JAI')
        self.assertIn('href="https://github.com/some-owner/JAI/releases"', rendered)
        self.assertIn('href="https://github.com/some-owner/JAI"', rendered)
        self.assertNotIn('__JAI_GITHUB_', rendered)
        self.assertIn('href="getting-started/deployment-options/"', rendered)
        # The contextual homepage introduced in 51c4ded routes through the role,
        # workflow and layered cards, with human authority explained separately.
        for route in ('reference/roles/', 'reference/workflows/',
                      'using/layered-engagement/', 'operations/human-authority/'):
            with self.subTest(route=route):
                self.assertIn('href="' + route + '"', rendered)

    def test_strictly_rejects_invalid_repository_values(self):
        raw = (ROOT / 'docs/index.md').read_text(encoding='utf-8')
        for bad in ('owner', 'owner/repo/evil', 'owner/" onclick="x()'):
            with self.subTest(value=bad), self.assertRaises(ValueError):
                links.expand_homepage(raw, bad)

    def test_requires_both_explicit_source_links(self):
        raw = (ROOT / 'docs/index.md').read_text(encoding='utf-8')
        for url in ('https://github.com/__JAI_GITHUB_REPOSITORY__/releases',
                    'https://github.com/__JAI_GITHUB_REPOSITORY__'):
            with self.subTest(url=url), self.assertRaisesRegex(ValueError, 'exactly one'):
                links.expand_homepage(raw.replace('href="'+url+'"', 'href=""'), 'owner/JAI')

    def test_github_actions_repo_context(self):
        with patch.object(links, 'repository_from_remote', return_value=None):
            self.assertEqual(links.resolved_repository(ROOT, {'GITHUB_REPOSITORY': 'team/JAI'}), 'team/JAI')
            with self.assertRaisesRegex(ValueError, 'unknown'):
                links.resolved_repository(ROOT, {})


class ReleaseTagTests(unittest.TestCase):
    def test_tag_matches_authoritative_source_version(self):
        version = (ROOT / 'VERSION').read_text(encoding='utf-8').strip()
        self.assertEqual(tags.version_for_tag(ROOT, f'release@{version}'), version)
        yy, mm, vv = version.split('.')
        other = f'release@{yy}.{mm}.{int(vv) + 1}'
        with self.assertRaisesRegex(ValueError, 'does not match source VERSION'):
            tags.version_for_tag(ROOT, other)

    def test_mkdocs_version_token_expands_from_version_file(self):
        raw = (ROOT / 'docs/runtime-reference/current-help.md').read_text()
        self.assertIn(links.PRODUCT_VERSION_TOKEN, raw)
        fake_page = type('Page', (), {'file': type('File', (), {'src_uri': 'runtime-reference/current-help.md'})()})()
        text = links.on_page_markdown(raw, page=fake_page, config=None, files=None)
        self.assertNotIn(links.PRODUCT_VERSION_TOKEN, text)
        self.assertIn((ROOT / 'VERSION').read_text().strip(), text)

    def test_invalid_versions_fail_closed(self):
        version = (ROOT / 'VERSION').read_text(encoding='utf-8').strip()
        yy, mm, vv = version.split('.')
        other = f'{yy}.{mm}.{int(vv) + 1}'
        for bad in (f'v{version}', f'release@{yy}.13.{vv}',
                    f'release@{version}-rc1',
                    f'release@{version}/evil'):
            with self.subTest(tag=bad), self.assertRaises(ValueError):
                tags.version_for_tag(ROOT, bad)


class SabsaDraftDownloadTests(unittest.TestCase):
    def test_platform_filenames_render_from_current_version_without_asset_links(self):
        version = (ROOT / 'VERSION').read_text().strip()
        expected = links.render_sabsa_draft_packages(ROOT)
        for platform in ('chatgpt', 'claude'):
            self.assertIn(f'`jai-sabsa-draft-{version}-development-{platform}.zip`', expected)
            self.assertIn(f'`jai-sabsa-draft-{version}-{platform}.zip`', expected)
        self.assertNotIn('releases/download', expected)
        self.assertNotIn('copilot.zip', expected)

        raw = (ROOT / 'docs/getting-started/jai-sabsa-draft.md').read_text()
        fake_page = type('Page', (), {'file': type('File', (), {'src_uri': 'getting-started/jai-sabsa-draft.md'})()})()
        rendered = links.on_page_markdown(raw, page=fake_page, config=None, files=None)
        self.assertIn(expected, rendered)
        self.assertNotIn(links.SABSA_DRAFT_PACKAGES_TOKEN, rendered)

    def test_source_version_changes_both_formats_and_invalid_versions_are_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            naming = root / '.ai/setup/web/distribution_naming.py'
            naming.parent.mkdir(parents=True)
            naming.write_bytes((ROOT / '.ai/setup/web/distribution_naming.py').read_bytes())
            (root / 'VERSION').write_text('27.01.10\n')
            rendered = links.render_sabsa_draft_packages(root)
            self.assertIn('jai-sabsa-draft-27.01.10-development-chatgpt.zip', rendered)
            self.assertIn('jai-sabsa-draft-27.01.10-claude.zip', rendered)
            (root / 'VERSION').write_text('27.13.10\n')
            with self.assertRaises(ValueError):
                links.render_sabsa_draft_packages(root)


class ChatGPTDistributionFilenameTests(unittest.TestCase):
    def test_source_and_historical_filenames_render_without_asset_links(self):
        version = (ROOT / 'VERSION').read_text().strip()
        expected = links.render_chatgpt_distribution_packages(ROOT)
        for product in ('jai-lite-complete', 'jai-read-only', 'jai-read-only-mcp',
                        'jai-persistent-workflow-management', 'jai-governed-workflow-execution'):
            self.assertIn(f'`{product}-{version}-chatgpt.zip`', expected)
        for legacy in ('jai-chatgpt-lite', 'jai-chatgpt-read-only', 'jai-chatgpt-mcp',
                       'jai-persistent-workflow-management', 'jai-governed-workflow-execution'):
            self.assertIn(f'`{legacy}-26.12.5.zip`', expected)
        self.assertIn('`jai-governed-workflow-execution-26.12.4-preview-chatgpt.zip`', expected)
        self.assertIn('`jai-governed-workflow-execution-preview-26.12.4.zip`', expected)
        self.assertNotIn('releases/download', expected)
        raw = (ROOT / 'docs/reference/versioning.md').read_text()
        page = type('Page', (), {'file': type('File', (), {'src_uri': 'reference/versioning.md'})()})()
        rendered = links.on_page_markdown(raw, page=page, config=None, files=None)
        self.assertIn(expected, rendered)
        self.assertNotIn(links.CHATGPT_DISTRIBUTION_PACKAGES_TOKEN, rendered)

    def test_source_version_changes_current_names_only_and_rejects_malformed_version(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            naming = root / '.ai/setup/web/distribution_naming.py'
            naming.parent.mkdir(parents=True)
            naming.write_bytes((ROOT / '.ai/setup/web/distribution_naming.py').read_bytes())
            (root / 'VERSION').write_text('27.01.10\n')
            rendered = links.render_chatgpt_distribution_packages(root)
            self.assertIn('jai-lite-complete-27.01.10-chatgpt.zip', rendered)
            self.assertIn('jai-chatgpt-lite-26.12.5.zip', rendered)
            self.assertIn('jai-governed-workflow-execution-26.12.4-preview-chatgpt.zip', rendered)
            self.assertNotIn('27.01.10-preview-chatgpt.zip', rendered)
            (root / 'VERSION').write_text('27.13.10\n')
            with self.assertRaises(ValueError):
                links.render_chatgpt_distribution_packages(root)


if __name__ == '__main__':
    unittest.main()
