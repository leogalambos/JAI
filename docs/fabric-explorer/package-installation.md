# Install the standalone viewer

The viewer is optional and installs separately from the JAI command-line tools.
Installing, upgrading or removing the viewer does not change the CLI installation.
The application runs offline without Node.js, Python, npm or a compiler.

Packages are target-specific: Linux x64/arm64 and macOS x64/arm64 use tar.gz;
Windows x64 uses ZIP. A package contains the Electron runtime, the compiled
application, an installation-only helper, notices and an inventory. Required
operating-system desktop libraries remain prerequisites. Building and inspecting
a target package does not establish native support: Windows and macOS native
qualification remains deferred.

Obtain the archive, asset manifest and generated installation script together
from the reviewed release channel. The script embeds the exact archive and
manifest SHA-256 digests and verifies both before extraction or execution.
Current release metadata binds the package to the clean source revision and
release tag. The manifest also identifies its runtime, inventory, SBOM and
notices. Use the published checksums to verify the downloaded installation
files. The reviewed channel establishes trust in the installation script and
its fixed digests.

Historical version 1 release manifests retain their original detached Ed25519
signature and trusted distributor public key requirements. The manifest is
limited to 64 KiB, the historical signature to exactly 64 bytes, and the
historical public-key file to 16 KiB. Development packages retain development
metadata and require explicit development permission.

## Preview and install

On Linux/macOS, run the supplied shell script with `--dry-run` first, then without
that option to install. On Windows, use the supplied PowerShell script with
`-DryRun`, then without it. Dry-run reads and hashes local inputs and checks the
platform; it does not download, extract, execute Electron or write application
state. A missing local asset fails without changing the current installation.
No installation operation downloads dependencies or compiles software.

For an explicitly labeled unsigned development package, add
`--allow-development` on Linux/macOS or `-AllowDevelopment` on Windows. Use this option only for local development packages.

The default binary locations are:

| Platform | Installation root | Separate application preferences/data |
| --- | --- | --- |
| Linux | `${XDG_DATA_HOME:-~/.local/share}/jai-fabric-explorer/install` | `${XDG_CONFIG_HOME:-~/.config}/JAI Fabric Explorer` |
| macOS | `~/Applications/JAI Fabric Explorer` | `~/Library/Application Support/JAI Fabric Explorer` |
| Windows | `%LOCALAPPDATA%\JAI Fabric Explorer Install` | `%APPDATA%\JAI Fabric Explorer` |

Run `launch-viewer` in the installation root on Linux/macOS, or
`launch-viewer.cmd` on Windows. The launcher directly starts the packaged native
application. It does not run a Node bootstrap. Linux establishes the private,
application-declared cache before Electron starts, disables Mesa shader-cache
writes and selects the memory GSettings backend. Do not bypass Electron's sandbox
with `--no-sandbox`.

## Upgrade, rollback and remove

Close the viewer before changing its installed files. Run the new package's
installation script to upgrade. It verifies the payload, stages a complete
immutable version and atomically replaces the active-version pointer. The
previous version remains available. Bad hashes, wrong architecture, unavailable
assets and failed staging leave the existing active version intact.

Keep the verified archive and installation script for offline management. The
helper runs from a temporary extracted runtime, allowing removal of installed
files without trying to delete the executing Windows binary.

| Operation | Linux/macOS option | Windows option |
| --- | --- | --- |
| Roll back | `--rollback` | `-Operation rollback` |
| Remove binaries and launchers | `--uninstall` | `-Operation uninstall` |
| Separately delete application preferences/data | `--purge-preferences` | `-Operation purge` |

Add the relevant dry-run option to preview any operation. Uninstall preserves
preferences/data and unrelated files. Purge is a separate deliberate action; it
removes the viewer's configured preferences/data directory. Unsigned development
management still requires the explicit development option.

An interrupted operation can leave an exclusive `.install-claim` or an owned
`.stage-*` directory. The installer fails closed instead of guessing whether
another process is active. Close other installer processes, preserve any useful
logs, and inspect only this viewer's installation root before removing its stale
claim/staging data. Never remove unrelated directories or alter source journals.
The active pointer is never deleted before replacement; a completed pointer
publication selects a complete version even if later reporting is interrupted.

Native release qualification and applicable operating-system signing and
notarization remain separate prerequisites for the target.
