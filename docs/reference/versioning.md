# Product version and release tags

## One product version authority

The root `VERSION` file is the only authority for the product version. Its format
is `YY.MM.VV`; the prepared version is **{{ JAI_VERSION }}**. Preparing source or building
documentation does not publish a release. Documentation follows the source
`VERSION` and may be newer than an installed published package.

Edit `VERSION`, then synchronize and inspect the maintained projections:

```sh
python3 scripts/versioning.py sync --root .
python3 tools/generate_infrastructure_guidance.py
python3 scripts/versioning.py check --root .
```

Do not edit product-version projections individually. Synchronization updates:

- `.ai/VERSION` and `.ai/runtime/VERSION`;
- current product-version fields in the role and workflow catalogues and the
  optional evaluation-package descriptor;
- the generated runtime release manifest;
- generated resource-inventory sections in the source and runtime READMEs and
  the public compatibility reference.

The infrastructure guidance generator refreshes the packaged role projection at
`.ai/setup/role-projection.json` from the synchronized sources.

The installed CLI guide has one maintained source:
`docs/reference/installed-cli-guide.md`. In the source tree,
`.ai/runtime/GUIDE.md` is a symbolic link to that document. Installation and
archive construction materialize its bytes so installed help does not depend
on the checkout. Version synchronization does not create a second editable guide.

MkDocs expands `{{ JAI_VERSION }}` from the authoritative product version while
building the site. Generated HTML is not edited afterward.

## Contract identities and history

A product version is separate from a schema, protocol, journal or artifact-contract
version. Change those identities only when their own contracts change. Updating
`VERSION` must not rewrite existing records or make historical acceptance apply
to new inputs. A domain registry's origin version is also distinct from the
current product version and remains unchanged unless its model changes.

## Local preparation

After completing the public changelog and reviewing the synchronized source,
run comprehensive regressions locally before publication:

```sh
python3 scripts/prepublish.py --root .
```

This entry runs the complete maintained `tests/` directory with verbose,
unbuffered pytest output, stops at the first failure and reports slow tests. It
preserves the test process exit status; an incomplete or failing run is not a
successful local preflight. Install the test dependencies from
`requirements-ci.txt` and the native tools needed by the maintained tests in
your local environment. This is an operator-run prerequisite, not a signed
receipt or a remotely inferred approval.

Validate documentation and construct a local candidate when needed:

```sh
python3 .ai/runtime/tools/generate_docs.py --check --root .
python3 tools/generate_infrastructure_guidance.py --check
python3 .ai/runtime/tools/docs_contract.py --root .
python3 -m mkdocs build --strict
python3 .ai/runtime/tools/release_bundle.py build --root . --dist dist
```

The packaging command validates current source contracts and produces
`ai-it-house-universal-{{ JAI_VERSION }}.zip` and its `.sha256` checksum in a fresh output
directory. Existing outputs are not overwritten. Private inputs, local journals,
private keys, repository test fixtures, build trees, obsolete code and archived
development reports are excluded. A local build reads checkout provenance when available. Run the
comprehensive local regressions separately before release.

## Tag-driven publication

Publication is a separate operator action. First commit and push the reviewed,
synchronized source to `main`. Prepare and qualify the Lite candidate for that
commit, then create and push the annotated tag with the approved artifact details
as shown below.

The `release@YY.MM.VV` tag is the publication trigger. GitHub Actions requires
that the tagged commit is on `main` and that its version matches the committed
`VERSION`. GitHub performs bounded source, policy, registry, documentation and
archive checks. It installs source and documentation dependencies, builds the
public site and constructs the universal archive, checksum and SPDX inventory.
It also verifies the approved Lite distribution against the tagged source.
Comprehensive regressions and Office renderer checks belong to the local
prepublication step. A separate publication job creates the GitHub Release
with the universal and Lite distributions after validation succeeds. For
26.12.2, the workflow creates a draft. The release owner adds the authorised
read-only distribution and publishes the completed draft. An existing release
is protected against replacement.

The SPDX inventory describes source files and declared dependencies, rather than
claiming a complete observed dependency environment. GitHub build attestations
are attached where supported by the repository. A checksum alone identifies
bytes; it is not a signature. These build controls do not grant business
acceptance or release permission for an output produced by a JAI engagement.

Corrections to a published release require a new product version and tag.
Pushing documentation changes to `main` can publish the site independently
of the release draft.

## Host the public documentation

MkDocs builds the public site from the `docs/` source. The repository's
Pages workflow builds documentation for pull requests and publishes from
`main`. In GitHub, select **Settings → Pages → Build and deployment →
GitHub Actions** and restrict the Pages environment to `main`.

The homepage links to the repository's Releases page so it works before a
first release. The build obtains the repository name from the Git remote or
the Actions environment. To preview the site from an extracted archive
without a Git remote, set the repository name explicitly.

