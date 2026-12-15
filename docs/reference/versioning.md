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
synchronized source to `main`. Only when publication is intended, create and push
the matching tag. Read its version from the commit you intend to release.

```sh
version=$(git show HEAD:VERSION)
git tag -a "release@$version" -m "JAI $version"
git push origin "refs/tags/release@$version"
```

The `release@YY.MM.VV` tag is the publication trigger. GitHub Actions requires
that the tagged commit is on `main` and that its version matches the committed
`VERSION`. GitHub performs bounded source, policy, registry, documentation and
archive checks. It installs only source/documentation dependencies, builds the
public site and constructs the archive, checksum and SPDX source/dependency
inventory. It does not run the comprehensive regression suite or install Office
renderers; those belong to the local prepublication step above. A separate
publication job verifies the checksum and creates the GitHub Release only after
its fast validation succeeds. An existing release is not overwritten.

The SPDX inventory describes source files and declared dependencies, rather than
claiming a complete observed dependency environment. GitHub build attestations
are attached where supported by the repository. A checksum alone identifies
bytes; it is not a signature. These build controls do not grant business
acceptance or release permission for an output produced by a JAI engagement.

Corrections to a published release require a new product version and tag.

## ChatGPT Work Lite distribution

Use **Build JAI Lite release candidate** in GitHub Actions. The workflow must
be on the default branch. Dispatch it at the reviewed source ref whose
`VERSION` matches the intended release tag. The read-only workflow checks the
source, builds from the selected commit, verifies the ZIP and sidecars, and
tests export from the extracted standard archive. Download the seven versioned
assets from the completed run and retain its URL. The Actions artifact is an
intermediate transfer to the release owner.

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

Approve Lite publication only after verifying the exact GitHub-built candidate,
its reproducibility, canonical source identity, target qualification and
manifest digest. The standard release workflow creates the GitHub Release for
the version tag. The owner verifies that the tag resolves to the Lite build
commit before attaching the Lite assets. Use a new version for corrections to
a published release. The owner may publish the ChatGPT Work Lite assets unsigned
on the official GitHub Release.

From the reviewed checkout at the intended tag, use Python 3.11 or later to
verify the candidate and
compare the printed release-manifest digest with the exact approval record.
`ASSET_DIR` is the directory containing the seven downloaded files.

```sh
version=$(git show HEAD:VERSION)
tag="release@$version"
stem="jai-chatgpt-lite-$version"
test "$(git rev-parse HEAD)" = "$(git rev-list -n 1 "$tag")"
python3 scripts/prepare_lite_release.py --verify "$ASSET_DIR/$stem.release-manifest.json" \
  --source-revision "$(git rev-parse HEAD)"
python3 -B .ai/setup/web/lite_package.py --root . verify \
  --archive "$ASSET_DIR/$stem.zip" --manifest "$ASSET_DIR/$stem.manifest.json" \
  --envelope "$ASSET_DIR/$stem.envelope.json"
sha256sum "$ASSET_DIR/$stem.release-manifest.json"
```

The manifest's `provenance.baseline_revision` must match the release tag's
commit. With explicit owner approval, attach these seven files to the existing
release with GitHub release editing or the CLI. Keep any existing asset and
resolve a name collision before proceeding.

```sh
gh release upload "$tag" --repo leogalambos/JAI \
  "$ASSET_DIR/$stem.zip" "$ASSET_DIR/$stem.sha256" \
  "$ASSET_DIR/$stem.manifest.json" "$ASSET_DIR/$stem.envelope.json" \
  "$ASSET_DIR/$stem.release-manifest.json" "$ASSET_DIR/$stem.release-notes.md" \
  "$ASSET_DIR/$stem.spdx.json"
```

Check that all seven are directly downloadable under **Assets** on the
intended release. See the Lite guide for download and export instructions.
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
