# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
# https://www.egothor.org
"""Render canonical homepage navigation and resolve source-authored release URLs.

Navigation comes from the same resolved MkDocs tree as the Material sidebar
and page footers. All substitutions happen before Markdown is rendered.

GitHub supplies GITHUB_REPOSITORY for Pages and PR workflows. For a local
clone the origin remote is sufficient; an unpacked ZIP needs an explicit
JAI_GITHUB_REPOSITORY=owner/repository setting. Fail closed on missing identity.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from html import escape
from pathlib import Path
from urllib.parse import urlsplit

from mkdocs.utils import get_relative_url

REPO = re.compile(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+\Z")
REPOSITORY_TOKEN = "__JAI_GITHUB_REPOSITORY__"
PRODUCT_VERSION_TOKEN = "{{ JAI_VERSION }}"
PRODUCT_VERSION_RE = re.compile(r"[0-9]{2}\.(?:0[1-9]|1[0-2])\.[0-9]+\Z")
RELEASE_INVENTORY_TOKEN = "{{ JAI_RELEASE_INVENTORY }}"
HOME_NAV_TOKEN = "<!-- JAI_CANONICAL_NAVIGATION -->"
HOME_DEMOS_TOKEN = "<!-- JAI_HOME_DEMONSTRATIONS -->"
_navigation = None


def on_config(config):
    """Expose the authoritative source version to sitewide documentation chrome.

    Args:
        config: Mutable MkDocs configuration; existing extra metadata is preserved.
    Returns:
        The same configuration with jai_product_version read from root VERSION.
        This identifies source documentation, not an observed published release.
    Raises:
        OSError, ValueError: Root VERSION is unavailable or malformed.
    """
    root = Path(__file__).resolve().parents[1]
    version = (root / 'VERSION').read_text(encoding='utf-8').strip()
    if not PRODUCT_VERSION_RE.fullmatch(version):
        raise ValueError('invalid authoritative product VERSION')
    config.setdefault('extra', {})['jai_product_version'] = version
    return config


def on_nav(nav, *, config, files):
    """Retain the resolved MkDocs navigation for this build and return it unchanged.

    Args:
        nav: MkDocs Navigation built from the canonical configuration.
        config: MkDocs configuration (unused).
        files: MkDocs file collection (unused).

    Returns:
        The original navigation object; no pages or links are added.
    """
    global _navigation
    _navigation = nav
    return nav


def render_navigation(nav, page) -> str:
    """Render the canonical MkDocs tree as accessible, collapsible homepage HTML.

    Args:
        nav: Resolved MkDocs Navigation, including sections, pages and links.
        page: Current MkDocs page; its output URL is the relative-link base.

    Returns:
        Escaped HTML with current-page state and native disclosure controls.
        Only ancestors of the current page start expanded.

    Raises:
        ValueError: A link uses a non-web URI scheme.
    """
    def contains_current(item):
        children = getattr(item, "children", None) or ()
        return item is page or any(contains_current(child) for child in children)

    def render(items):
        result = ['<ul class="ai-canonical-nav-list">']
        for item in items:
            title = escape(str(item.title))
            children = getattr(item, "children", None) or ()
            if children:
                # Expand the active path only; a landing page must not force an
                # unrelated catalogue open or depend on section order.
                opened = contains_current(item)
                result.append(f'<li><details{" open" if opened else ""}><summary>{title}</summary>')
                result.append(render(children))
                result.append('</details></li>')
            else:
                url = str(item.url)
                scheme = urlsplit(url).scheme.lower()
                if scheme and scheme not in {"http", "https", "mailto"}:
                    raise ValueError(f"Unsupported navigation URL scheme: {scheme}")
                href = url if scheme or url.startswith(("/", "#")) else get_relative_url(url, page.url)
                current = ' class="active" aria-current="page"' if item is page else ''
                result.append(f'<li><a{current} href="{escape(href, quote=True)}">{title}</a></li>')
        result.append('</ul>')
        return ''.join(result)

    return render(nav.items)


def repository_from_remote(root: Path) -> str | None:
    """Read origin from a local checkout, without contacting GitHub."""
    try:
        raw = subprocess.run(
            ["git", "-C", str(root), "remote", "get-url", "origin"],
            capture_output=True,
            text=True,
            timeout=5,
            check=True,
        ).stdout.strip()
    except (OSError, subprocess.CalledProcessError, subprocess.TimeoutExpired):
        return None
    m = re.fullmatch(r"(?:https://github\.com/|git@github\.com:)([^\s]+?)(?:\.git)?/?", raw)
    return m.group(1) if m else None


def resolved_repository(root: Path, env: dict[str, str] | None = None) -> str:
    """Find an unambiguous OWNER/REPO value; refuse invalid substitutions."""
    vars = os.environ if env is None else env
    repo = vars.get("JAI_GITHUB_REPOSITORY") or vars.get("GITHUB_REPOSITORY")
    if not repo:
        repo = repository_from_remote(root)
    if not repo or not REPO.fullmatch(repo):
        raise ValueError(
            "JAI repository identity unknown. Set JAI_GITHUB_REPOSITORY=OWNER/JAI "
            "for a local MkDocs build, or use GitHub Actions (GITHUB_REPOSITORY)."
        )
    return repo


def expand_homepage(markdown: str, repository: str) -> str:
    """The CTA markup is part of docs/index.md; only its href values vary."""
    if not REPO.fullmatch(repository):
        raise ValueError("Invalid OWNER/REPO repository identity")
    # Keep URLs recognisably external for the existing docs_contract.py
    # 404/link validator, which examines unrendered Markdown source.
    expected = (
        f'href="https://github.com/{REPOSITORY_TOKEN}"',
        f'href="https://github.com/{REPOSITORY_TOKEN}/releases"',
    )
    for source in expected:
        if markdown.count(source) != 1:
            raise ValueError(f"Expected exactly one source-authored homepage URL: {source}")
    return markdown.replace(REPOSITORY_TOKEN, repository)


def render_release_inventory(root: Path) -> str:
    """Render release counts and agent IDs from the generated canonical manifest.

    Args:
        root: Checkout root containing VERSION and the runtime release manifest.

    Returns:
        Markdown tables of registered inventory counts and exact agent identifiers.

    Raises:
        ValueError: Manifest identity, counts or enumerated membership is invalid.
        OSError: Authoritative release files cannot be read.
    """
    manifest = json.loads((root / ".ai/runtime/_meta/release-manifest.json").read_text(encoding="utf-8"))
    if not isinstance(manifest, dict) or manifest.get("release") != (root / "VERSION").read_text(encoding="utf-8").strip():
        raise ValueError("Inventory manifest does not match authoritative VERSION")
    labels = {
        "roles": "Role definitions", "agents": "Agent procedures",
        "skills": "Shared skills", "workflows": "Enterprise workflow chains",
        "artifact_types": "Artifact types", "schemas": "Registered schemas",
        "renderers": "Renderer entries",
        "provider_adapters": "Provider adapters",
    }
    counts = manifest.get("counts")
    if not isinstance(counts, dict) or any(type(counts.get(key)) is not int or counts[key] < 0 for key in labels):
        raise ValueError("Inventory requires non-negative integer counts")
    for key in ("agents", "skills", "renderers", "provider_adapters"):
        values = manifest.get(key)
        if not isinstance(values, list) or any(not isinstance(value, str) or not value for value in values):
            raise ValueError(f"Invalid inventory membership: {key}")
        if len(values) != counts[key] or len(set(values)) != len(values):
            raise ValueError(f"Inventory count/membership mismatch: {key}")
    if any(not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", name) for name in manifest["agents"]):
        raise ValueError("Invalid inventory agent identifier")
    rows = ["| Component | Registered count |", "| --- | ---: |"]
    rows.extend(f"| {label} | {counts[key]} |" for key, label in labels.items())
    rows.extend(["", "## Registered agent procedures", "", "| Agent identifier |", "| --- |"])
    rows.extend(f"| `{name}` |" for name in manifest["agents"])
    return "\n".join(rows)


def _role_inventory(root, *, packaged=False):
    manifest = {}
    projection = root / '.ai/setup/role-projection.json'
    if packaged and projection.is_file():
        registry = json.loads(projection.read_text(encoding='utf-8'))['runtime']['roles.json']
    elif not packaged and (root / '.ai/role-library').is_dir():
        sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
        try:
            from tools.compose_role_library import compose
            composition = compose(root)
        finally:
            sys.path.pop(0)
        registry, manifest = composition.registry, composition.manifest['roles']
    else:
        registry = json.loads((root / '.ai/runtime/roles.json').read_text(encoding='utf-8'))
    roles = registry.get("roles")
    if (not isinstance(roles, list) or registry.get("count") != len(roles)
            or any(not isinstance(role, dict) or not isinstance(role.get("slug"), str)
                   or not isinstance(role.get("skill"), str)
                   or not role["skill"].startswith("it-roles-") for role in roles)
            or len({role["slug"] for role in roles}) != len(roles)):
        raise ValueError("Invalid canonical role coverage")
    return registry, manifest


def render_role_coverage(root: Path, *, packaged: bool = False) -> str:
    """Return role and domain coverage for the selected inventory.

    Args:
        root: Checkout containing the maintained role library or runtime registry.
        packaged: Use the distributed runtime registry.
    Returns:
        Plain English role and domain counts.
    Raises:
        ValueError: Count, role identity or skill-domain metadata is invalid.
        OSError: Canonical source cannot be read.
    """
    registry, _ = _role_inventory(root, packaged=packaged)
    roles = registry['roles']
    return f"{len(roles)} IS/IT roles across {len({role['skill'] for role in roles})} domains"


def render_specialization_coverage(root: Path) -> str:
    """Count product specializations in the composed source catalogue.

    Args:
        root: Checkout containing the maintained role library or runtime registry.
    Returns:
        The source specialization count, or zero for a runtime-only checkout.
    Raises:
        ValueError: The composed role library or runtime registry is invalid.
        OSError: A canonical source cannot be read.
    """
    _, manifest = _role_inventory(root)
    count = sum(bool(entry.get('professional_parent')) for entry in manifest.values())
    return f"{count} source {'specialization' if count == 1 else 'specializations'}"


def _specialization_rows(root):
    registry, manifest = _role_inventory(root)
    roles = {row['slug']: row for row in registry['roles']}
    return [(roles[slug], entry, roles[entry['professional_parent']])
            for slug, entry in sorted(manifest.items(), key=lambda item: roles[item[0]]['name'].casefold())
            if entry.get('professional_parent')]


def render_specializations(root: Path) -> str:
    """Render the catalogue index and links to the separate specialization chapter.

    Args:
        root: Checkout containing the role library and canonical registry.
    Returns:
        Markdown table with a profile and inherited output contract link for each specialist.
    """
    rows = ['| Specialization | Exact slug | Professional base | Product facet | Assignment mission |',
            '| --- | --- | --- | --- | --- |']
    for role, entry, base in _specialization_rows(root):
        slug = role['slug']
        facets = ', '.join(entry.get('facets', {}).get('product', []))
        label = escape(role['name']).replace('|', '&#124;')
        base_label = escape(base['name']).replace('|', '&#124;')
        mission = escape(role['mission']).replace('|', '&#124;')
        anchor = entry['legacy_anchor']
        rows.append(f"| [{label}](product-specializations.md#{slug}) | `{slug}` | "
                    f"[{base_label}](output-contracts/role-{anchor}.md) | {facets} | {mission} |")
    return '\n'.join(rows)


def render_specialization_profiles(root: Path) -> str:
    """Render publicly maintained specialist scope, practices and evidence.

    Args:
        root: Checkout containing the validated composition sources.
    Returns:
        Markdown profiles covering every composed specialist.
    Raises:
        OSError or ValueError: A canonical source could not be read or composed.
    """
    from yaml import safe_load

    profiles, modules = [], {}
    for role, entry, base in _specialization_rows(root):
        label, slug = escape(role['name']), role['slug']
        anchor = entry['legacy_anchor']
        base_link = f'[{escape(base["name"])}](base-role-profiles/{base["slug"]}.md)'
        output_link = f'[Inherited output contracts](output-contracts/role-{anchor}.md)'
        portrait = role['skill'].removeprefix('it-roles-')
        profiles.extend([f'## {label} {{ #{slug} }}', '',
                         f'![](../assets/images/role-portraits/{portrait}.webp)'
                         '{ .ai-role-portrait loading=lazy width=288 height=288 }', '',
                         escape(role['mission']), '',
                         f'**Professional base** · {base_link} · {output_link}', ''])
        for scope in entry['scope']:
            profiles.extend([escape(scope), ''])
        for module in entry['modules']:
            source_path = module['source_path']
            if source_path not in modules:
                path = root / '.ai/role-library' / source_path
                modules[source_path] = safe_load(path.read_text(encoding='utf-8'))
            knowledge = modules[source_path]
            profiles.extend([f'### {escape(knowledge["title"])}', '', escape(knowledge['applicability']), ''])
            for section in knowledge['sections']:
                subject = section['id'].replace('-', ' ').capitalize()
                source = knowledge['sources'][section['source']]
                link = source.get('url')
                authority = f' [{escape(source["title"])}]({link})' if link else ''
                if section['delivery'] == 'required':
                    profiles.extend([f'**{subject}.** {escape(section["text"])}{authority}', ''])
                else:
                    profiles.extend([f'**{subject}.** {escape(section["read_when"])}', ''])
                    reference = (root / '.ai/role-library' / source_path).parent / section['reference']
                    notes = re.sub(r'(?m)^#+ (.+)$', r'**\1**', reference.read_text(encoding='utf-8'))
                    profiles.extend([notes.strip(), ''])
                if section['applicability'] != knowledge['applicability']:
                    profiles.extend([f'Applies to {escape(section["applicability"])}', ''])
                profiles.extend([f'Excluded scope · {escape(section["exclusions"])}', ''])
        for group, items in entry.get('obligations', {}).items():
            if items:
                profiles.extend([f'### Additional {group}', '',
                                 *(f'- {escape(value)}' for value in items.values()), ''])
    return '\n'.join(profiles)


def render_workflow_coverage(root: Path, *, handoffs=False, paths=False) -> str:
    """Render homepage workflow coverage from the canonical catalogue.

    Args:
        root: Checkout containing .ai/runtime/workflows.json.
        handoffs: Render the number of registered handoffs.
        paths: Render the number of registered operating paths.
    Returns:
        The count of chains, handoffs or operating paths.
    Raises:
        ValueError: Count or workflow identities are malformed or inconsistent.
        OSError: The canonical registry cannot be read.
    """
    registry = json.loads((root / '.ai/runtime/workflows.json').read_text(encoding='utf-8'))
    if not isinstance(registry, dict):
        raise ValueError('Invalid canonical workflow coverage')
    workflows = registry.get('workflows')
    if (not isinstance(workflows, list) or type(registry.get('count')) is not int
            or registry['count'] != len(workflows)
            or any(not isinstance(row, dict) or not isinstance(row.get('key'), str)
                   or not row['key'].strip() for row in workflows)
            or len({row['key'] for row in workflows}) != len(workflows)):
        raise ValueError('Invalid canonical workflow coverage')
    if paths:
        count = sum(len(row['operating_profile']['paths']) for row in workflows)
        return f"{count} operating {'path' if count == 1 else 'paths'}"
    if handoffs:
        steps = [row.get('steps') for row in workflows]
        if any(not isinstance(items, list) for items in steps):
            raise ValueError('Invalid canonical workflow handoff coverage')
        count = sum(map(len, steps))
        return f"{count} registered {'handoff' if count == 1 else 'handoffs'}"
    return f"{len(workflows)} enterprise workflow {'chain' if len(workflows) == 1 else 'chains'}"


def render_discipline_coverage(root: Path) -> str:
    """Render current domain counts and representative names from canonical roles.

    Args:
        root: Checkout containing the canonical runtime roles.json registry.
    Returns:
        Markdown table with one row per skill domain and up to four role names.
    Raises:
        ValueError: Registry identity, domain labels or role names are invalid.
        OSError: The registry cannot be read.
    """
    registry, _ = _role_inventory(root)
    roles = registry['roles']
    domains = {}
    for role in roles:
        label, name = role.get('category'), role.get('name')
        if any(not isinstance(value, str) or not value.strip() or '\n' in value or '\r' in value
               for value in (label, name)):
            raise ValueError('Invalid canonical discipline label or role name')
        domain = domains.setdefault(role['skill'], {'label': label, 'names': []})
        if domain['label'] != label:
            raise ValueError('Inconsistent canonical discipline label')
        domain['names'].append(name)
    rows = ['| Discipline | Roles | Representative roles |', '| --- | ---: | --- |']
    for domain in sorted(domains.values(), key=lambda item: item['label']):
        label = escape(domain['label']).replace('|', '&#124;')
        names = ', '.join(escape(name).replace('|', '&#124;') for name in domain['names'][:4])
        rows.append(f"| {label} | {len(domain['names'])} | {names} |")
    return '\n'.join(rows)


def render_schema_count(root: Path) -> str:
    """Return the registered schema count for the authoritative current release.

    Args:
        root: Checkout containing VERSION and the generated release manifest.
    Returns:
        Non-negative schema count as decimal text for Markdown substitution.
    Raises:
        ValueError: Manifest identity or schema count is invalid.
        OSError: Authoritative release files cannot be read.
    """
    manifest = json.loads((root / '.ai/runtime/_meta/release-manifest.json').read_text(encoding='utf-8'))
    if not isinstance(manifest, dict) or manifest.get('release') != (root / 'VERSION').read_text(encoding='utf-8').strip():
        raise ValueError('Schema manifest does not match authoritative VERSION')
    counts = manifest.get('counts')
    if not isinstance(counts, dict) or type(counts.get('schemas')) is not int or counts['schemas'] < 0:
        raise ValueError('Invalid registered schema count')
    return str(counts['schemas'])


def render_home_demonstrations(root: Path) -> str:
    """Render the home demo strip from the public demonstration catalogue.

    Args:
        root: Repository containing the documentation source.
    Returns:
        An HTML section with direct links and the first group visible by default.
    Raises:
        OSError, ValueError: The catalogue cannot be read or a card is incomplete.
    """
    catalogue = (root / "docs/demonstrations/index.md").read_text(encoding="utf-8")
    sections = re.split(r"^## (.+)$", catalogue, flags=re.MULTILINE)
    card_pattern = re.compile(
        r"^- !\[\]\((\.\./assets/images/demonstrations/[a-z0-9-]+\.webp)\)[^\n]*\n\n"
        r" {4}\*\*\[([^\n]+)\]\(([a-z0-9-]+)/index\.md\)\*\*$",
        flags=re.MULTILINE,
    )
    buttons, panels, names = [], [], set()
    for index, (category, body) in enumerate(zip(sections[1::2], sections[2::2], strict=True)):
        cards = card_pattern.findall(body)
        if not cards or len(cards) != len(re.findall(r"^ {4}\*\*\[", body, re.MULTILINE)):
            raise ValueError(f"Incomplete demonstration catalogue group: {category}")
        panel_id = f"jai-demo-group-{index}"
        pressed = "true" if index == 0 else "false"
        buttons.append(
            f'<button type="button" aria-controls="{panel_id}" aria-pressed="{pressed}">'
            f'{escape(category)}</button>'
        )
        entries = []
        for photo, title, slug in cards:
            if slug in names:
                raise ValueError(f"Duplicate home demonstration: {slug}")
            names.add(slug)
            path = escape(photo.removeprefix("../"))
            name = escape(title)
            url = f"demonstrations/{slug}/"
            entries.append(
                f'<a class="jai-demo-run" href="{url}">'
                f'<img src="{path}" alt="" width="24" height="32" loading="lazy">'
                f'<span>{name}</span></a>'
            )
        hidden = " hidden" if index else ""
        panels.append(f'<div class="jai-demo-runs" id="{panel_id}"{hidden}>{"".join(entries)}</div>')
    if not names:
        raise ValueError("Homepage demonstration catalogue is empty")
    return (
        '<section class="jai-home-demo" aria-labelledby="jai-home-demo-title">'
        '<div class="jai-demo-header"><h2 id="jai-home-demo-title">Demo</h2>'
        f'<div class="jai-demo-topics" role="group" aria-label="Demo topics" hidden>{"".join(buttons)}</div>'
        f'<a class="jai-demo-catalogue" href="demonstrations/">All {len(names)} runs →</a></div>'
        f'{"".join(panels)}</section>'
    )


def on_page_markdown(markdown, *, page, config, files):
    """Expand release metadata, canonical navigation and the home demo strip.

    Args:
        markdown: Source Markdown for the current page.
        page: Current MkDocs page.
        config: MkDocs configuration (unused).
        files: MkDocs file collection (unused).

    Returns:
        Markdown with canonical release inventory and navigation substitutions.

    Raises:
        ValueError: Required homepage markup, navigation or release metadata is invalid.
    """
    root = Path(__file__).resolve().parents[1]
    if RELEASE_INVENTORY_TOKEN in markdown:
        markdown = markdown.replace(RELEASE_INVENTORY_TOKEN, render_release_inventory(root))
    if "{{ JAI_ROLE_COVERAGE }}" in markdown:
        markdown = markdown.replace("{{ JAI_ROLE_COVERAGE }}", render_role_coverage(root))
    if "{{ JAI_PACKAGED_ROLE_COVERAGE }}" in markdown:
        markdown = markdown.replace("{{ JAI_PACKAGED_ROLE_COVERAGE }}", render_role_coverage(root, packaged=True))
    if "{{ JAI_SPECIALIZATION_COVERAGE }}" in markdown:
        markdown = markdown.replace("{{ JAI_SPECIALIZATION_COVERAGE }}", render_specialization_coverage(root))
    if "{{ JAI_WORKFLOW_PATH_COVERAGE }}" in markdown:
        markdown = markdown.replace("{{ JAI_WORKFLOW_PATH_COVERAGE }}", render_workflow_coverage(root, paths=True))
    if "{{ JAI_WORKFLOW_COVERAGE }}" in markdown:
        markdown = markdown.replace("{{ JAI_WORKFLOW_COVERAGE }}", render_workflow_coverage(root))
    if "{{ JAI_WORKFLOW_HANDOFF_COVERAGE }}" in markdown:
        markdown = markdown.replace("{{ JAI_WORKFLOW_HANDOFF_COVERAGE }}", render_workflow_coverage(root, handoffs=True))
    if "{{ JAI_DISCIPLINE_COVERAGE }}" in markdown:
        markdown = markdown.replace("{{ JAI_DISCIPLINE_COVERAGE }}", render_discipline_coverage(root))
    if "{{ JAI_SPECIALIZATIONS }}" in markdown:
        markdown = markdown.replace("{{ JAI_SPECIALIZATIONS }}", render_specializations(root))
    if "{{ JAI_SPECIALIZATION_PROFILES }}" in markdown:
        markdown = markdown.replace("{{ JAI_SPECIALIZATION_PROFILES }}", render_specialization_profiles(root))
    if "{{ JAI_SCHEMA_COUNT }}" in markdown:
        markdown = markdown.replace("{{ JAI_SCHEMA_COUNT }}", render_schema_count(root))
    if '{{ JAI_SCOPE }}' in markdown:
        sys.path.insert(0,str(root/'.ai/runtime/tools'))
        from schema_resolver import release_scope
        markdown=markdown.replace('{{ JAI_SCOPE }}',release_scope(root)['scope'])
    if PRODUCT_VERSION_TOKEN in markdown:
        version = (root / "VERSION").read_text(encoding="utf-8").strip()
        if not PRODUCT_VERSION_RE.fullmatch(version):
            raise ValueError("invalid authoritative product VERSION")
        markdown = markdown.replace(PRODUCT_VERSION_TOKEN, version)
    if page.file.src_uri == "index.md":
        markdown = expand_homepage(markdown, resolved_repository(root))
        if markdown.count(HOME_NAV_TOKEN) != 1 or _navigation is None:
            raise ValueError("Homepage requires exactly one canonical navigation marker and a resolved MkDocs tree")
        markdown = markdown.replace(HOME_NAV_TOKEN, render_navigation(_navigation, page))
        if HOME_DEMOS_TOKEN in markdown:
            markdown = markdown.replace(HOME_DEMOS_TOKEN, render_home_demonstrations(root))
    return markdown
