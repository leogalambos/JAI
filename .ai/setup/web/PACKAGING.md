# Portable web package format

## ChatGPT Work layout

The offline adapter implements the skills-only Agent Plugins 1.0.0 layout.
The root `plugin.json` has the Agent Plugins schema URI and the plugin's
`name`, `version` and `description`. The root license and each selected
`skills/<id>/SKILL.md`, `references/` and `scripts/` directory complete the
preview. The skill front matter has a matching name and a description of at
most 200 characters. References in the supported Markdown link and
link-definition forms, resource paths in inline code and optional
`references/index.json` entries must resolve to members. The layout validator
accepts UTF-8 text references and Python script files. It checks paths and
metadata without executing packaged content.

The production Lite manifest adds portable author and homepage fields and
OpenAI interface metadata for the developer, website, category and logo.
Both icon references resolve to the packaged copy of the project website's
SVG mark. The package manifest attributes the mark to its canonical source.

The skills-only target is ChatGPT Work profile A. Chat is deferred. This
preview has no connector, endpoint, app ID, hook or provider permission.
OpenAI listing capability metadata is omitted. Live script execution, skill
activation, reference loading and production import require separate Work
evidence. The preview has no standalone skill or public submission variant.

## ChatGPT Work B-read layout

The B-read builder projects the canonical inventory and existing server tool
registry into a portable Agent Plugins ZIP. Its manifest declares Read, and
its only skill references the seven eligible operations, three required read
scopes and external runtime dependencies. The archive engine validates
canonical lineage and writes the same deterministic format.

The generic package is a production candidate with unqualified assurance.
The separate private binding uses the registered ChatGPT connection ID, the
exact archive and source, the current verified runtime and deployment
boundary, and a time-limited owner-reviewed host observation. The private
folder adds the provider extension and its registered mapping. The generic
ZIP contains neither. See the [deployment guide](../../../docs/getting-started/chatgpt-mcp-read-only.md)
for build, attachment and rollback.

## Common API

Put `.ai/setup/web` on the Python import path and import `packaging_archive`.
The engine imports the canonical IR reader and the existing assurance
libraries. The selected adapter supplies provider-specific format and
layout.

- `LogicalFile(path, content, sha256, source_path, source_sha256, license,
  canonical_id=None)` describes one explicitly allowed regular UTF-8 file.
  Bytes and digests cover exact content. `FilePlan(tuple_of_files, omissions)`
  also declares omitted feature IDs. Build inputs must come from a trusted
  caller that has selected and reviewed the files.
- With `inventory=(ir_bytes, ir_manifest_bytes)`, the engine uses the canonical inventory
  reader and resolves exact resource keys and optional typed IDs such as
  `role:<id>`. The planned bytes must equal an export candidate in the
  validated IR, or an applicable license notice. For a single source,
  `source_sha256` is the canonical source digest. For multiple sources, it
  hashes the canonical JSON map of source paths to digests. The caller must
  compile current canonical source and retain its snapshot or supply the
  current pinned bundle. The engine has no checkout or user-home discovery.
- Without an inventory the plan describes reviewed synthetic files using
  `fixtures/` or the test preview fixture namespace. The source and file digest
  coincide, and canonical IDs are absent. The preview uses the actual root
  `LICENSE`. A BSD-4-Clause plan includes `LICENSE`. A plan that uses MIT
  includes `LICENSE-MIT.txt`. The selected layout must permit mapped notices.
- `build(plan, adapter, surface=..., profile=..., limits=..., inventory=...)`
  returns a `PackageResult` with ZIP bytes, assurance manifest bytes, digest
  envelope bytes and the ZIP SHA-256. `validate_archive(raw, plan, adapter, ...)`
  requires byte-for-byte equality with the expected deterministic build.
  That check covers local and central ZIP headers, member count, names,
  data and metadata. The validator never opens or decompresses input ZIP
  members. Callers receiving input from disk or transport should enforce
  the declared wire bound before allocating the input bytes.
- `publish(plan, adapter, output, ..., archive=None)` builds or validates
  before publishing one file. It stages privately next to the destination
  and atomically creates the new ZIP using a hard link. Existing paths are
  refused, including symlinks. Use a local filesystem with hard-link support.
  The returned sidecars can be stored independently. They are outside the
  archive publication transaction.
- `AdapterSpec` declares host, ZIP format identifier, provider manifest
  path, allowed top-level roots, exact `(surface, profile)` targets and
  deferred surfaces. An adapter implements `map_path(logical_path)`,
  `manifest()` and `validate(members)`. The engine maps each approved
  resource once and retains its exact bytes. The adapter verifies its
  provider manifest, required resources, layout and reference joins. It
  reports validation errors with `ValueError`. Register an instance in
  the caller's mapping and use `select_adapter(host, mapping)`. The
  common engine remains independent of provider or SDK imports.
- `PackagingError.code` distinguishes unknown or deferred targets,
  unsupported profiles, invalid layout, files, provenance and licenses,
  limit or archive failure, and publication failure. There is no target
  fallback. Default limits include 2,048 members and 32 MiB of member bytes.

ZIP members are sorted by path, timestamped at the DOS epoch and marked as
regular files with mode 0644. The Python standard-library writer uses ZIP
STORED and standard ZIP headers. UTF-8 names use ZIP's UTF-8 flag where
needed. The tested byte-identity scope is the same Python ZIP toolchain and
identical plan, adapter and configuration, including relocated input and
staging. Other toolchains require verification. ZIP equality handles
duplicate members, encrypted or compressed variants, altered metadata and
injected files without processing attacker-supplied payloads. Safe path
rules reject traversal, drive paths, private areas, normalization aliases
and file/directory conflicts. Secret-shape checks complement the explicit
source allowlist and reviewed fixture provenance.

## Assurance sidecars and consumers

The versioned shapes are defined by `package.schema.json`, with the envelope
under `$defs/envelope`. The UTF-8 `web-distribution/1` manifest carries source, optional IR and schema
identity, generator, layout, host, surface, profile, assurance design ceiling and
evidence status. Each planned file has exact output and source digests,
source paths, typed canonical identity where available and license.
The provider manifest is recorded separately as generated metadata.
The manifest exposes the assurance preview decision and capability statuses.
The package status is `PREVIEW` with qualification `UNQUALIFIED`. No
operation is authorized. The `jai-web-package-envelope/1` envelope holds
the ZIP `artifact_digest` and the separate `manifest_sha256`. Compare both
against trusted digests or recompute them from reviewed inputs. Neither
sidecar is signed or establishes identity by itself.

The Lite packager projects canonical sources into the Work layout. The
archive engine verifies file lineage and emits the ZIP and sidecars. Other
profiles have their own capability and authorization requirements.
[Lite packager](LITE.md)
