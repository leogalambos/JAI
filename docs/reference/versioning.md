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

The source transition retains prior source-bound distribution qualification
and its exact artifact identities. Admission of a new release requires qualification
bound to the new reviewed source and exact release artifacts. Applicable retained
functional evidence may support that later qualification.

A product version is separate from a schema, protocol, journal or artifact-contract
version. Change those identities only when their own contracts change. Updating
`VERSION` must not rewrite existing records or make historical acceptance apply
to new inputs. A domain registry's origin version is also distinct from the
current product version and remains unchanged unless its model changes.

## Local preparation

After completing the public changelog and reviewing the synchronized source,
prepare comprehensive prepublication evidence. Reuse accepted verification
when its relevant source, configuration and dependency inputs are equivalent.
Run affected regressions and package checks for changed inputs. For a broad
change without sufficient retained evidence, run the complete maintained
regressions locally:

```sh
python3 scripts/run_tests.py --profile full
```

The [test profiles](../operations/testing.md) describe selection, the complete
suite and treatment of failed or interrupted runs. Install the test dependencies
from `requirements-ci.txt` and the native tools required by the selected tests.
Retain source and artifact identity alongside the verification results. The
owner reviews the exact qualified source before signing the release commit.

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
applicable local verification separately before release.

## Tag-driven publication

Sign the reviewed, synchronized source commit and push it to `main`. Mark
that exact commit with the product version in `VERSION` and push the tag.

```sh
version=$(git show HEAD:VERSION)
git tag "release@$version"
git push origin "refs/tags/release@$version"
```

The owner's deliberate tag push authorizes publication to the repository's
GitHub Releases under the verified release inventory. An ordinary or annotated
tag works. GitHub Actions checks the source commit, tag, repository and version,
and builds from the clean tagged source. Each distribution must have applicable
qualification and pass its packaging and integrity checks. The workflow assembles
the universal archive, Lite Complete, three Modular platform formats, read-only access,
Persistent Workflow Management and Governed Workflow Execution for a public
release. Independently qualified SABSA Draft platform distributions enter the
same release asset inventory. Existing releases are protected against replacement.

The software distribution uses source provenance, reproducible builds, SHA-256
checksums, manifests and software inventories. GitHub build attestations are
available where supported. The shared `jai-release-{{ JAI_VERSION }}.verification.zip`
contains the applicable per-package verification records. The signed source commit
and tag authorize release publication without a separate package or manifest
signature or a manual upload.

Human signatures for authorized decisions in a running JAI deployment follow the
[human authority process](../operations/human-authority.md). Deployment approval
and work-product acceptance have their own authority requirements.

Working-tree candidates are preparation evidence. The clean release commit has
a new source identity and requires exact artifact and manifest verification.

Corrections to a published release require a new product version and tag.
Pushing documentation changes to `main` can publish the site independently
of the product release.

## Verify a download

Download `jai-release-<version>.sha256` from the same GitHub release as
your ZIP. Open a terminal in the download directory and check the ZIP against
the corresponding line in the checksum file. For example, using the published
26.12.4 release on Linux:

```sh
sha256sum ai-it-house-universal-26.12.4.zip
```

On macOS, use `shasum -a 256` with the same filename. The printed value must
match the line for that ZIP. For earlier releases, use the checksum file
attached to the individual package. For additional provenance, download the
shared verification ZIP from the same release, check its SHA-256 value, then
inspect the matching package manifest and source revision.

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

## Platform-specific distribution filenames

New and harmonized platform-specific distributions use
`product[-module]-version[-status]-platform.extension`. The platform is the
last component before the extension. Keep the existing names of platform-neutral
distributions and the original assets and checksums of published releases.

The following table derives current filenames from this source's `VERSION`
and the maintained naming rule. The historical column records the original
names of release 26.12.5, also used in earlier published releases of each
distribution. The local engineering preview retains its fixed 26.12.4 version
and stays outside the release inventory. Asset availability is determined
by the actual published release. The table contains filename references for
the source checkout and for historical verification.

{{ JAI_CHATGPT_DISTRIBUTION_PACKAGES }}

