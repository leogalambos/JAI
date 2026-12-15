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
