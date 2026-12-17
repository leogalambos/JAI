# Set up JAI Lite Complete

JAI Lite gives you professional guidance and helps you draft work in a chat.
For example, ask it to compare suppliers or draft the first step of a
migration plan. It can suggest a specialist and follow the steps of a
predefined workflow. It uses reference files in the download and requires no
separate JAI server or model developer account.

Lite is for advice and drafts. For durable project work, separate reviewers
and signed decisions, see [Choose your JAI setup](deployment-options.md).

**JAI Lite Complete** contains the full advisory library in the original
`jai-chatgpt-lite-<version>.zip`. **JAI Lite Modular** lets you select and
install smaller packages by professional area, starting with JAI 26.12.3.
Both use the same JAI role and workflow sources. Follow the Complete
instructions below or [choose modules](jai-lite-modular.md).

## Check which setup your account allows

This section describes provider access for JAI Lite Complete.

**Provider requirements checked:** 16 December 2026.

- **ChatGPT Work is the supported target, starting with JAI 26.12.1.** In
  ChatGPT on the web, check that the target workspace lets you upload a
  private plugin and select its skill. This feature can depend on the
  workspace and account. A managed workspace can require a separate upload
  permission and an administrator's approval. OpenAI lists Free, Go, Plus,
  Pro, Business and Enterprise plans, and documents controls for Education
  workspaces. Check for the upload action before choosing or changing a plan.
  [OpenAI plugins](https://help.openai.com/en/articles/20001256-plugins-in-chatgpt)
  · [OpenAI plans](https://chatgpt.com/pricing/).
- **Observed compatibility with Anthropic products.** The JAI owner has
  used the ChatGPT Lite ZIP with Anthropic products that accept the package.
  The product names and versions for those trials are unrecorded.
  Anthropic documents custom skills for Claude Free, Pro, Max, Ultra, Team
  and Enterprise when code execution is enabled. Organisation settings can
  control uploads and use. Cowork is a separate feature with paid-plan and
  client requirements. These provider features describe where to check for
  availability. JAI has not qualified those plans or clients individually.
  [Anthropic skill uploads](https://support.claude.com/en/articles/12512180-use-skills-in-claude)
  · [Claude Cowork eligibility](https://support.claude.com/en/articles/13345190-get-started-with-claude-cowork)
  · [Anthropic plans](https://claude.com/pricing/).

Your chat account's usage limits and any subscription or additional usage
charges still apply. The verified download can be imported without running
the local export commands below.

## Get the plugin ZIP

Starting with JAI 26.12.1, look under **Assets** for
`jai-chatgpt-lite-<version>.zip`. [JAI Releases](https://github.com/leogalambos/JAI/releases)

[Check the ZIP before importing it](../reference/versioning.md#verify-a-download).
If the Lite ZIP is absent, use the local export from the matching universal
archive below.

## Import, update, and remove

1. Open plugin management in your ChatGPT Work workspace. Upload only the
   verified ZIP as a private plugin.
2. Select **jai-lite** from the workspace's skill picker and describe an
   advisory or draft task.
3. To update, verify the new ZIP and use your workspace's update or replacement
   action. Confirm that the intended version is selected. If the workspace
   retains a stored version after uninstall, delete that stored plugin before
   reimporting.
4. To remove Lite, disable or delete the private plugin in workspace plugin
   management and confirm that it is absent from the skill picker. To also
   remove a local installer export, use the local cleanup command.
   [Update and uninstall](update-uninstall.md#chatgpt-work-lite-exports)


For a first task, ask Lite to outline a supplier comparison and list which
facts you still need to collect. See [Choose how to work](../using/usage-modes.md)
for examples of requests to specialists or workflows.

## Try the same download in Claude

Use the verified JAI Lite ZIP on an eligible Claude surface that offers
private plugin upload. Anthropic currently documents **Plugins → Add →
Upload plugin**. If your account has the older **Customize** interface,
follow Anthropic's instructions for its available upload control. Select
the imported skill, then ask for a simple draft using JAI. If upload or use
is unavailable, check your account and organisation settings for that exact
surface. [Anthropic upload and troubleshooting instructions](https://support.claude.com/en/articles/12512180-use-skills-in-claude).

## Optional local export from the standard JAI archive { #export-from-the-standard-jai-archive }

Download a JAI universal archive that includes Lite export support and
[check its checksum](../reference/versioning.md#verify-a-download). Extract
the archive and open a terminal in its root. The same export commands work
in a full Git checkout. You can export before running the native installer.

Use Python 3.10 or later with `PyYAML>=6,<7`, `Markdown>=3.3,<4`, and
`jsonschema>=4.18,<5`.
Local export and cleanup have been tested on Linux. They require a POSIX
environment with directory-relative file operations and symbolic-link protection.
On Windows, use WSL and keep the source and export on its Linux filesystem.
If you have a separate Python environment, set `JAI_PYTHON` to its Python
executable.

```sh
./install.sh --export-chatgpt-lite --dry-run
./install.sh --export-chatgpt-lite
./install.sh --export-chatgpt-lite "$HOME/jai-lite-export"
```

The default is `~/.ai/it-role-house/exports/chatgpt-lite/`. `AI_IT_HOME`
overrides `~/.ai`, and `AI_IT_HOUSE` directly overrides the installation
house. The installer creates missing parents for the default destination.
A custom destination must be a new directory with an existing parent. Use a
path outside the source tree or under its `out/`, `build/`, or `dist/`
directory. If the extraction tool omitted execute permissions, run the same
commands with `sh ./install.sh`.

A dry run builds and validates the package in memory and shows its planned
paths. A successful export builds the ZIP from the current source, writes its
checksums to `SHA256SUMS`, and prints the ZIP location and import steps. It
refuses to overwrite a previous export.

To check the exported files before importing the ZIP, run this from the export
directory on Linux.

```sh
sha256sum -c SHA256SUMS
```

On macOS, use `shasum -a 256 -c SHA256SUMS`.

## JAI Lite Modular

Install smaller packages by professional area and choose the ZIP for your
provider's upload mechanism. [Set up JAI Lite Modular](jai-lite-modular.md)
· [Browse the module catalogue](jai-lite-modular-catalogue.md)
