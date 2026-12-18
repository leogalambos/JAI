# Changelog

## 26.12.5

- Add local Model Context Protocol (MCP) access for compatible Linux clients.
  A standard input/output connection supports read-only access and Persistent
  Workflow Management through an independently approved local account, with
  no network listener or OAuth registration. The local protocol, permission
  boundary and persistent recovery are verified offline.
- Support authenticated remote MCP connections from Claude using the shared
  JAI service and standard Streamable HTTP. Prepare local or remote connection
  configuration offline from the universal archive. Actual Claude client
  activation and remote provider operations remain unobserved.
  [Choose and configure an MCP connection](docs/getting-started/claude-mcp.md)
- Preserve the existing ChatGPT Work private connection exports, Lite Complete,
  both Modular formats, native Codex and Claude Code support, and Governed
  Workflow Execution. The governed production package follows the canonical
  release version. All public downloads continue to use source-bound automatic
  publication, shared checksums and consolidated verification records.

## 26.12.4

- Add an unbound Governed Workflow Execution distribution for a private
  ChatGPT Work connection to a managed Linux host running Codex. The local
  service supports durable jobs, isolated author and independent reviewer
  execution, bounded worker operation and separate human decisions for
  lifecycle updates, acceptance and work-product release. Actual deployment
  admission is separate. [Governed execution](docs/operations/governed-dispatch.md)
- Reduce the context and resource retrieval needed for scoped native author
  and reviewer assignments. Offline comparisons measure fewer planned
  resource reads; provider token savings after the change remain unmeasured.
- Include Persistent Workflow Management and Governed Workflow Execution in
  the normal tag-driven software release. Verify downloads using one shared
  SHA-256 file and a consolidated verification ZIP with package manifests,
  provenance and software inventories. Source commits and release tags bind
  the release. Governed human decisions retain their signature requirements.
- Preserve the universal native integrations, Lite Complete, both Lite
  Modular formats and read-only access. [Deployment options](docs/getting-started/deployment-options.md)

## 26.12.3

- Add JAI Lite Modular for selective installation by professional scope.
  Export ChatGPT Work plugins or standalone Agent Skills ZIPs with
  `./install.sh --export-jai-lite-modular`. The generated catalogue lists
  workflows, roles, archive member counts and import instructions. The
  release catalogue links to each module ZIP and its verification files.
  Both layouts have offline verification. [Set up JAI Lite Modular](docs/getting-started/jai-lite-modular.md)
- Add an offline export for JAI Persistent Workflow Management. On Linux
  x86-64, use `./install.sh --export-chatgpt-persistent-workflow-management`
  to build the unbound ZIP with a connection template and verification files.
  The local service can save and resume drafts, check their integrity, and
  relay a human-signed lifecycle update for an enrolled engagement.
  [Persistent workflow management](docs/operations/persistent-workflow-management.md)
- A connected workspace needs a dedicated private tunnel and separate operator
  approval. ChatGPT write calls and live import of the exact archive remain
  unobserved. Standalone publication requires its own verified signature and
  authorization.
- JAI Lite Complete, read-only ChatGPT Work access, and the universal archive for
  Codex and Claude Code remain separate distribution options.
  [Choose your JAI setup](docs/getting-started/deployment-options.md)

## 26.12.2

- Add a standalone distribution for read-only access from ChatGPT Work to a
  private JAI installation operated by one person. Use it to look up existing
  information and check records. [Read-only deployment guide](docs/getting-started/chatgpt-mcp-read-only.md).
- Add a guide for choosing between JAI Lite, local installation for Codex or
  Claude Code, and read-only access. [Choose how to use JAI](docs/getting-started/deployment-options.md).
- Use `--export-chatgpt-mcp-read-only` for offline export and
  `--remove-chatgpt-mcp-read-only-export` to clean up a local export. Existing
  automation can continue to use the previous options.

## 26.12.1

- Add JAI Lite for ChatGPT Work. In an eligible workspace, import the private
  Markdown plugin to select professional roles or source skills, consult JAI
  guidance, and prepare advisory outputs and workflow drafts.
- Prepare a standalone `jai-chatgpt-lite-26.12.1.zip` with SHA-256 verification
  files, provenance and an SPDX inventory for the official GitHub Release.
  The Lite download appears under **Assets** after the owner attaches it.
