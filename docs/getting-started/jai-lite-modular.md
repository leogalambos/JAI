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
individual module ZIPs, Copilot setup files and recommended complete agent
packages. If the matching release assets
are unavailable, export from the matching universal archive or source checkout.
[Browse the module catalogue](jai-lite-modular-catalogue.md) · [JAI Releases](https://github.com/leogalambos/JAI/releases)

| AI platform | Choose this file |
| --- | --- |
| ChatGPT Work | `jai-lite-modular-<module>-<version>-chatgpt.zip` |
| Claude | `jai-lite-modular-<module>-<version>-claude.zip` |
| Microsoft Copilot skill | `jai-lite-modular-<module>-<version>-copilot.zip` |
| Microsoft Copilot complete agent | `jai-lite-agent-<agent-id>-<version>-copilot.zip` |

All three variants of the same module contain the same professional capabilities,
prepared for their respective platforms. Usually install one variant of each
module, using the platform where you work. For Copilot Agent Builder, also
obtain the matching `-copilot.conf` setup document. A complete agent ZIP includes
the prepared agent instructions and one or several embedded Modular skills.

Verify the downloads using `jai-release-<version>.sha256` and upload the ZIP
intact. The optional `jai-release-<version>.verification.zip` contains the
package manifests, provenance and detailed checksums.
[Verify a download](../reference/versioning.md#verify-a-download)

**Earlier releases.** Published releases 26.12.3 through 26.12.5 use the
original unsuffixed ChatGPT plugin ZIP and the `-skill.zip` Claude layout.
Use their original release catalogue and documentation. The 26.12.3 release
uses `jai-lite-modular-26.12.3.verification.zip`. The three-platform naming
applies to packages built from the updated source and future releases.

## Import in ChatGPT Work

Check the [ChatGPT plugin and account requirements](provider-access.md#plugins-and-mcp-connections).
In a managed workspace, check **Use plugins** and **Upload plugins** with the
administrator. Enterprise upload permission is off by default.

1. In ChatGPT on the web, open **Plugins** in the eligible Work workspace.
2. Select **Add ZIP file** when available and choose the plugin ZIP.
   Workspace owners and administrators with upload access can instead use
   **Admin console → Plugins → Add → Upload plugin**.
3. In Work, select `jai-lite-modular-<domain>` for your task. Ask for a
   deliverable or workflow covered by that module.

## Import a custom skill in Claude

Check the [Claude account and skill requirements](provider-access.md#claude-subscriptions).
Code execution and file creation must be enabled. Enterprise owners configure
access under **Organization settings → Plugins & skills**.

1. If your sidebar offers **Customize**, open **Customize → Skills → + →
   Create skill → Upload a skill**. For the newer **Plugins** sidebar,
   Anthropic documents **Plugins → Add → Upload plugin** for the ZIP of
   a single custom skill folder as well.
2. Choose the `-claude.zip` with its single named skill folder intact.
3. In the skills list, enable the skill and ask Claude to use it for an
   advisory or draft task.
   [Anthropic's custom skill ZIP structure](https://support.claude.com/en/articles/12512198-creating-custom-skills)

## Install in Microsoft Copilot

Choose a Modular skill ZIP or a complete agent ZIP according to the route
you want to use.

| Installation route | What to download |
| --- | --- |
| A. Personal skill upload | One `jai-lite-modular-…-copilot.zip` per skill. |
| B. Manual Agent Builder setup | Modular ZIPs and matching `.conf` or recommended setup document. |
| C. Complete preconfigured agent | One `jai-lite-agent-…-copilot.zip`, with instructions and embedded skills. |

A Modular skill ZIP has `SKILL.md` at the archive
root and supporting material organized for Copilot upload. JAI checks the
ZIP offline against its conservative package limits. These include at most
90 members (with a capacity warning at 80), two directory levels, a 50 MB
archive limit, a 25 MB per-file limit and at most 20,000 characters of skill
instructions. For example, `references/roles/example.md` has directory depth
two because two directories precede the filename. Microsoft documents a
maximum depth of three for Agent Builder. JAI uses two for additional margin.
[Microsoft declarative agent skill requirements](https://learn.microsoft.com/en-us/plugins/declarative-agent-skills)

The packaged scripts have local validation and the skill includes Markdown
advisory instructions for situations where scripts are unavailable. Live
Copilot import, activation and script interoperability remain **NOT_OBSERVED**.
Check the [account and tenant requirements](provider-access.md#microsoft-365-copilot-chat)
before choosing an installation route.

### A. Upload a personal skill in Copilot Chat

Personal skill upload is documented for eligible Microsoft Copilot Premium
accounts where tenant policy permits it. Copilot Chat Basic and tenants with
Microsoft Purview Information Barriers do not have this personal-skill feature.

1. Open Copilot Chat and use **Plugins → Add → Upload** where available.
2. Select your verified `-copilot.zip` directly.
3. Open **Agents & Skills**, select the installed skill by name and enter
   a task. Decide whether to enable **Let Copilot use this skill automatically**.

[Microsoft Copilot Chat skill uploads](https://learn.microsoft.com/en-us/microsoft-365/copilot/extensibility/build-copilot-chat-skills) · [Use a personal skill](https://support.microsoft.com/en-us/microsoft-365-copilot/create-edit-skills-copilot)

### B. Set up a declarative agent in Agent Builder

An eligible Microsoft 365 subscription with Copilot Chat can access Agent
Builder without the Microsoft 365 Copilot add-on. Some capabilities require
a licence or pay-as-you-go. In tenants using Purview Information Barriers,
only administrators can deploy declarative agents with skills.

An individual module's `.conf` is a UTF-8 text setup guide with prepared
fields for Agent Builder. Open it in a text editor. For multiple modules,
use the recommended combinations in `jai-lite-modular-<version>-copilot.agents.md`.
These are human-readable setup documents for copying fields into Agent Builder.

1. Choose a module or recommended module combination in the catalogue.
2. Download its Copilot ZIPs and corresponding setup configuration. Verify the downloads.
3. Create or open a declarative agent in Agent Builder.
4. Copy the configuration's **Name** field into Name.
5. Copy **Description** into Description.
6. Copy **Instructions** into Instructions.
7. Follow **Knowledge** and **Optional Settings**. The JAI methodology is
   included in the skills. Additional authorized enterprise information is optional.
8. In **Skills**, upload each exact ZIP listed in the configuration, keeping
   each archive intact.
9. Add the suggested **Starter Prompts** if desired.
10. Save the agent and use it for an appropriate advisory task.

[Agent Builder skill uploads](https://learn.microsoft.com/en-us/plugins/agent-builder-add-skills) · [Declarative agent instructions](https://learn.microsoft.com/en-us/plugins/declarative-agent-instructions)

**Single module example.** Choose Architecture, open
`jai-lite-modular-architecture-<version>-copilot.conf`, copy its setup fields
and upload the architecture Copilot ZIP. Ask for a draft architecture model
review and repository handoff, identifying missing decisions and evidence.

**Multiple module example.** Choose the recommended Architecture, Data, AI
& Innovation combination in the consolidated setup document. Copy the fields
for that recommendation and upload the exact architecture and data/AI skill
ZIPs listed there. Ask for a draft architecture decision and a data product
delivery plan, following the owning workflow for each part.

Agent Builder allows up to eight skills and 350 files across attached skills.
JAI recommends up to 300 files to leave capacity for changes. Shared resources
in separate ZIPs count each time they are uploaded. The recommended groups
use actual archive member counts, report remaining capacity and preserve each
module's workflow ownership. Installing every module in one agent generally
exceeds these limits. Use several thematic agents and select the one that
owns the task.

### C. Install a complete preconfigured agent

Choose a recommended complete agent from the catalogue or [export your own
combination offline](#export-modules-offline). The `jai-lite-agent-…-copilot.zip`
contains the app manifest, agent manifest, icons, prepared instructions,
conversation starters and embedded Modular skills. The complete package
avoids copying fields manually and attaching each individual skill.

The app package uses Microsoft app manifest version 1.28 and declarative-agent
manifest version 1.9, following Microsoft's documented Agents Toolkit embedded
skill package contract. Its maximum ZIP size is 10 MB, with up to eight skills
and 350 skill files. JAI plans for up to 300 skill files and keeps each embedded
skill's resource depth at two directories relative to its skill folder. App
metadata adds files beyond the embedded skill file count. Choose the thematic
agent whose modules cover the intended deliverable. When a task crosses agents,
select the owning agent and provide the relevant draft handoff. Activation and
cross-module orchestration depend on the provider.
[Microsoft embedded skill requirements](https://learn.microsoft.com/en-us/plugins/build-declarative-agents-add-custom-skills) · [Declarative agent manifest](https://learn.microsoft.com/en-us/microsoft-365/copilot/extensibility/declarative-agent-manifest-1.9)

#### Organizational installation

An authorized administrator can upload a complete custom agent through the
Microsoft 365 admin center. Applicable custom agent access, user assignment,
subscription and security policies still govern availability.

1. Download and verify the complete agent ZIP. Keep the ZIP intact.
2. In Microsoft 365 admin center, open **Agents → All agents → Add agent**.
3. Select **Choose file**, select the ZIP, allow validation and select **Next**.
4. Verify the agent name, icon and host products.
5. Under **Publish**, select the audience allowed to install the agent. Under
   **Deploy**, optionally select the users or groups for preinstallation.
6. Select the applicable policy template or default policy and review permissions.
7. Review the deployment and select **Finish deployment**. Eligible assigned
   users can then find the agent through the relevant Microsoft agent store.

[Microsoft Agent Registry upload and management](https://learn.microsoft.com/en-us/microsoft-365/admin/manage/agent-registry#upload-custom-agent)

#### Personal sideloading where permitted

Microsoft also documents uploading custom app ZIPs through Teams for eligible
accounts. Your organization's app setup policy must allow custom app upload,
and agent access settings must permit the agent. Availability varies by tenant,
cloud environment and account. This route is subject to Microsoft support for
the packaged declarative-agent capabilities in the target experience.
Microsoft's Teams upload guide uses a Microsoft 365 development account and
excludes GCC High, Department of Defense and Teams operated by 21Vianet from
custom app upload. Offline JAI export itself requires no Microsoft account.

1. In Teams desktop or web, open **Apps → Manage your apps → Upload an app**.
2. Select **Upload a custom app**, choose the verified complete agent ZIP and
   select **Add**.
3. Choose **Open** for personal scope if offered. Check the Microsoft 365
   Copilot agent list for the installed agent before using it.

If the upload control is absent or blocked, ask your administrator about
organizational deployment or use one of the eligible skill-based routes above.
Microsoft's documentation describes the app upload route. JAI's complete-agent
import, appearance in Copilot, activation and execution remain unobserved.
[Microsoft custom app upload](https://learn.microsoft.com/en-us/microsoftteams/platform/concepts/deploy-and-publish/apps-upload) · [Custom app policies](https://learn.microsoft.com/en-us/microsoftteams/teams-custom-app-policies-and-settings) · [Agent access settings](https://learn.microsoft.com/microsoft-365/copilot/agent-essentials/agent-policies/agent-sideload)

### Privacy and data handling

JAI Lite complete agents use packaged professional guidance and the chat
context. They request no JAI server connection, external connector, data
source, API action or authentication service. User-provided documents and
enterprise knowledge may be relevant to a task under the user's applicable
permissions and provider or tenant terms. Results remain advisory drafts.

### Troubleshoot Copilot setup

- If personal upload controls are absent, check the subscription and tenant
  policy or use Agent Builder where eligible.
- If an upload is rejected, verify the ZIP checksum and review the current
  provider file-type and size requirements. Use the Copilot variant of the
  matching module without changing its contents.
- If an agent reaches capacity, remove unused skills or choose a smaller
  recommended combination from the consolidated setup document.
- If a complete agent app package is rejected, check the app-package upload
  route, the tenant's custom app policy and the package's own size limit.
  The complete agent ZIP belongs in custom app or agent upload controls.
- If the agent cannot run a script, ask it to use the packaged Markdown
  guidance and report missing evidence or inaccessible references.

### Evaluate a personal skill in Microsoft 365 Copilot Chat

Earlier release catalogues link here because they supplied the Claude folder-root
ZIP and described a local personal-skill repacking experiment. That experiment
had unverified Microsoft import compatibility. Use the dedicated Copilot ZIP
from an updated source export or matching future release for the installation
routes above.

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
- **Copilot Chat.** Microsoft documents automatic use of eligible
  personal skills when **Let Copilot use this skill automatically** is on.
  If Copilot accepts the ZIP, you can also select the skill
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
- **Copilot Chat.** Open the personal skill in **Agents & Skills**.
  Turn off **Let Copilot use this skill automatically** to keep it
  available for explicit selection only. Microsoft documents saving updates
  in the personal skill builder. Check the management actions available
  to your account before replacing or removing the skill.
  [Microsoft personal skill management](https://support.microsoft.com/en-us/microsoft-365-copilot/create-edit-skills-copilot)
- **Copilot Agent Builder.** Open the agent for editing. In Skills, remove
  the outdated or unwanted skill using its management controls, upload the
  verified replacement ZIP when updating, and save the agent. Review the
  matching setup configuration if its instructions or recommended group changed.
- **Copilot complete agent.** Ask the administrator to update or remove an
  organizational agent in the Agent Registry. For a personally uploaded app,
  use **Apps → Manage your apps** in Teams and the available update or remove
  controls. The generated app identity stays stable for the same agent identity
  across releases. Confirm replacement with the provider's allowed update route.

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

# Export all ChatGPT Work modules.
./install.sh --export-jai-lite-modular "$HOME/jai-modular"

# Add selected Claude skills to the same directory.
./install.sh --export-jai-lite-modular "$HOME/jai-modular" \
  --modular-target claude --module leadership --module architecture

# Export Copilot skills and their setup configurations.
./install.sh --export-jai-lite-modular "$HOME/jai-modular" \
  --modular-target copilot

# Add a complete single-module architecture agent.
./install.sh --export-jai-lite-modular "$HOME/jai-modular" \
  --modular-target copilot --modular-agent selected --module architecture

# Add a custom complete agent with two embedded skills.
./install.sh --export-jai-lite-modular "$HOME/jai-modular" \
  --modular-target copilot --modular-agent selected \
  --module architecture --module data-ai-innovation

# Export all recommended complete agents and their associated Modular skills.
./install.sh --export-jai-lite-modular "$HOME/jai-modular" \
  --modular-target copilot --modular-agent recommended
~~~

The default destination is `exports/jai-lite-modular/` in the resolved
installation house. The installer writes versioned checksums, a package
manifest and digest envelope per ZIP, and both Markdown and JSON
catalogues. Copilot exports include the module setup documents. A complete
Copilot export also includes the recommended multi-module setup document.
Add `--modular-agent selected` with one or more module IDs to generate a
complete agent for that selection. Use `--modular-agent recommended` without
module selections for the complete recommended family.
From the export directory, check the matching checksum file, for example
`sha256sum -c jai-lite-modular-{{ JAI_VERSION }}-copilot.sha256`.
Use the export's own version and platform name. The target selectors
`chatgpt-work` and `standalone-skill` remain aliases for `chatgpt` and `claude`.

### Reuse an export directory

The exporter creates the destination when it is missing. For an existing
destination, it adds new files, replaces checksum-verified managed files when
their content changes and leaves matching files untouched. Previously exported
unselected modules, other platforms, earlier versions and unrelated files stay
in the directory. Versioned checksums and catalogues describe the accumulated
managed collection for their platform and version.

If a generated name conflicts with an unrelated file or an edited managed
file, the export reports a conflict. You can choose another destination or
explicitly add `--force` to back up and replace eligible conflicting regular
files. The exporter reports the backup directory. Verify and retain the backup
if you need your original contents. Unsafe paths and inconsistent ownership
metadata still require resolution before export. Preview a merge by adding
`--dry-run` to the intended command.
The preview reports additions, replacements, unchanged files and conflicts.
Use the versioned checksum file to check the accumulated export and the
[cleanup procedure](update-uninstall.md#jai-lite-modular-exports) when you no
longer need it.

If the exporter detects an interrupted publication, a normal repeat export or
cleanup can recover the preserved transaction while holding the collection
lock. A dry run reports pending recovery without changing files. Keep the
transaction files until recovery completes. If recovery reports that a file
changed independently, preserve the affected files and resolve the conflict.

The default policy allows 90 ZIP members and reports a capacity warning at
80. Every archive entry counts, including supporting documents and metadata.
For a custom export policy, pass `--modular-policy PATH`. JAI caps the
configured maximum at 100 members for ChatGPT and Claude.
Copilot retains its stricter 90-member maximum.
The exporter rejects packages beyond their configured budget and reports
the affected content.
