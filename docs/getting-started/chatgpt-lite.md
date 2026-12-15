# JAI Lite for ChatGPT Work

JAI Lite is a private plugin for ChatGPT Work. It helps you choose a
professional role or source skill, consult packaged guidance, and draft
deliverables for ordered enterprise workflows. It uses packaged Markdown.
Ask for an output or give a role, skill, or workflow ID. For a workflow, include
the step and branch if known. Lite asks for clarification on ambiguous
selections and preserves required handoffs to named owners.

The supported Lite target is an eligible ChatGPT Work workspace that lets you
upload a private plugin ZIP and select its skill. Availability and Markdown
reference handling depend on the workspace and ChatGPT version. Lite uses
packaged Markdown without a connector, MCP server, script execution, or
separate API account. Use the native JAI integrations in Claude Code or Codex
for governed execution, including governed SABSA, independent verification,
trusted records, approval, and release.

## Get the plugin ZIP

Starting with JAI 26.12.1, the owner can attach a standalone Lite package to
the official GitHub Release. Once attached, open **Assets** for the intended
release and download `jai-chatgpt-lite-<version>.zip`, its `.sha256`, package
`.manifest.json`, and `.envelope.json`. The release manifest and SPDX inventory
provide additional provenance. If the Lite ZIP is absent, use local export
from a universal JAI archive that supports Lite. [JAI Releases](https://github.com/leogalambos/JAI/releases)

### Export from the standard JAI archive

Download a JAI universal archive that includes Lite export support. Place the
ZIP and its matching `.sha256` in the same directory. From that directory,
run `sha256sum -c ai-it-house-universal-26.12.1.sha256`, replacing `26.12.1`
with the version in the filename if needed. On macOS, use `shasum -a 256 -c`
in place of `sha256sum -c`. Extract the verified archive and open a terminal
in its root. The same export commands work in a full Git checkout. You can
export before running the native installer.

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
paths. A successful export prints the absolute ZIP location, integrity
verification result, and import steps. It refuses to overwrite a previous
export.

## Verify the files

In the download or export directory, run the command for your files. Substitute
the version from the downloaded filename. Use `shasum -a 256 -c` in place of
`sha256sum -c` on macOS.

```sh
# Official GitHub release assets
version=26.12.1
sha256sum -c jai-chatgpt-lite-"$version".sha256

# Installer export
sha256sum -c SHA256SUMS
```

The checksum verifies that the ZIP, package manifest, and envelope match the
downloaded or exported digests. Download official verification files from the
same trusted GitHub Release. Keep the files together for provenance. A
matching checksum confirms file integrity. Workspace qualification applies to
the exact tested ZIP and target.

A universal archive built from the same authoritative source and compiler
inputs preserves the recorded checkout revision and inventory digest. Local
copies built from different inputs can produce different ZIPs. See the
maintainer procedure for exact source verification. [Versioning and releases](../reference/versioning.md#chatgpt-work-lite-distribution)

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
