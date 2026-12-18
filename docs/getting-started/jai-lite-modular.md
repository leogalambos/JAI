# Set up JAI Lite Modular

Use JAI Lite for professional guidance and drafts in chat. Choose Complete
if you want one installation for work across many professional areas.
Choose Modular if you want to install only the areas you use. Start with
one module for a recurring task, such as onboarding suppliers, and add
others when your work spans several areas. Usually, enable either JAI Lite
Complete or the modules you need. Keep installed modules on the same JAI
release so they use the same workflow and reference versions.

JAI Lite Modular starts with 26.12.3. You can also use JAI Lite Complete,
which provides the full advisory library in the original plugin ZIP.
ChatGPT Work has been the supported Complete target since 26.12.1. The JAI
owner also observed the Complete ZIP working with Anthropic products and
did not record their product names or versions. The Modular packages have
offline checks for archive structure, references and discovery descriptions.
Live import and activation, including selection among several installed
modules, remain unverified on ChatGPT Work, Claude and Microsoft Copilot.
[JAI Lite Complete](chatgpt-lite.md)

## Find a module and download its ZIP

The catalogue lists each module's discovery description, workflows,
primary roles, supporting roles, member counts and installation information.
Choose the module that owns your workflow or lists your task in its primary
scope. Each module includes the specialist references, shared policies and
guard instructions its workflows need. A supporting role from another area
is available for its workflow step. For a separate task in that area, use
the catalogue to find the module responsible for it.
Under **Assets** on the matching GitHub Release, download
`jai-lite-modular-<version>.modules.md` for direct links to that release's
individual module ZIPs. For each module, choose either the plugin ZIP or the
standalone skill ZIP according to the import method your platform offers.
If the release assets are unavailable, export from the matching universal archive.
[Browse the module catalogue](jai-lite-modular-catalogue.md) · [JAI Releases](https://github.com/leogalambos/JAI/releases)

| Import mechanism | Choose this file |
| --- | --- |
| Private plugin upload in ChatGPT Work | `jai-lite-modular-<domain>-<version>.zip` |
| Custom skill upload in Claude | `jai-lite-modular-<domain>-<version>-skill.zip` |
| Personal skill upload in Microsoft 365 Copilot Chat | Start with the verified `-skill.zip` and check the repacking requirements below. |

Verify each original download using the common `jai-release-<version>.sha256`
file before importing or repacking it. Keep the ZIP intact for ChatGPT Work
and Claude. The optional `jai-release-<version>.verification.zip` (from 26.12.4) includes
the manifests, provenance and detailed checksums for both formats. The
26.12.3 release uses `jai-lite-modular-26.12.3.verification.zip`. Only the
individual module ZIP is needed for installation.
[Verify a download](../reference/versioning.md#verify-a-download)

## Import in ChatGPT Work

OpenAI documents the plugin directory across ChatGPT plans. Private ZIP
upload depends on the plan, workspace, role and availability of the upload
action. In a managed workspace, check **Use plugins** and **Upload plugins**
with your administrator. Enterprise upload permission is off by default.
[OpenAI plugin uploads and workspace permissions](https://help.openai.com/en/articles/20001256-plugins-in-chatgpt)

1. In ChatGPT on the web, open **Plugins** in the eligible Work workspace.
2. Select **Add ZIP file** when available and choose the plugin ZIP.
   Workspace owners and administrators with upload access can instead use
   **Admin console → Plugins → Add → Upload plugin**.
3. In Work, select `jai-lite-modular-<domain>` for your task. Ask for a
   deliverable or workflow covered by that module.

## Import a custom skill in Claude

Anthropic documents custom skills on Free, Pro, Max, Ultra, Team and
Enterprise with code execution and file creation enabled. On Team and
Enterprise, organisation policy can control skills and personal uploads.
Enterprise owners configure access under **Organization settings →
Plugins & skills**. [Anthropic custom skill uploads](https://support.claude.com/en/articles/12512180-use-skills-in-claude)

1. If your sidebar offers **Customize**, open **Customize → Skills → + →
   Create skill → Upload a skill**. For the newer **Plugins** sidebar,
   Anthropic documents **Plugins → Add → Upload plugin** for the ZIP of
   a single custom skill folder as well.
2. Choose the `-skill.zip` with its single named skill folder intact.
3. In the skills list, enable the skill and ask Claude to use it for an
   advisory or draft task.
   [Anthropic's custom skill ZIP structure](https://support.claude.com/en/articles/12512198-creating-custom-skills)

## Evaluate a personal skill in Microsoft 365 Copilot Chat

Microsoft documents standalone personal skills for **Microsoft Copilot
(Premium)** users. Copilot Chat (Basic) and tenants using Microsoft Purview
Information Barriers are ineligible. Direct upload uses **Plugins → Add →
Upload** and expects `SKILL.md` at the ZIP root. A Microsoft 365 plugin has
a separate app-package format and distribution process.
[Microsoft 365 Copilot Chat skill uploads](https://learn.microsoft.com/en-us/plugins/build-copilot-chat-skills#upload-the-skill)

The standalone JAI ZIP has a skill folder around `SKILL.md`. To prepare a
local trial of the documented personal skill upload, start with the verified
standalone ZIP and use your file manager.

1. Extract the ZIP and open its single skill folder.
2. Select the contents, including `SKILL.md`, `LICENSE`, `references/` and
   `scripts/`. Use **Compress** to create a new ZIP from that selection.
3. Open the new ZIP and confirm that `SKILL.md` is at the top level and
   all supporting files and directories are present. Verify that the
   module suits the upload's file and size requirements before proceeding.

Repacking changes the checksum. The published checksum applies to the
original download. This procedure changes only the enclosing folder.
Microsoft's list of Chat skill resource types does not address the
extensionless `LICENSE` file, so acceptance of that file is unverified.
Keep the licence and all references. JAI provides no Microsoft plugin
adapter or qualified import result for this repacked ZIP.
[Microsoft Chat skill file types](https://learn.microsoft.com/en-us/plugins/build-copilot-chat-skills#add-supported-resources-and-scripts)

If Copilot accepts the ZIP, open **Agents & Skills**, select the installed
skill by name, and enter your task. You can turn **Let Copilot use this skill
automatically** on or off from that skill's details.
[Microsoft instructions for using a personal skill](https://support.microsoft.com/en-us/microsoft-365-copilot/create-edit-skills-copilot)

**Agent Builder for declarative agents has separate rules.** An eligible
Microsoft 365 subscription with Copilot Chat can access Agent Builder
without the Microsoft 365 Copilot add-on, although capabilities may require
a licence or pay-as-you-go. Agent Builder allows up to eight skills and
350 files across skills, a 50 MB ZIP per skill, 25 MB per file and a
maximum directory depth of three. The 26.12.3 standalone modules contain
references four directories deep even after removing the enclosing folder.
Use the personal Copilot Chat route above if eligible. In tenants using
Purview Information Barriers, only administrators can deploy declarative
agents with skills. [Agent Builder skill uploads](https://learn.microsoft.com/en-us/plugins/agent-builder-add-skills) · [Declarative agent skill limits](https://learn.microsoft.com/en-us/plugins/declarative-agent-skills#support-matrix)

## Use, update or remove modules

Install each module from its own ZIP. Names such as
`jai-lite-modular-sourcing` and `jai-lite-modular-architecture` are distinct
and stay the same across releases. Where your AI provider supports automatic
activation, it can select a relevant enabled module from your request.
Availability depends on the provider, account capabilities and settings.
Similar requests may activate different modules. For a multi-part request,
the provider may activate only one of the modules you had in mind.

- **ChatGPT Work.** Select the plugin with **@** or the composer's
  **Plugins** control.
  [Use a ChatGPT plugin](https://help.openai.com/en/articles/20001256-plugins-in-chatgpt)
- **Claude.** Anthropic documents automatic selection of relevant enabled
  skills when code execution and file creation are on. For explicit
  selection, enable the skill and name it in your request.
  [Use a Claude skill](https://support.claude.com/en/articles/12512180-use-skills-in-claude)
- **Copilot Chat trial.** Microsoft documents automatic use of eligible
  personal skills when **Let Copilot use this skill automatically** is on.
  If Copilot accepts the repacked ZIP, you can also select the skill
  directly in **Agents & Skills**.
  [Use a personal skill](https://support.microsoft.com/en-us/microsoft-365-copilot/create-edit-skills-copilot)

For a task in one area, try this prompt.

> Draft a kickoff checklist for onboarding a payroll supplier. List the
> evidence to collect, who should review each handoff, and any open questions.
> Mark the checklist **DRAFT**.

If needed, select `jai-lite-modular-sourcing` and ask for the
`supplier-onboarding` workflow.

For a task that crosses areas, try this prompt.

> Draft a kickoff checklist for onboarding a payroll supplier. Separately,
> outline how to request and review system access for the supplier's staff.

Use the sourcing module for onboarding and `jai-lite-modular-cyber-defense`
for the access request and review. If the provider selects just one module,
ask for its part first. Then select the other module and provide the
relevant draft details for the next part. When a module asks for a handoff,
select the owning module from the catalogue or consult a native JAI
operator for work that needs formal approval or execution.

Verify the new ZIP before replacing an installed module. Use the same
module name to identify the installed copy.

- **ChatGPT Work.** Open the installed plugin's details and choose **Upload
  new version** if you have permission and the action is available. To
  remove a personal installation, open **Plugins → Installed** and use the
  removal action if offered. A workspace administrator can disable it by
  default from **Admin console → Plugins → Edit → Disable**.
  [OpenAI plugin management](https://help.openai.com/en/articles/20001256-plugins-in-chatgpt)
- **Claude.** In your skills list, open the skill and use its toggle to
  stop using it. To remove an uploaded copy, choose **⋯ → Delete** next to
  the toggle and confirm. To replace a personal upload, delete the existing
  copy and upload the new ZIP using the custom skill controls above.
  [Anthropic skill management](https://support.claude.com/en/articles/12512180-use-skills-in-claude)
- **Copilot Chat trial.** Open the personal skill in **Agents & Skills**.
  Turn off **Let Copilot use this skill automatically** to keep it
  available for explicit selection only. Microsoft documents saving updates
  in the personal skill builder. Check the management actions available
  to your account before replacing or removing a repacked ZIP.
  [Microsoft personal skill management](https://support.microsoft.com/en-us/microsoft-365-copilot/create-edit-skills-copilot)

Removing a local export is a separate step.
[Clean up an export](update-uninstall.md#jai-lite-modular-exports)

## Export modules offline

Use the same [local export prerequisites](chatgpt-lite.md#export-from-the-standard-jai-archive)
as Complete. Run from the checkout or extracted universal archive. Without
`--module`, the installer exports every module for the selected target.
Repeat `--module` to select several IDs from the catalogue.

~~~sh
# Preview all ChatGPT Work modules.
./install.sh --export-jai-lite-modular --dry-run

# Export all ChatGPT Work modules to a fresh directory.
./install.sh --export-jai-lite-modular "$HOME/jai-modular"

# Export selected standalone skills to a different fresh directory.
./install.sh --export-jai-lite-modular "$HOME/jai-modular-skills" \
  --modular-target standalone-skill --module leadership --module architecture
~~~

The default destination is `exports/jai-lite-modular/` in the resolved
installation house. The installer writes versioned checksums, a package
manifest and digest envelope per ZIP, and both Markdown and JSON
catalogues. From the export directory, check the plugin-format export using
`sha256sum -c jai-lite-modular-{{ JAI_VERSION }}.sha256`. For standalone
skills, use `jai-lite-modular-{{ JAI_VERSION }}-skill.sha256`. Use the export's
own version in the filename if you are using an earlier release.

The default policy allows 90 ZIP members and reports a capacity warning at
80. Every archive entry counts, including supporting documents and metadata.
For a custom export policy, pass `--modular-policy PATH`. JAI caps the
configured maximum at 100 members as a conservative compatibility bound.
The exporter rejects packages beyond their configured budget and reports
the affected content.
