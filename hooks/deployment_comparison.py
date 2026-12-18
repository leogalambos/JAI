# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Render deployment control comparisons from canonical operation ceilings."""

from pathlib import Path
import sys

_ROOT = Path(__file__).resolve().parents[1]
_PAGE = "getting-started/deployment-options.md"
_MARKER = "{{ JAI_DEPLOYMENT_CONTROLS }}"
_VARIANT_COUNT = "{{ JAI_DEPLOYMENT_VARIANT_COUNT }}"
_CARRIER_COUNT = "{{ JAI_EXECUTION_CARRIER_COUNT }}"
# Public product names map to the canonical assurance profiles. Native setup
# has its own runtime contracts and is described explicitly below.
_PRODUCTS = (
    ("JAI Lite Complete", "A"),
    ("JAI Lite Modular", "A"),
    ("JAI with read-only access (MCP)", "B-read"),
    ("JAI Persistent Workflow Management", "B0"),
    ("JAI SABSA Draft", "C"),
    ("JAI Governed Workflow Execution", "B1"),
)


def _controls(profile, operations):
    durable = "persistence-recovery" in profile["required_capabilities"]
    checkpoint = {"draft_checkpoint_import", "draft_checkpoint_export"} <= operations
    native = "jai_dispatch" in operations and "context-isolation" in profile["required_capabilities"]
    references = "read_reference" in operations
    drafting = "draft" in operations
    catalogue = {"jai_route", "jai_get_contract"} <= operations
    independent = "admit_independent_review" in operations and "reviewer-enforcement" in profile["required_capabilities"]
    read = "jai_get_status" in operations
    verify = "jai_verify" in operations
    authority = {"jai_submit_receipt", "apply_authority"} <= operations
    formal = {"accept", "release"} <= operations
    persistence = (
        "Durable governed jobs and records on host for the selected carrier. Portable source evidence." if native else
        "Durable drafts on host across restarts. Stored state stays with the approved service." if durable else
        "Portable JSON draft checkpoint across sessions or providers." if checkpoint else
        "Inspect approved existing state. No checkpoint writing." if read else
        "Save chat drafts manually. Provider controls chat history."
    )
    sabsa = (
        "Native governed assignments and handoffs, subject to deployment admission." if native else
        "36 canonical cells, draft criteria, review and dependencies." if checkpoint else
        "Connected draft management." if durable else
        "Read available architecture records." if read else
        "Professional architecture advice and ordinary drafts."
    )
    isolation = (
        "Assignment-specific isolated contexts using Codex (default), Claude Code, OpenAI API or Anthropic API "
        "(development routes require qualification)." if native else
        "Shared chat context with server-scoped draft and read authorization." if durable else
        "Shared chat context with server-scoped read authorization." if read else
        "Shared chat context."
    )
    review = (
        "Independent author/reviewer assignments under the selected execution carrier." if independent else
        "Inspect existing review records where permitted." if read and not durable else
        "Advisory review only."
    )
    human = (
        "Verify signed lifecycle, acceptance and release decisions under separate purposes." if formal and authority else
        "Verify and relay signed native lifecycle decisions for enrolled engagements." if authority else
        "Inspect permitted authority records." if read else
        "Unsigned advisory decisions."
    )
    audit = (
        "Durable governed job evidence and native Fabric lifecycle history." if native and verify else
        "Recorded draft state and repeatable integrity checks; applicable signed lifecycle updates." if durable and verify else
        "Read authorised records and integrity results." if verify else
        "Draft provenance and checkpoint integrity aid; no Fabric lifecycle record." if checkpoint else
        "User-saved drafts; no Fabric lifecycle record."
    )
    advice = (
        "Governed specialist assignments through the selected carrier." if native else
        "Professional guidance using authorized catalogue lookups and durable drafts." if catalogue and durable and drafting else
        "Professional guidance using authorized catalogue lookups." if catalogue else
        "Structured advisory security architecture drafting." if checkpoint and drafting else
        "Chat advice and drafts using packaged references." if references and drafting else
        "Packaged reference access." if references else
        "Draft guidance." if drafting else "Professional advisory capability unavailable."
    )
    return persistence, sabsa, isolation, review, human, audit, advice


def _table(title, headers, rows):
    return "\n".join([f"### {title}", "", "| Product | " + " | ".join(headers) + " |",
                      "| --- | " + " | ".join("---" for _ in headers) + " |",
                      *("| " + " | ".join(row) + " |" for row in rows)])


def render_controls(matrix):
    """Return mobile-width Markdown comparisons from a canonical profile matrix.

    Args:
        matrix: JSON-ready result of assurance.profiles.profile_matrix().
    Returns:
        Tables describing professional guidance, persistence, security architecture,
        review and authority boundaries using public product names.
    Raises:
        KeyError: A required canonical profile is unavailable.
    """
    rows = []
    for name, identifier in _PRODUCTS:
        profile = matrix["profiles"][identifier]
        rows.append((name, *_controls(profile, set(profile["operations"]))))
    rows.append((
        "Native JAI for Codex and Claude Code",
        "Durable local engagement records. Resume from supported native checkpoints.",
        "Dedicated governed 36-cell SABSA workflow with configured controls.",
        "Selected inputs in distinct native contexts for supported workflows.",
        "Independent assignments and recorded review with supported setup.",
        "Configured verification of signed human lifecycle, acceptance and release decisions.",
        "Native Fabric lifecycle and audit evidence with governed setup.",
        "Local specialist advice, enterprise workflows and governed assignments with supported setup.",
    ))
    return "\n\n".join((
        _table("Professional advisory access", ("Guidance and specialist work",),
               [(row[0], row[7]) for row in rows]),
        _table("Persistence and security architecture", ("Persistence and portability", "SABSA workflow"),
               [(row[0], row[1], row[2]) for row in rows]),
        _table("Context isolation and independent review", ("Context isolation", "Independent review"),
               [(row[0], row[3], row[4]) for row in rows]),
        _table("Human authority and auditability", ("Human authority and cryptography", "Audit and Fabric integration"),
               [(row[0], row[5], row[6]) for row in rows]),
    ))


def on_page_markdown(markdown, *, page, config, files):
    """Expand canonical deployment counts and the overview comparison marker.

    Args:
        markdown: Source Markdown for the page.
        page: MkDocs page with a source URI.
        config: Active site configuration.
        files: MkDocs file collection.
    Returns:
        Markdown with current counts and controls populated where requested.
    Raises:
        ValueError: The deployment page's marker is missing or duplicated.
    """
    if _VARIANT_COUNT in markdown:
        markdown = markdown.replace(_VARIANT_COUNT, str(len(_PRODUCTS) + 1))
    if _CARRIER_COUNT in markdown:
        original = sys.path[:]
        sys.path[:0] = [str(_ROOT / '.ai/setup/web'), str(_ROOT / '.ai/runtime/tools')]
        try:
            from carrier.registry import CARRIERS
            markdown = markdown.replace(_CARRIER_COUNT, str(len(CARRIERS)))
        finally:
            sys.path[:] = original
    if page.file.src_uri != _PAGE:
        return markdown
    if markdown.count(_MARKER) != 1:
        raise ValueError("deployment comparison must contain its generated controls marker once")
    original = sys.path[:]
    sys.path.insert(0, str(_ROOT / ".ai/setup/web"))
    try:
        from assurance.profiles import profile_matrix
        return markdown.replace(_MARKER, render_controls(profile_matrix()))
    finally:
        sys.path[:] = original
