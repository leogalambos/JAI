# Update or remove JAI

Choose the instructions for your setup. For an installation on your computer,
start with [Updating to a new release](#updating-to-a-new-release). For the
chat plugins and their export files, follow
[JAI Lite Complete](#chatgpt-work-lite-exports),
[JAI Lite Modular](#jai-lite-modular-exports),
[read-only access in ChatGPT Work](#read-only-chatgpt-exports),
[local and remote MCP connections](claude-mcp.md#update-and-remove) or
[JAI Persistent Workflow Management](#persistent-workflow-management-exports),
[JAI Governed Workflow Execution](#governed-workflow-execution-exports) or
[JAI SABSA Draft](jai-sabsa-draft.md#update-or-remove-the-skill).

The current Lite Complete, read-only, persistent workflow and governed
export cleanup commands recognise both the platform-suffix filenames and the
original versioned names. Use the export's matching verification files and
checksum manifest. Keep published filenames and original verification records
together when restoring a historical release.
[Current and historical package names](../reference/versioning.md#platform-specific-distribution-filenames).

## Updating to a new release

Updating is performed by the same installer used for a fresh deployment. Start with a dry run:

```bash
./install.sh --dry-run
```

The installer is state-aware and hash-aware. It distinguishes:

- new package files;
- changed package-owned files that were not locally modified;
- unchanged package-owned files;
- obsolete package-owned files;
- locally modified managed files;
- pre-existing unowned collisions.

If conflicts exist, the update stops unless you pass `--force`.

## Forced update and backups

```bash
./install.sh --force
```

Before replacing or removing conflicting managed paths, the installer backs them up under:

```text
~/.ai/backups/<timestamp>/
```

## Installation state

The runtime records managed ownership in:

```text
~/.ai/it-role-house/install-state.json
```

This state is what allows safe updates and safe uninstalls.

## ChatGPT Work Lite exports

Manage the imported plugin in ChatGPT Work. To clean up a local export, preview
the removals and then run the same command without `--dry-run`. Use the default
path below or substitute your custom export directory. Run these commands from
the extracted JAI archive or checkout on the same supported export environment.
[JAI Lite for ChatGPT Work](chatgpt-lite.md#import-update-and-remove)

```bash
bash ./uninstall.sh --remove-chatgpt-lite-export ~/.ai/it-role-house/exports/chatgpt-lite --dry-run
bash ./uninstall.sh --remove-chatgpt-lite-export ~/.ai/it-role-house/exports/chatgpt-lite
```

Cleanup uses the export's `SHA256SUMS` to remove matching files, keeps edited
or unrelated files, and removes the directory if it is empty.

## JAI Lite Modular exports

To update or roll back an imported module, verify the intended version and
replace it in the provider's plugin or skill manager. Remove any module you
no longer need from that same manager.
[Manage imported modules](jai-lite-modular.md#use-update-or-remove-modules)

To remove a local export, use the directory from your original export.
The cleanup checks versioned platform checksum files, removes matching files
(including complete Copilot agent ZIPs and setup documents), and preserves
edited or unrelated files. When the directory contains several platforms or
versions, cleanup covers those managed export families. Preview the intended
removals with `--dry-run` first. Backups from explicit conflict replacement
are outside the managed export inventory. Retain them as long as needed.

~~~sh
./uninstall.sh --remove-jai-lite-modular-export "$HOME/jai-modular" --dry-run
./uninstall.sh --remove-jai-lite-modular-export "$HOME/jai-modular"
~~~

## Read-only ChatGPT exports

Run these commands from the JAI source tree on Linux or WSL. Substitute your
export directory if you used a custom destination or installation house.

```bash
sh ./uninstall.sh --remove-chatgpt-mcp-read-only-export "$HOME/jai-read-only-export" --dry-run
sh ./uninstall.sh --remove-chatgpt-mcp-read-only-export "$HOME/jai-read-only-export"
```

Cleanup uses `SHA256SUMS` to remove matching distribution files and preserves
edited or unrelated files. Follow the deployment teardown procedure separately
for the ChatGPT registration, tunnel, daemon and private binding. To roll back
an export, select the previously verified distribution from its original
directory and verify its checksums before use. [Read-only deployment teardown](../operations/read-only-chatgpt-setup.md#troubleshoot-and-maintain)

## Persistent Workflow Management exports

On Linux x86-64, use the matching source to verify a new export before
replacing a bound deployment. An updated package and runtime require a new
binding and a fresh approval for the changed deployment. Keep the existing
deployment and draft backups until the new setup is verified.
[Persistent workflow management](../operations/persistent-workflow-management.md)

To clean up the local export, preview the removals and run the same command
without `--dry-run` when ready.

```sh
sh ./uninstall.sh --remove-chatgpt-persistent-workflow-management-export "$HOME/jai-workflow-export" --dry-run
sh ./uninstall.sh --remove-chatgpt-persistent-workflow-management-export "$HOME/jai-workflow-export"
```

Cleanup removes checksum-matching export files. Follow the [private connection
teardown](../operations/read-only-chatgpt-setup.md#troubleshoot-and-maintain)
for the ChatGPT registration and tunnel, applied to the separate persistent
listener. The administrator must withdraw the persistent deployment approval.
Retain verified backups of the persistent state and any native engagement
journals according to the organization's retention policy.

## Governed Workflow Execution exports

Resolve active or uncertain jobs through the [governed service reconciliation
procedure](../operations/governed-dispatch.md#managed-service-and-job-enrollment)
before removing runtime or state needed to establish their disposition. Stop
the listener and withdraw its deployment approval. Remove only the JAI
connection and plugin entries from the host or provider. Revoke dedicated
connection and API credentials where used. Retain the native engagement
journals, approved material, and verified durable job records for the required
retention period. The administrator separately manages the protected human
signing keys under the applicable authority policy.

To remove a local governed export, preview its exact owned-file list and
repeat without `--dry-run` when ready. The preview export has separate cleanup.

```sh
sh ./uninstall.sh --remove-jai-governed-workflow-execution-export "$HOME/jai-governed-candidate" --dry-run
sh ./uninstall.sh --remove-jai-governed-workflow-execution-preview-export "$HOME/jai-governed-preview" --dry-run
```

Updates and rollbacks use the matching verified distribution and runtime with
fresh deployment approval when their exact configuration or source changes.
Keep the original authorization and job records until reconciliation and
retention obligations are met.

## Local MCP client connections

Close the client to stop the local server. Remove only the JAI server entry
from the client's configuration and have the machine administrator withdraw
the corresponding local deployment approval. Preserve any unrelated client
entries and keep or delete the private JAI preparation directory and its
state according to your retention requirements. To update, prepare the
new release in a fresh directory, verify the product and obtain separate
approval for the changed deployment. The
[MCP connection guide](claude-mcp.md#update-and-remove) gives the provider
steps and backup requirements for both local and remote connections.

## Model override strategy

Do not edit the packaged registry directly. Keep local model policy in:

```text
~/.config/ai-it-house/models.json
```

or point `AI_HOUSE_MODEL_CONFIG` to an organisation-managed file.

## Uninstalling

!!! important
    The uninstaller is intended to run from the extracted release package. It is **not** copied into the protected common runtime.

=== "Linux / macOS"

    ```bash
    ./uninstall.sh --dry-run
    ./uninstall.sh
    ```

=== "Windows"

    ```bat
    uninstall.cmd --dry-run
    uninstall.cmd
    ```

### Uninstaller options

| Option | Effect |
| --- | --- |
| `--dry-run` | Show what would be removed without making changes. |
| `--force` | Remove locally modified managed files after backup. |
| `--remove-key` | Also remove the Fabric authority key created by installation. |
| `--remove-chatgpt-lite-export DIRECTORY` | Remove matching files from one local Work Lite export. Supports `--dry-run`. |
| `--remove-jai-lite-modular-export DIRECTORY` | Remove matching ZIPs, complete agents, setup documents, catalogues and verification files from managed Modular export families. Supports `--dry-run`. |
| `--remove-chatgpt-mcp-read-only-export DIRECTORY` | Remove matching files from one local read-only ChatGPT Work export. Supports `--dry-run`. |
| `--remove-chatgpt-persistent-workflow-management-export DIRECTORY` | Remove matching files from one local persistent workflow export. Supports `--dry-run`. |
| `--remove-jai-governed-workflow-execution-export DIRECTORY` | Remove matching files from one local governed export. Supports `--dry-run`. |
| `--remove-jai-governed-workflow-execution-preview-export DIRECTORY` | Remove matching files from one local engineering preview export. Supports `--dry-run`. |

### Default uninstall behaviour

- unchanged package-owned files are removed;
- user-created or untracked files are preserved;
- locally modified managed files are preserved unless `--force` is explicit;
- only recorded managed settings and hooks are removed.
