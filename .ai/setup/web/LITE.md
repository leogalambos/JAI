# JAI Lite packager

See the [user guide](../../../docs/getting-started/chatgpt-lite.md) for private
import and the [versioning manual](../../../docs/reference/versioning.md) for
GitHub release preparation. Use the standard installer to create the ZIP and
its verification sidecars from a checkout or extracted universal archive.

To verify a Lite ZIP against canonical sources, run this from the source
root with the same Python environment as the build. Set `stem` to the path to
the ZIP without its extension.

```sh
python3 -B .ai/setup/web/lite_package.py --root . verify \
  --archive "$stem.zip" --manifest "$stem.manifest.json" \
  --envelope "$stem.envelope.json"
```

The verifier reconstructs the catalogue projection and compares the ZIP and
both sidecars byte for byte. The archive uses uncompressed ZIP members with
stable order, mode and timestamps. The manifest joins output digests to
canonical source and compiler inputs. A universal archive preserves the
source revision, state and canonical input digest without recreating a Git
repository. A source tree with neither Git nor a recorded identity is
reported as unversioned. Treat the whole universal archive and its checksum
as the distribution provenance boundary.

The Markdown entry skill contains the complete Work route. A separate local
standard-library reader supports typed selection for inspection. Run it from
an extracted, verified ZIP with the catalogue manifest SHA-256 from the
package manifest.

```sh
python3 skills/jai-lite/scripts/lite_route.py --manifest-sha256 "$ROUTE_MANIFEST_SHA" \
  context workflow production-change --step 1 --variant normal/aws
```

This reader has no host qualification for in-Work script execution.

## Modular exports

The [default packaging policy](lite-modular-policy.json) assigns canonical
categories and workflows to stable module IDs. Existing category members
follow their canonical category. An explicitly assigned role branch moves
its named role and descendants to the assigned module. A new workflow with
fixed role endpoints receives a separate stable ID when the policy has no
explicit assignment. Workflows with dynamic endpoints only need a policy
assignment. The export includes all fixed role endpoints named by steps
and variants, plus their guards and scoped references.

Each ZIP counts against the configured member and byte limits. If a module
outgrows its budget, use the diagnostics to move an intact workflow, a
category or a `role_branches` entry to its own policy module. Preserve
existing module IDs for the professional scope they still own. The exporter
rebuilds the role dependencies of each affected module automatically.

Run the matching exact-byte check for an isolated local export:

```sh
python3 -B .ai/setup/web/lite_modular.py --root . verify --directory "$export"
python3 -B .ai/setup/web/lite_modular.py --root . verify --directory "$skills" --target claude
```

For Copilot, use `--target copilot`; the root-layout ZIPs and setup documents
share the same exact-byte verification contract. The historical selectors
`chatgpt-work` and `standalone-skill` remain aliases for `chatgpt` and `claude`.
To verify complete recommended agent exports, also pass `--agent-mode recommended`.
For a selected complete agent use `--agent-mode selected` and repeat its module IDs.
Each complete agent embeds the already generated skill resources and shares the
canonical configuration fields. Use the corresponding versioned checksum file
to verify an accumulated multi-platform or multi-version export directory.

For a selected or policy-overridden export, repeat the corresponding
`--module ID` selections or pass the same policy with `--policy PATH`.
The portable reader verifies the whole consolidated member against the
allowlist before returning the requested workflow variant or source skill
section. Its result binds both the original archive member and the selected
bytes.
