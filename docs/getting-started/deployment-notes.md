# Roll out JAI for Codex or Claude Code to a team

Start with the [local installation guide](install.md) and give a small pilot
group a concrete task. This page covers shared workstation setup and the
decisions to make as the pilot grows. For a chat-based option, see
[Choose your JAI setup](deployment-options.md).

## Operating model for an enterprise deployment

Users work in Claude Code or Codex. Administrators manage the rollout,
including runtime configuration, permissions and credentials. Assign
decision owners for work that needs formal approval and give them the
external signing procedure. The provider's prompts for tool permission
control what the tool can do. A signed approval records what a human has
decided about a particular result. Exercise both controls during a pilot.
[Human authority](../operations/human-authority.md).

## Recommended adoption path

For most organisations, a sensible adoption path is:

1. **single-user evaluation** using the demo estate;
2. **team pilot** focused on one or two concrete deliverables;
3. **controlled rollout** with local policy review and model-routing governance;
4. **integration into enterprise working methods** and repositories.

## Workstation vs shared build image

The package is installed locally, but enterprise teams often prefer to standardise optional dependencies such as LibreOffice, Pandoc and validation libraries in a shared developer workstation image or managed VDI.

Qualify that image inside the actual provider sandbox as well as in a system terminal. Installed executables can still fail when their resources, fonts, TeX formats, resolver state or temporary directories are inaccessible. Use [sandbox and environment prerequisites](sandbox-prerequisites.md) to select task-specific dependencies and access. Administrators own the effective policy; local rendering does not justify broad filesystem writes or unrestricted network access.

## What to lock down before wider rollout

- provider permissions and operating mode;
- allowed network behaviour;
- local or central model overrides;
- approval authority roles;
- retention handling for `.findings/` and `.fabric/` records;
- document classification and publication controls.

## Decide what the pilot must record

Use governed SABSA if the pilot must preserve security-architecture contracts,
reviews and exact handoffs. Name who can decide on residual risk, service
exposure and release. Give reviewers the exact candidate and evidence.

## Public documentation and GitHub Releases

For publishing JAI itself or its documentation, use the maintainer procedures
in [Product version and release tags](../reference/versioning.md#host-the-public-documentation).

## Current operator boundary

For JAI {{ JAI_VERSION }}, use the maintained
[execution routes and boundaries](../security/product-operations.md) and
[operator walkthrough](../operations/operator-walkthrough.md).
Role-authorised local work runs automatically when the effective sandbox and
required tools permit it. Actual Office QA follows that same rule: use the
permitted Office renderer locally, or request an exact operator host action when
it is unavailable. A PDF rendered from HTML does not inspect Office bytes.

A provider permission prompt or host execution handoff is distinct from a
reserved L0 decision. Only the human signs such a decision through the external
operator procedure; the returned proof must match its exact request and effects.