- Export Lite locally from the universal JAI archive with
  `./install.sh --export-chatgpt-lite`. Use the default
  `~/.ai/it-role-house/exports/chatgpt-lite/` or supply a fresh destination
  directory. The Lite guide covers verification, private import, update and
  removal. [JAI Lite for ChatGPT Work](docs/getting-started/chatgpt-lite.md)
- Retain the native Claude Code and Codex integrations for governed execution,
  verification and accountable approval. Local Lite export and cleanup use
  Linux, with WSL as the documented route on Windows.

## 26.12.0

- Retire the generic `layered` command in Claude Code and Codex.
  Excessive processing time and repeated interruptions made generic execution
  impractical. Investigation continues. Existing supported journals remain
  available for read-only inspection.
- Use a dedicated governed SABSA entry with a selected 36-cell authoring
  standard and retain independent review, bounded rework and escalation.
- Route demonstration projects to maintained domain workflows.

## 26.11.3

- Install all 314 registered roles for Claude Code and Codex, including 28
  product specializations such as the IBM QRadar SIEM Integration Specialist.
- Make specialist roles discoverable by name and slug, and link their
  assignment-scoped guidance from the provider role references.
- Publish distinct base and product specialization profiles with concrete
  methods, applicability and evidence. Clarify assignment-specific evidence
  for Microsoft Entra ID, Diligent HighBond and Optro specializations.

## 26.11.2

- Add governed Zero Trust migration, greenfield design and independent
  assessment paths, plus Terraform and infrastructure and CI/CD paths for
  AWS, Microsoft Azure and Google Cloud.
- Prepare scoped native model contexts for Claude Code and Codex. Keep
  detailed role guidance available through on-demand references.
- Import saved read-only audit reports in Fabric Explorer and identify
  enrollment controls selected as Fabric. Update the mobile workflow fixture
  and prepare the installer helper for the tests that consume it.

## 26.11.1

- Add project execution profiles, native profile/statistics commands, Claude effort
  projection and incremental compact efficiency summaries. Existing engagements
  retain their pinned model preferences; analytics do not grant authority.
- Make model and work-style configuration visible in homepage onboarding, and
  show the current documentation version throughout the site.
- Refine native output forms, observable acceptance criteria and applicable
  professional sources for all 1,139 outputs across 286 roles and 17 domains.
- Add exact information and receiving-review requirements at all 215
  handoffs in 24 enterprise workflows, with context-selected mechanisms and
  explicit terminal paths rather than universal infrastructure requirements.
- Expand the synthetic reference library to 189 examples across 63 families,
  preserving the 135-example baseline. Add blinded adjudication packages
  and host-attested independent review; examples remain non-approved.
- Add the optional portable ArchiMate 3.2 profile, offline exchange schema
  validation, loss-aware interchange and explicitly draft typed-box views.
  Preserve upstream MIT resource notices separately from JAI licensing;
  no external EA application or certification is implied.

These are prepared source changes, not an announcement of publication or
installed activation. See [review and release readiness](docs/operations/validation.md)
and [portable ArchiMate operations](docs/capabilities/sabsa-ea.md#portable-archimate-32)
for evidence and qualification boundaries.


## 26.11.0

This version introduces the versioned layered delivery core and reconnects the
provider-facing professional resources to it.

- Use JAI through individual specialist roles, maintained workflows or the full
  layered matrix.
- Retain the complete catalogue of 286 professional roles and 24 enterprise
  workflow chains, with Claude Code and Codex entry points.
- Develop contextual, conceptual, logical, physical, component and management
  views through local assignment, authorship, independent review and exact
  neighbouring handoffs.
- Preserve historical inputs and decisions while explicitly cancelling obsolete
  applicability and dependent permissions.
- Continue changed work without inheriting previous positive reviews or accepting
  a result before its current evidence is sufficient.
- Use compact task-specific native contexts, durable continuation and local
  rework/time controls.
- Offer operator-confirmed creation of a private signing key, retain existing
  keys by default and provide a default-path host signing command with an
  optional alternative key path.
- Keep human acceptance, release permission and actual publication separate.

This entry describes the prepared version. It does not announce that its tag,
package or documentation has been published.