The ChatGPT suffix identifies the private plugin installation format. For
connected products, the service runtime, MCP client and authorized execution
carrier have independent compatibility and deployment requirements. Lite
Complete's owner-observed Anthropic compatibility retains its original scope.
[Choose your JAI setup](../getting-started/deployment-options.md) ·
[JAI Releases](https://github.com/leogalambos/JAI/releases).

## Read-only ChatGPT Work distribution

The workflow uses the [offline read-only export](../getting-started/chatgpt-mcp-read-only.md)
and verifies the result against the tagged source. It packs the plugin ZIP
together with the files the local service uses to verify and prepare the
deployment. The public checksum covers that download.

## JAI Lite Complete distribution { #chatgpt-work-lite-distribution }

Tag-driven publication builds Lite from the tagged commit and checks the ZIP
and its matching verification files. It publishes the plugin ZIP and includes
it in the shared release checksum file.

Use **Build JAI Lite release candidate** in GitHub Actions if you want to test
or inspect a package before tagging. This optional workflow builds and verifies
Lite from a selected source ref, runs the packaging and routing tests, and
uploads its output for review. Its files are retained for 14 days.

Leave both optional digest inputs empty when preparing a candidate for
qualification. If current evidence already applies to the exact ZIP and
target, supply both `qualified_zip_sha256` and
`qualification_scope_sha256`. The workflow verifies the ZIP digest and
records the external evidence reference.

For a local comparison, run the installer export from the reviewed checkout
and from a fresh extraction of its universal archive. Use the same Python
and dependencies for both builds, and use fresh output directories. For each
export, check its `SHA256SUMS` from the output directory, then compare the ZIP,
package manifest and digest envelope byte for byte.
[JAI Lite for ChatGPT Work](../getting-started/chatgpt-lite.md) · [JAI Releases](https://github.com/leogalambos/JAI/releases)

## JAI Lite Modular distribution

The tagged release build exports and verifies the platform-specific ChatGPT,
Claude and Copilot layouts, including the recommended complete Copilot agent
packages. It rebuilds each export with a different Python
hash seed and compares exact bytes. Find module ZIP links and Copilot setup
and complete agent links in `jai-lite-modular-<version>.modules.md` under **Assets**. Verify
all downloads against the common `jai-release-<version>.sha256` file.
The optional `jai-release-<version>.verification.zip` includes the Modular
release manifest, all export catalogues and checksum lists, and the package
manifest and digest envelope for every module and complete agent ZIP, together with the other
distribution verification records. The release manifest links the original
module ZIPs, complete agent ZIPs, setup documents and consolidated catalogue to the tagged source.
Provider import qualification remains separate from offline verification.

Published releases 26.12.3 through 26.12.5 contain the original ChatGPT
and standalone Claude formats. Their historical asset names are unchanged.
[JAI Lite Modular](../getting-started/jai-lite-modular.md) · [Module catalogue](../getting-started/jai-lite-modular-catalogue.md)

## JAI SABSA Draft and platform-specific filenames

The release build exports the applicable SABSA Draft plugin and skill formats.
The ChatGPT Work ZIP is named `jai-sabsa-draft-<version>-chatgpt.zip`, and the
Claude custom skill ZIP is named `jai-sabsa-draft-<version>-claude.zip`. Local
development exports use `-development-chatgpt.zip` and
`-development-claude.zip`. The external filename convention preserves the
internal `jai-sabsa-draft` skill identity, workflow and checkpoint contract.
The release workflow uses the installer export with `--sabsa-draft-release-names`
to omit the development component from the filename. This option selects the
filename convention; publication remains subject to reviewed source qualification.

The observed ChatGPT Work development package has passed its bounded draft
workflow qualification. Verified equivalent package content may reuse that
evidence. The source-bound release qualification record evaluates
`sabsa-draft-chatgpt` and `sabsa-draft-claude` independently, using offline layout,
canonical coverage, archive integrity, host feasibility, distribution and
capability-declaration results alongside exact archive and component hashes.
The `sabsa-draft-components` action of `scripts/prepare_release.py` derives
the archive and component identities from reviewed platform exports.
The Claude layout has independent offline package
verification. Its public admission requires applicable independent acceptance.
A blocked optional format is omitted from the release inventory, allowing a
separately accepted format to be included. Neither package is an installation
asset of the published 26.12.5 release.

The tag-driven build includes admitted platform ZIPs individually in the public
asset inventory, lists them in the shared release checksum file and retains
package manifests, envelopes and integrity information in the consolidated
verification archive. The owner's reviewed source commit and release tag retain
the publication authority described above. All SABSA Draft outputs retain the
classification **DRAFT / INCOMPLETE — NOT GOVERNED**.
[JAI SABSA Draft installation and observations](../getting-started/jai-sabsa-draft.md).

## Diagnostics

```sh
python3 scripts/versioning.py check --root .
python3 scripts/versioning.py check --root . --tag "release@$(git show HEAD:VERSION)"
python3 .ai/runtime/tools/generate_docs.py --check --root .
```

A stale projection causes validation to fail with its location. Rerun version
synchronization and inspect the changes; avoid global replacement of version
numbers, which would also alter independent contracts and historical identities.
