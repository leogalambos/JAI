# Install JAI for Codex or Claude Code

[Choose your JAI setup](deployment-options.md) for a comparison of the native,
chat and connected options. This guide installs JAI for Codex or Claude Code.

The optional [Fabric Explorer desktop viewer](../fabric-explorer/index.md) is
installed separately from a prebuilt, platform-specific package. `./install.sh`
does not build, download or install the viewer. See the
[viewer installation guide](../fabric-explorer/installation.md).

## Install and start your first session

Use the universal archive matching this documentation (**{{ JAI_VERSION }}**)
from JAI Releases. Verify a download before extracting it.
[JAI Releases](https://github.com/leogalambos/JAI/releases) · [Verify a download](../reference/versioning.md#verify-a-download)

Use Python 3.10 or newer. Run the following installation commands from the
extracted package root in a **system terminal**.
The installer uses Python's standard library; it does not install dependencies
or change your host Python environment. Runtime contract validation additionally
needs `jsonschema>=4.18,<5`; see [runtime dependencies](#runtime-workflows-additional-dependencies).

### Step 1 — inspect the package safely

=== "Linux / macOS"

    ```bash
    ./install.sh --dry-run
    ```

=== "Windows"

    ```bat
    install.cmd --dry-run
    ```

A dry run validates the package, reads the effective model-routing source and
reports what would change without writing managed files. Inspect the report
before installing. If it reports a conflict, inspect the affected local changes
before choosing whether to replace them; do not retry automatically with `--force`.

### Step 2 — install

=== "Linux / macOS"

    ```bash
    ./install.sh
    ```

=== "Windows"

    ```bat
    install.cmd
    ```

Installation and offline export need no provider sign-in, API key, browser,
OAuth registration or tunnel. Provider access is required when you start the
selected AI tool or activate a connection. See the [provider account and access
requirements](provider-access.md).

Both provider surfaces are installed by default. Use `--claude-only` or
`--codex-only` if you need only one. See [installer options](#installer-options)
for managed-file controls and model configuration.

For ChatGPT Work, choose [JAI Lite Complete](#export-chatgpt-work-lite),
[JAI Lite Modular](#export-jai-lite-modular),
[JAI SABSA Draft](#export-jai-sabsa-draft),
[read-only access](#export-read-only-access-for-chatgpt-work) or
[persistent workflow management](#export-persistent-workflow-management).
For Claude and other compatible clients, use the existing Lite packages
where supported, evaluate the offline-verified Claude SABSA Draft format, or
[configure a local or remote MCP connection](mcp.md)
for read-only access or persistent workflow drafts. See [JAI Governed Workflow Execution](#jai-governed-workflow-execution)
for the status of the separate chat-connected execution option.

### Step 3 — start a fresh provider session

Open a **new** Claude Code or Codex session so it can discover the installed
commands or skills. Run the following checks in that provider conversation,
not in the system terminal.

### Step 4 — run the demo self-check

=== "Claude Code"

    ```text
    /demo check
    ```

=== "Codex CLI"

    ```text
    $workflow-demo check
    ```

The self-check uses temporary fictional fixtures to exercise the deterministic
demo tools, then removes its temporary workspace. It does not inspect your
project or prove that live provider workflows and every optional runtime
capability are ready. Inspect the report before continuing with the
[quick start](quick-start.md) to create the fictional demo inputs and complete
a first exercise. The sections below explain runtime dependencies, optional
tools, operator responsibilities and advanced installation choices.

For installation, backup and recovery, follow
[deployment and recovery](../operations/gen2-deployment-recovery.md). For a blocked
or unsupported engagement, follow [lifecycle recovery](../operations/lifecycle-recovery.md).
Installation does not import old acceptance or provision operator trust.

## Reconfigure JAI after installing additional tools

Installation and updates automatically run bounded, offline optional-tool
discovery after the managed files have been installed. Missing optional tools
do not invalidate a successful core installation. `--dry-run` writes nothing
and does not run the post-install probes.

After installing, upgrading or removing a tool, run with the Python environment
you intend to use for JAI:

```sh
python3 ~/.ai/it-role-house/tools/operator_actions.py configure --refresh
python3 ~/.ai/it-role-house/tools/operator_actions.py configure --refresh --dry-run
```

Both commands produce JSON without writing preferences or readiness caches.
`configuration_changed: false` is expected: automatic defaults are resolved at
use time, so no configuration file is needed. Keep an earlier report yourself
if you need a before/after comparison: save output with `> capabilities.json`,
then use `configure --refresh --compare capabilities.json` on the next run.
The optional `changes` lists are observations only, never input to selection.
The `python` field identifies the actual
interpreter; packages installed into a different virtual environment are not
available to it. Run the same command with that environment's Python to switch.

For example, a compatible WeasyPrint environment can report
`html_pdf: READY: actual WeasyPrint PDF conversion verified`, while a discovered
browser reports `AVAILABLE` with functional/sandbox readiness `NOT_VERIFIED`.
Executable version discovery alone is never READY. An unsuccessful optional
probe reports UNAVAILABLE or an operator action, not an installation failure.

- **Add WeasyPrint:** install the optional renderer requirements in your chosen
  virtual environment, then use its Python for refresh and publication.
- **Add LibreOffice:** refresh discovers `libreoffice` or `soffice` on PATH.
  Actual Office conversion is checked when rendering the real document.
- **Add Chromium:** refresh discovers the browser version; a real screenshot
  still must succeed inside the role's native sandbox before it counts as A.
- **Sandbox denial:** a detected tool does not grant access. After an observed
  failure, request exact category C host execution, not formal L0 approval.
- **Remove/upgrade tools:** refresh reports current availability. HTML auto
  selection rechecks WeasyPrint compatibility and can select LibreOffice for
  HTML when WeasyPrint is missing or incompatible; it never substitutes HTML
  rendering for native Office QA. Explicit backend/executable arguments remain
  explicit; remove those arguments or select `auto` to restore automatic choice.

Discovery includes Poppler, Pandoc, supported LaTeX engines, OpenSSL, provider
CLIs, pytest and MkDocs. Tools are optional for their respective functions.
Each version probe has a ten-second budget. Installation prints the full
capability JSON, selected Python and PATH, probe commands, durations, return
codes, separate stdout/stderr (up to 8000 characters each) and timeout/error
reasons. Doctor includes the underlying HTML conversion exception. The outer
installer budget is 150 seconds so ten slow tool probes and the 35-second doctor budget fit.
Missing programs and programs whose version probe failed both remain
`UNAVAILABLE`; use `executable` and `reason` to distinguish them. Browser
lookup currently uses CLI names on PATH, not macOS application bundles.
Reports include local paths; review them before sharing. No full environment
dump is collected. Redirect installation output to a local file when preserving
an observation for later comparison.

No packages, keys, trust pins or provider settings are installed by refresh.
Release support remains defined solely by `RELEASE-SCOPE.json`. Discovery does
not authorize an agent, certify confinement or activate privileged mutations.

## Audience

This section is written for an engineer, architect or administrator who needs a predictable local installation of AI IT House {{ JAI_VERSION }}.

## Which interface is used at each stage?

| Stage | Person and location | Automatic/runtime responsibility |
| --- | --- | --- |
| Install or update | Administrator runs `install.sh` or `install.cmd` in a **system terminal**, once per relevant installation. | Installer copies shared runtime and renders Claude commands/Codex skills; it does not ask the user to hand-wire each Python tool. |
| Use the product | Operator opens a new Claude/Codex session and types `/demo` / `$workflow-demo`, a named skill, or a natural-language request. | Provider skill/agent selects and executes permitted internal tools; the user receives results and evidence. |
| Diagnose deployment | Developer/admin may run direct self-tests in a **system terminal**, or ask the provider to do so if permitted. | Self-tests verify their technical invariants; they do not approve domain decisions. |
| Authorise L0 | In either provider, the human reviews and signs the exact request outside the AI sandbox. Native tool approval is not Fabric L0. | Runtime verifies the Ed25519 receipt, protected public trust and matching state, or fails closed. |

See [the interaction guide](../using/interaction-model.md) for normal work and [human authority](../operations/human-authority.md) for the reserved exception.

## Prerequisites

### Installation: standard library only

The installer needs **Python 3.10 or newer and an extracted release package**.
No preinstalled Python packages, `pip`, virtual environment or activated shell
profile are required to run `install.sh`, `install.cmd` or the Python installer.
Installation never installs dependencies or changes the host Python environment.
This applies to macOS as well as Linux and Windows.

Before writing files, installation validates `RELEASE-SCOPE.json` against the
maintained release-scope schema using a narrow standard-library validator.
It supports exactly that schema's const/enum, closed-object, unique-array and
patterned-string vocabulary. Malformed schemas or unsupported schema keywords
fail closed; validation is never skipped when a package is unavailable.

### Runtime workflows: additional dependencies

A successful copy/install does **not** mean contract workflows are ready.
Before running installed Agent/Policy, DCS or Artifact Contract validation,
provide `jsonschema>=4.18,<5` in the Python interpreter used by those workflows.
Version 4.18.0 introduced the reference-registry API used by the current protocol
loader. Existing installations within the supported range need not be replaced
solely to install JAI. Check current dependency advisories when maintaining your
environment; a minimum supported version is not a permanent security guarantee.
The [upstream security policy](https://github.com/python-jsonschema/jsonschema/security)
maintains only the latest release. Review newly published advisories when
selecting deployment dependencies; do not add network checks to each work step.
These broader schemas still use the full JSON Schema validator and fail closed
if it is absent. Doctor/installer discovery reports the missing runtime package
explicitly while retaining successful installation status.

Use an existing suitable OS package or Python environment. If you choose `pip`,
install only the needed runtime package with that interpreter's
`python -m pip install 'jsonschema>=4.18,<5'`, following its package-management
policy. A user-owned venv is an option when system Python is externally managed;
it is not an installation prerequisite, and unrelated packages need not migrate.
`requirements.txt` additionally contains documentation/build dependencies and is
not necessary just to copy/install JAI. No package is installed automatically.

Expert-reference listing, validation and resolution, and reference-assisted
content outlines additionally require `PyYAML>=6,<7` alongside
`jsonschema>=4.18,<5` in the interpreter running those tools. For that task,
provide both packages in your chosen environment, following its package
management policy. This does not make PyYAML an installer prerequisite or
require the broader qualification/test environment. See
[expert reference documents](../using/expert-reference-documents.md) for the
task-specific commands.

Normal workflow use also needs **Claude Code and/or a supported Codex CLI**.
Use the same intended workflow interpreter when running `configure --refresh`;
installer discovery preserves `-S` when installation was explicitly run with
site packages disabled, and identifies this mode in its diagnostics.

#### macOS: finish runtime setup when the validator is missing

At the literal end of installation output, after diagnostics and provider hook
notices, the installer independently checks its Python's runtime-validator
metadata. A missing or incompatible validator produces the setup block below.
Optional renderer/doctor failure cannot suppress this final check. If readiness
is unknown, the final block explicitly says **NOT VERIFIED**, gives a verification
command first, and makes setup conditional on its result; it does not claim the
package is missing. A compatible validator produces no redundant setup block.

The setup commands install the validator and its dependencies, not your unrelated
Python packages. From a terminal:

```sh
python3 -m venv "$HOME/.venvs/jai"
"$HOME/.venvs/jai/bin/python" -m pip install 'jsonschema>=4.18,<5'
"$HOME/.venvs/jai/bin/python" "$HOME/.ai/it-role-house/tools/operator_actions.py" configure --refresh
```

Then start a **new** session with the venv first on PATH; choose your provider:

```sh
PATH="$HOME/.venvs/jai/bin:$PATH" codex
PATH="$HOME/.venvs/jai/bin:$PATH" claude
```

The installed `python3` hooks and commands inherit that PATH. An already running
or GUI-launched provider may have a different environment; restart it with this
PATH before relying on those hooks. No `.bash_profile` edit is needed.
`JAI_PYTHON` selects the installer interpreter for that invocation only; it does
not persistently select the interpreter used by provider hooks. For a custom
installation destination, use the exact refresh path printed by the installer.
Linux and Windows need the same runtime dependency in their selected interpreter;
the installer gives a concise dependency notice rather than these macOS steps.

## Optional capabilities and additional setup

AI IT House is ready for normal use after installation of its core dependencies and a supported AI provider (Codex CLI or Claude Code).

**You do not need to generate security keys, configure an approval service, or install an Office renderer to start using JAI.**

Some advanced capabilities require additional tools or an action performed by a human operator.

### Additional tools

| Tool | When do you need it? | Installation requirement |
| --- | --- | --- |
| **WeasyPrint 70** | Generate PDF documents directly from JAI-produced HTML | Optional; recommended for HTML/PDF publication |
| **LibreOffice** | Render actual Word, PowerPoint and Excel files for visual quality review | Optional; can run outside the AI sandbox |
| **Chromium** | Browser screenshots of approved local pages | Optional; use a disposable profile and the effective sandbox |
| **Poppler** | Convert PDF pages to images for visual inspection | Optional; required for applicable page-image QA |
| **Pandoc** | Produce supported SABSA DOCX and LaTeX outputs | Optional |
| **XeLaTeX and fonts** | Compile LaTeX documents to PDF | Optional |
| **OpenSSL** | Sign and verify human approval decisions using the local L0 workflow | Required only when using signed local L0 approval |

Task-specific validation also uses lxml for EA XSD conformance and Pillow for image QA. Repository release CI is not required for local installation.

#### A clean optional renderer environment

Pyphen is a transitive WeasyPrint dependency for hyphenation, not a requirement
for installation or core workflows. A normal `pip install weasyprint` installs
Pyphen automatically as a dependency; no separate manual installation is normally
needed. An OS-provided package with working dependencies is acceptable. Doctor
reports the Pyphen version for diagnosis but does not reject a renderer merely
because that version differs from 0.17.x; actual HTML/PDF conversion determines
readiness. The current Python API backend requires WeasyPrint 70.
LibreOffice rendering does not need either Python package.

You may keep your existing Python for core work. A separate renderer interpreter
is an option when you need isolated packages, not an installation prerequisite.
On every platform, JAI first tries the WeasyPrint 70 CLI on PATH. This works
with the Fedora `weasyprint` CLI package (which depends on `python3-weasyprint`)
and macOS Homebrew `weasyprint`, even when the caller's Python cannot import
their packages. On Fedora, use `dnf install weasyprint` for the CLI; installing
only `python3-weasyprint` supplies the Python library and may not supply the CLI.
The CLI receives HTML through stdin, a fixed trusted stylesheet and deny-all
resource options (`--allowed-protocols ''`, `--no-http-redirects`,
`--fail-on-http-errors`). External CSS, custom font loading and entities are
also rejected before rendering. A fixed non-sensitive base URI ensures relative
resources resolve into URLs and are denied too, rather than silently skipped.
Its version probe has ten seconds and actual
conversion has twenty seconds.

If the CLI is absent, incompatible or cannot complete its version/startup probe,
JAI falls back to WeasyPrint 70 in the current Python interpreter. There is no
OS-specific interpreter discovery. Doctor uses the same selection and reports
the selected execution mode, CLI executable/version or Python version under
`renderer_dependencies.selected_renderer`. CLI-managed Python/Pyphen versions
are reported as unknown (`null`), rather than guessed from caller packages.
No venv or duplicate Python packages are needed for a working CLI.
Explicit LibreOffice bypasses WeasyPrint discovery. Automatic mode can use
LibreOffice if both WeasyPrint backends are unavailable. Resource denials,
conversion failures and conversion timeouts never trigger a weaker fallback.

The optional pip requirements select Pyphen 0.17.x to avoid an older Fedora
package's deprecated `pkg_resources` import. This clean-environment recipe is
an option, not a requirement to replace a working macOS package.

From the extracted package root, a human operator may create a disposable
virtual environment (normal user, no sudo):

```sh
python3 -m venv build/render-venv
build/render-venv/bin/python -m pip install -r requirements-rendering.txt "jsonschema>=4.18,<5"
build/render-venv/bin/python .ai/runtime/tools/operator_actions.py doctor
```

On Windows, use `build\render-venv\Scripts\python.exe` instead of
`build/render-venv/bin/python`. These commands install packages only into that
virtual environment, downloading from the configured Python package index.
The `build/` location is excluded from release packaging; do not place
custom virtual environments among maintained distribution resources.
The additional `jsonschema` package lets JAI validate runtime contracts in this
renderer environment. Installation and `configure --refresh` themselves do not
require it; doctor will report those runtime contracts as not ready without it. The documentation-building
packages in `requirements.txt` are not needed just to render HTML/PDF.
Review the requirements first. They do not modify system Python or JAI's
installed files. Use this interpreter for subsequent Python render commands;
creating a venv does not switch an already running provider's interpreter.

Doctor should report actual HTML/PDF conversion READY; Pyphen metadata is informational.
This package-local command checks the selected candidate, not an older public
installation. After installing that candidate, the same venv Python can invoke
`~/.ai/it-role-house/tools/operator_actions.py doctor` instead.
If native libraries or fonts are absent, consult the Fedora examples in
[the publication dependency matrix](../configuration/publication-stack.md#dependencies-by-task).
Fedora package versions vary; installing `python3-weasyprint` alone is not a
promise that its transitive Python dependencies match the supported environment.
Do not downgrade setuptools or edit system site-packages to hide a warning.

##### macOS and separate Python environments

If WeasyPrint is already installed through Homebrew and its CLI is on PATH,
JAI automatically uses it first, using the same selection as every other OS. No venv or
duplicate package installation is required. For a new optional HTML/PDF setup on
macOS, prefer the Homebrew package:

```sh
brew install weasyprint
python3 "$HOME/.ai/it-role-house/tools/operator_actions.py" configure --refresh
```

Homebrew supplies the formula's Python dependencies and native libraries.
If the CLI is unavailable but the current Python provides a working WeasyPrint
70 module, JAI uses that fallback and no additional setup is needed.

A separate pip environment is an **optional alternative if you do not choose
Homebrew**. Homebrew Python may refuse global `pip install` because it is
externally managed. In that case, create a user-owned renderer environment
from the extracted package root:

```sh
python3 -m venv "$HOME/.venvs/jai-render"
"$HOME/.venvs/jai-render/bin/python" -m pip install -r requirements-rendering.txt "jsonschema>=4.18,<5"
"$HOME/.venvs/jai-render/bin/python" "$HOME/.ai/it-role-house/tools/operator_actions.py" configure --refresh
```

WeasyPrint also requires native libraries such as Pango and usable fonts;
with Homebrew, install the host dependency using `brew install pango`. A venv
isolates Python packages; it does not supply native libraries or repair their
loader paths. Keep the reported conversion exception and doctor stderr if
conversion still fails.

A normal venv cannot see packages installed into the base Python. Install only
the packages required for the tasks you run inside it, including their transitive
dependencies. You do **not** need to copy all existing packages or move unrelated
tools into it. External programs such as LibreOffice, Pandoc and XeLaTeX remain
host programs discovered through the inherited PATH. `--system-site-packages`
can expose base Python packages, but weakens isolation and can reintroduce the
version conflicts this clean environment avoids.

No `activate` command or `.bash_profile` modification is required: explicit
interpreter paths work in any shell. If you choose to run installation with
this interpreter too, use `JAI_PYTHON="$HOME/.venvs/jai-render/bin/python" bash ./install.sh`.
This selects Python for that invocation only; it does not change the interpreter
used by an already running provider or by future bare `python3` commands.

WeasyPrint renders HTML/CSS, not DOCX/PPTX/XLSX. Actual Office visual QA
still needs an Office-compatible renderer and page images. It can use an
operator's separate host environment; see the
[complete rendering walkthrough](../operations/operator-walkthrough.md).

### Human approval (L0): When do I need security keys?

JAI supports a six-layer AI processing model (L1–L6). Some consequential decisions require an additional authority called **L0 — Human Authority**.

For example, an AI agent may prepare an architecture decision and recommend accepting a residual security risk. It may explain and document the recommendation, but it must not approve that decision on behalf of a human.

When formal L0 approval is required:

1. JAI prepares a request describing the exact decision and the state of the affected artefact.
2. The human operator reviews the request outside the AI sandbox.
3. The operator approves or declines the request using a separately protected signing key.
4. JAI verifies the returned signature and confirms that the approval applies to the current request and artefact state.
5. The workflow continues only if the required authorization has been verified.

#### What are the Ed25519 keys?

- **Private signing key:** used by the human operator to sign a decision. It must remain outside the AI agent's accessible files and must never be shared with the agent.
- **Public verification key:** allows JAI to verify the signature without accessing the private key. Its trusted configuration must also be protected against unauthorized changes.

These are **not API keys** for Codex, Claude, or an AI model provider.

The installer offers to create an Ed25519 private key at
`~/.local/share/jai-operator/private.pem`. Confirm the displayed `[Y/n]` prompt
with Enter, `Y` or `yes`; `n` or end-of-input leaves the key unchanged. Existing
keys are reported and preserved. `--force-genkey` offers replacement, still
requiring confirmation, and retains a private backup of the previous key.
`--force` alone never replaces a key. Dry runs and noninteractive installations
never generate keys; rerun the installer in your host terminal to confirm creation.

Newly created keys use a private directory (`0700`) and key mode `0600`;
an existing key is preserved without permission changes. Keep it outside the
agent sandbox; a conventional path does not itself enforce sandbox exclusion.
Generating a key does not enroll its public key or approve a decision. When JAI
needs a reserved L0 decision, it supplies an exact request and a host signing
command. The existing `operator_actions.py sign` uses this default key; optional
`--key /other/private.pem` selects another key. You still inspect the request
and type its exact approval or denial in the host console.

See [Human authority and escalation](../operations/human-authority.md) for key setup, approval, rejection, verification, troubleshooting and security limitations.

### Working with tools outside the AI sandbox

Codex and Claude may operate in restricted environments where some host operations are unavailable.

This is expected. JAI can request that a human perform a specific operation outside the AI sandbox without granting the AI broader permissions.

For example, when LibreOffice cannot execute inside the sandbox:

1. JAI prepares a rendering request identifying the exact source document.
2. The operator reviews and executes the requested conversion in a separate terminal.
3. The resulting document and execution evidence are provided to JAI.
4. JAI verifies the result and continues the publication workflow.

The same cooperation model can be used for approved software installation, Git maintenance and other host operations. These remain independent human actions, not an agent-operated privileged command service or automatic Fabric approval.

See [Operator workflows and security boundaries](../security/product-operations.md) for detailed procedures and limitations.

### Check which capabilities are available

On a supported Linux installation, run:

```bash
python3 ~/.ai/it-role-house/tools/operator_actions.py doctor
```

The diagnostic reports which supported capabilities are ready, which need an operator action, and which are unavailable or not verified.

A successful installation does not imply that all optional security or publication capabilities are configured. These can be enabled when needed.

### Security and deployment limitations

JAI relies on the effective sandbox and host permissions to restrict AI execution. Its role contracts and hooks provide additional controls but do not replace operating-system enforcement.

Autonomous privileged host and external-system mutations are not supported by this release. Optional host hardening may improve deployment security, but its effectiveness must be checked on the actual target environment.

For deployment details, see [Sandbox prerequisites](sandbox-prerequisites.md) and [Security boundaries](../security/product-operations.md).


## How installation manages provider assets

Installation renders provider-facing assets from the maintained, provider-neutral
canonical sources. It installs the shared runtime and the selected Claude or
Codex surfaces; individual Python tools do not need to be configured by hand.

### Provider-specific installation

=== "Claude Code"

    ```bash
    ./install.sh --claude-only
    ```

=== "Codex CLI"

    ```bash
    ./install.sh --codex-only
    ```

## Export ChatGPT Work Lite

The standard installer can build the JAI Lite Complete plugin ZIP
independently of the native installation. Run `./install.sh --export-chatgpt-lite` for the default
location or add a new destination directory. The Lite guide covers direct
download, supported export environments, integrity checks and workspace
import. [JAI Lite for ChatGPT Work](chatgpt-lite.md)

New exports produce `jai-lite-complete-<version>-chatgpt.zip`. Published
releases through 26.12.5 retain `jai-chatgpt-lite-<version>.zip`.

## Export JAI Lite Modular

Run `./install.sh --export-jai-lite-modular --dry-run` to preview all
ChatGPT Work modules. Omit `--dry-run` to write the ZIPs, catalogue and
verification files. Use `--module ID` to select a module, and repeat the
option for several modules. Select `--modular-target chatgpt`, `claude` or
`copilot`. Copilot exports include the corresponding setup configurations.
Use `--modular-agent selected` with one or more module IDs to generate a
complete Copilot declarative agent or `--modular-agent recommended` to export
the recommended complete agent family. Reusing the export directory adds
or updates checksum-managed files while preserving unrelated and previously
exported files. Preview changes with `--dry-run`.
The historical selectors `chatgpt-work` and `standalone-skill` remain supported.
[Module selection, export and import](jai-lite-modular.md)

## Export JAI SABSA Draft

Export the structured architecture draft skill separately from native JAI.
Choose `--sabsa-draft-target chatgpt` for private ChatGPT plugin installation or
`--sabsa-draft-target claude` for the Claude custom skill folder. Both formats
contain the same canonical SABSA Draft workflow and portable checkpoints.
Export requires a POSIX filesystem. Use Linux, macOS or Windows Subsystem for
Linux (WSL), with the [local source-export prerequisites](chatgpt-lite.md#export-from-the-standard-jai-archive).
Use a fresh destination and an existing parent directory.

```bash
./install.sh --export-jai-sabsa-draft "$HOME/jai-sabsa-draft-chatgpt" --sabsa-draft-target chatgpt --dry-run
./install.sh --export-jai-sabsa-draft "$HOME/jai-sabsa-draft-chatgpt" --sabsa-draft-target chatgpt
```

The export writes `jai-sabsa-draft-<version>-development-chatgpt.zip` or
`jai-sabsa-draft-<version>-development-claude.zip`, plus its manifest,
provenance envelope and SHA-256 checksum. Published platform ZIPs for version
26.12.6 and later omit `-development`. From 26.12.7 the release build includes both formats.
The installer needs no provider sign-in to build the files. Actual private
ChatGPT Work workflow use has been observed. The Claude layout is verified
offline and actual Claude interoperability remains unobserved. All draft
products carry **DRAFT / INCOMPLETE — NOT GOVERNED**.
[JAI SABSA Draft installation and checkpoint guidance](jai-sabsa-draft.md).

## Export read-only access for ChatGPT Work

Run `./install.sh --export-chatgpt-mcp-read-only "$HOME/jai-read-only-export" --dry-run` to preview a local
read-only export. Omit `--dry-run` to write the unbound ZIP, manifest, envelope,
software bill of materials (SBOM) and checksums. The export runs offline with
the source-build dependencies already installed. Linux and Windows Subsystem
for Linux (WSL) use the same shell entry point. The deployment
guide covers account eligibility, separate runtime setup and the limits of
qualification. [Read-only ChatGPT deployment](chatgpt-mcp-read-only.md)

New local exports produce the importable `jai-read-only-mcp-<version>-chatgpt.zip`.
The public download `jai-read-only-<version>-chatgpt.zip` contains that plugin
and its verification files. Published releases through 26.12.5 retain the
outer `jai-chatgpt-read-only-<version>.zip` and inner
`jai-chatgpt-mcp-<version>.zip`. Keep the inner ZIP and its matching metadata
together.

## Export Persistent Workflow Management

For platform-suffix distributions, download
`jai-persistent-workflow-management-<version>-chatgpt.zip` from the
matching GitHub Release. Published releases through 26.12.5 retain
`jai-persistent-workflow-management-<version>.zip`.
Verify its SHA-256 against that release's shared checksums. The
JAI **{{ JAI_VERSION }}** installer can also export the unbound persistent
workflow distribution offline on Linux x86-64 with the source-build
dependencies installed. Use a fresh destination with an existing parent.

```sh
./install.sh --export-chatgpt-persistent-workflow-management "$HOME/jai-workflow-export" --dry-run
./install.sh --export-chatgpt-persistent-workflow-management "$HOME/jai-workflow-export"
(cd "$HOME/jai-workflow-export" && sha256sum -c SHA256SUMS)
```

The export writes the ZIP with its licence, plus a manifest, provenance
envelope, software bill of materials and checksums. Remote use requires
separate configuration and authorization for the dedicated private connection.
The platform suffix identifies ChatGPT Work plugin installation. Claude and
other compatible MCP clients use the universal runtime and separately approved
connection configurations described below.
[Persistent workflow management](../operations/persistent-workflow-management.md)

## Prepare an MCP connection { #prepare-a-claude-mcp-connection }

Model Context Protocol (MCP) connects a compatible client to the JAI service.
Read-only Access and Persistent Workflow Management use the provider-neutral
local standard input/output (stdio) runtime on Linux or a separately approved
remote connection. Governed Workflow Execution uses the managed protected
listener. The universal archive supplies the shared server, configuration
preparation tools and canonical catalogue. Native installation of Codex or
Claude Code skills is a separate operation. Offline installation and export
require no provider account or live credentials.

Start with the [MCP overview and shared setup](mcp.md), then choose the client
registration guide for [ChatGPT](chatgpt-mcp.md), [Claude](claude-mcp.md) or
[Codex](codex-mcp.md).

## JAI Governed Workflow Execution

Chat-connected governed execution uses a dedicated protected Linux service. The common installer
sets up the native runtime and provider tools for supported local workflows.
An isolated native Codex author and an independent reviewer have completed a
handoff with both results accepted by the native validator. Local tests
cover managed startup, persistent jobs, operator authorization, bounded
Codex worker execution and purpose-separated receipt authorization.
JAI 26.12.5 adds Claude Code, OpenAI API and Anthropic API carriers using the same
durable jobs, native result validation and human authority mechanisms.
Actual Claude Code, OpenAI API and Anthropic API worker execution still require separate qualification.
The [native setup](#install-and-start-your-first-session) remains available
independently.

### Export the unbound candidate

For platform-suffix distributions, look under the matching GitHub Release's
assets for `jai-governed-workflow-execution-<version>-chatgpt.zip` with the qualified Codex
route and locally verified additional carriers. Published releases through
26.12.5 retain `jai-governed-workflow-execution-<version>.zip`. Verify the
download using the matching [release checksums](../reference/versioning.md#verify-a-download).
The `-chatgpt.zip` suffix identifies the client plugin installation format.
The execution carrier is selected independently on the service host. A Claude
remote connection uses its separately approved configuration with the common
runtime.
To build the matching source candidate locally from a Linux checkout, use a
fresh destination with an existing parent.

```sh
./install.sh --export-jai-governed-workflow-execution "$HOME/jai-governed-candidate" --dry-run
./install.sh --export-jai-governed-workflow-execution "$HOME/jai-governed-candidate"
(cd "$HOME/jai-governed-candidate" && sha256sum -c SHA256SUMS)
```

The export includes the unbound ZIP, tool definitions, a connection-binding
template, provenance, a software bill of materials, and checksums. Building
and verifying it offline requires no customer account or connection. The
exact qualification of the unbound ZIP is recorded separately from its
packaged capability declarations. A customer deployment requires independent approval
of its exact connection, access controls, and runtime before serving tools.

To remove unchanged files owned by this export, run
`sh ./uninstall.sh --remove-jai-governed-workflow-execution-export "$HOME/jai-governed-candidate"`.

### Export the offline preview

On Linux, including Windows Subsystem for Linux (WSL), run these commands
from the source checkout containing the preview exporter. Use a fresh
destination with an existing parent directory.

```sh
./install.sh --export-jai-governed-workflow-execution-preview "$HOME/jai-governed-preview" --dry-run
./install.sh --export-jai-governed-workflow-execution-preview "$HOME/jai-governed-preview"
(cd "$HOME/jai-governed-preview" && sha256sum -c SHA256SUMS)
```

The export runs offline and writes selected implementation sources in a ZIP
with a licence, plus a manifest, provenance envelope, software bill of
materials and checksums. Its local platform-specific engineering preview ZIP is
`jai-governed-workflow-execution-26.12.4-preview-chatgpt.zip`, using the preview's
declared version. Earlier exports use
`jai-governed-workflow-execution-preview-26.12.4.zip`. The archive supports
source inspection and build verification only. Its manifest records the unbound,
unqualified status. This preview stays outside the public release inventory.
Binding, runtime activation and live tools are disabled.

To remove the unchanged files listed in the preview checksum manifest, run
`sh ./uninstall.sh --remove-jai-governed-workflow-execution-preview-export "$HOME/jai-governed-preview"`.

### Production activation requirements

The original deployment uses an eligible ChatGPT Work workspace and private
connection for the authorized operator. JAI 26.12.5 also
supports separately admitted Claude remote connections. The JAI backend on
the operator's Linux host stores workflow state and runs the administrator's
selected execution carrier using the enrolled account and configured model.
Codex remains the default. Claude Code uses its approved native client and
account. Direct OpenAI or Anthropic API execution is an explicitly enabled
alternative using a protected API key for the authorized API project or
workspace and model. Both API routes operate without an installed or signed-in
Codex or Claude Code client. The
Model Context Protocol (MCP) client, connection authentication and worker
account are configured independently. Configure operational limits and enroll the
protected human signer for the decisions the workflow requires. Offline
installation or export and live activation are separate operations.
[Operator requirements](../operations/governed-dispatch.md#jai-governed-workflow-execution)
· [Human authority](../operations/human-authority.md).

The product and unbound distribution can be qualified using applicable
verified component evidence, including actual isolated author and reviewer
captures. Activation additionally requires an independently approved
deployment for the exact package, host, runtime, workspace, connection and
operator. Local startup and the integrated dispatch boundary have been
verified with an isolated fixture. Actual customer connections and remote
governed invocation remain deployment-specific. The existing actual Codex
capture evidence applies to its observed environment. Claude Code needs its
own native capture and isolation evidence before production operation. Each direct API carrier needs its own actual accepted author and independent
reviewer captures and applicable bounded execution qualification.
Any new live model qualification run requires its own owner authorization
for the worker and test scope.

Running a workflow may consume provider usage allowances or incur charges.
You or your administrator manage provider billing and spending settings.
Operational limits control the work and do not guarantee its cost.
[Provider usage and billing](deployment-options.md#check-access-and-costs-before-choosing).

## Installer options

| Option | Effect |
| --- | --- |
| `--dry-run` | Validate and show the file delta without writing. |
| `--force` | Back up and replace locally modified or colliding managed files. |
| `--force-genkey` | Offer replacement of the default operator key, with confirmation and a private backup; does not change public trust. |
| `--claude-only` | Install/update only the Claude-facing surface plus common runtime. |
| `--export-chatgpt-lite [DIRECTORY]` | Export JAI Lite Complete for private import. Defaults to `exports/chatgpt-lite/` in the resolved installation house. An explicit directory requires an existing parent. Supports `--dry-run`. |
| `--export-jai-lite-modular [DIRECTORY]` | Export or incrementally update JAI Lite Modular. Defaults to `exports/jai-lite-modular/` in the resolved installation house. Accepts `--module ID`, `--modular-target`, `--modular-agent selected` or `--modular-agent recommended`, `--modular-policy PATH`, `--dry-run` and `--force` for backed-up eligible conflicts. |
| `--export-jai-sabsa-draft [DIRECTORY]` | Export the development ChatGPT plugin or Claude custom skill format. Defaults to `exports/jai-sabsa-draft/` in the resolved installation house and target `chatgpt`. Accepts `--sabsa-draft-target chatgpt` or `claude` and `--dry-run`. |
| `--export-chatgpt-mcp-read-only [DIRECTORY]` | Export the unbound read-only ChatGPT Work distribution. Use a fresh directory with an existing parent for an explicit export location. Supports `--dry-run`. |
| `--export-chatgpt-persistent-workflow-management [DIRECTORY]` | Export the unbound persistent workflow management distribution. Use a fresh directory with an existing parent for an explicit export location. Supports `--dry-run`. |
| `--export-jai-governed-workflow-execution-preview [DIRECTORY]` | Export the unbound source and build preview on Linux. An explicit directory requires an existing parent. Supports `--dry-run`. |
| `--export-jai-governed-workflow-execution [DIRECTORY]` | Export the unbound governed execution distribution candidate on Linux. An explicit directory requires an existing parent. Supports `--dry-run`. |
| `--codex-only` | Install/update only the Codex-facing surface plus common runtime. |
| `--no-claude-md` | Do not add/update the managed AI IT House block in `~/.claude/CLAUDE.md`. |
| `--no-codex-agents` | Do not add/update the managed AI IT House block in `~/.codex/AGENTS.md`. |
| `--no-hooks` | Do not install provider hook snippets. |
| `--model-config <file>` | Merge a JSON model-routing override into the package defaults. |

## Managed installation locations

```text
~/.ai/it-role-house/    common runtime, roles, workflows, schemas, tools and policies
~/.claude/              Claude-native agents, commands, skills and hooks
~/.codex/skills/        Codex-native skills and compatibility surfaces
```

The operator-confirmed signing key lives separately at
`~/.local/share/jai-operator/private.pem`; it is not managed package content and
ordinary updates preserve it. Unsupported historical Fabric ledgers are
archive-only, never executable or imported acceptance. Configure purpose-specific
public enrollment separately when signed authority is needed, following
[human authority](../operations/human-authority.md).

**Optional administrator/developer diagnostics** (these are **not** required after every successful provider command):

```bash
python3 ~/.ai/it-role-house/demo/demo.py check
python3 ~/.ai/it-role-house/tools/model_router.py self-test
python3 ~/.ai/it-role-house/tools/provider_parity.py
```

## What a successful installation should give you

A successful installation should make these capabilities available immediately:

- role-aware advisory work;
- workflow commands such as `/analyse`, `/review`, `/diagnose`, `/sabsa`, `/publish`;
- demo estate setup;
- managed publication and Fabric tooling;
- stable local paths for the common runtime and provider surfaces.

For complete host-side procedures, see the [exact operator walkthrough](../operations/operator-walkthrough.md).

## Local QA and human intervention

Use A / AUTO for role-authorized local work inside the actual sandbox. B is
an observed native permission request; C is an exact operator host task. Neither
is Fabric L0. D is a separately signed consequential decision; it may precede C.
Every B/C/D request must include the complete action and reason inline before
linking details. See [execution routes and boundaries](../security/product-operations.md)
and the [full operator guide](../operations/operator-walkthrough.md).