```sh
JAI_GITHUB_REPOSITORY=YOUR_OWNER/JAI python3 -m mkdocs build --strict
```

Protect release tags and the main branch. Check that the documentation is
suitable for public access before pushing changes to the deployment branch.

## Read-only ChatGPT Work distribution

The owner prepares the read-only package from the clean release commit
using the offline [read-only export](../getting-started/chatgpt-mcp-read-only.md).
The release manifest must bind the exact ZIP, matching verification files and
approved distribution scope. The authorised distributor signs the final
manifest bytes with an enrolled Ed25519 key. With OpenSSL 3, the signing
and verification steps are:

```sh
openssl pkeyutl -sign -inkey "$JAI_DISTRIBUTOR_KEY" -rawin \
  -in RELEASE-MANIFEST.json -out RELEASE-MANIFEST.json.sig
openssl pkeyutl -verify -pubin -inkey "$JAI_DISTRIBUTOR_PUBLIC_KEY" -rawin \
  -in RELEASE-MANIFEST.json -sigfile RELEASE-MANIFEST.json.sig
sha256sum -c SHA256SUMS
```

Keep the signing key outside the source and build. Verify the signed manifest
against the release artifacts, the authorised distributor key and the owner's
approval for the exact release destination. Attach the ZIP, its matching
sidecars and the signed manifest to the draft before publication.

## ChatGPT Work Lite distribution

Use **Build JAI Lite release candidate** in GitHub Actions. The workflow must
be on the default branch. Dispatch it at the reviewed source ref whose
`VERSION` matches the intended release tag. The read-only workflow checks the
source, builds from the selected commit, verifies the ZIP and sidecars, and
tests export from the extracted standard archive. Download the seven versioned
assets from the completed run and retain its run ID. The build summary
includes the run ID and release manifest SHA-256. Use the artifact before its
14-day retention period ends.

For a local comparison, run the installer export from the reviewed checkout
and from a fresh extraction of its universal archive. Use the same Python
and dependencies for both builds, and use fresh output directories. For each
export, check its `SHA256SUMS` from the output directory, then compare the ZIP,
package manifest and digest envelope byte for byte.

Leave both optional digest inputs empty when preparing a candidate for
qualification. If current evidence already applies to the exact ZIP and
target, supply both `qualified_zip_sha256` and
`qualification_scope_sha256`. The workflow verifies the ZIP digest and
records the external evidence reference. Qualification is evaluated separately
for the exact workspace and artifact.

Approve publication after verifying the exact GitHub-built candidate,
its reproducibility, canonical source identity, target qualification and
manifest digest. The owner may publish the ChatGPT Work Lite assets unsigned
on the official GitHub Release.

From the reviewed checkout at the candidate's commit, use Python 3.11 or
later to verify the candidate and compare the release manifest digest with
the approval record. Set `ASSET_DIR` to the directory containing the seven
downloaded files and `LITE_RUN_ID` to the successful Actions run ID.

```sh
version=$(git show HEAD:VERSION)
stem="jai-chatgpt-lite-$version"
python3 scripts/prepare_lite_release.py --verify "$ASSET_DIR/$stem.release-manifest.json" \
  --source-revision "$(git rev-parse HEAD)"
python3 -B .ai/setup/web/lite_package.py --root . verify \
  --archive "$ASSET_DIR/$stem.zip" --manifest "$ASSET_DIR/$stem.manifest.json" \
  --envelope "$ASSET_DIR/$stem.envelope.json"
sha256sum "$ASSET_DIR/$stem.release-manifest.json"
```

When ready to publish, set `LITE_MANIFEST_SHA256` to the approved digest from
that check. Create and push the annotated tag from the same commit.

```sh
tag="release@$version"
git tag -a "$tag" -m "JAI $version" -m "$(printf \
  'Lite-Run-ID: %s\nLite-Release-Manifest-SHA256: %s' \
  "$LITE_RUN_ID" "$LITE_MANIFEST_SHA256")"
git push origin "refs/tags/$tag"
```

The release workflow downloads the identified Actions artifact and checks its
manifest SHA-256, source commit, package bytes and verification files before
publication. An expired, missing or mismatched candidate causes validation to
fail. Confirm that all seven Lite files and the universal distribution appear
under **Assets**.
[JAI Lite for ChatGPT Work](../getting-started/chatgpt-lite.md) · [JAI Releases](https://github.com/leogalambos/JAI/releases)

## Diagnostics

```sh
python3 scripts/versioning.py check --root .
python3 scripts/versioning.py check --root . --tag "release@$(git show HEAD:VERSION)"
python3 .ai/runtime/tools/generate_docs.py --check --root .
```

A stale projection causes validation to fail with its location. Rerun version
synchronization and inspect the changes; avoid global replacement of version
numbers, which would also alter independent contracts and historical identities.
