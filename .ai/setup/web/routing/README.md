# Portable router and context compiler

Build the portable file plan from a current canonical IR, its digest envelope, and verified assurance matrices for the same source revision. The compiler checks the current canonical source digests and the assurance envelopes. Run it in the source checkout:

```sh
python3 .ai/setup/web/routing/compiler.py --ir /path/to/ir-directory \
  --matrices /path/to/matrices-directory --output /path/to/new-projection
```

The command prints the SHA-256 of `manifest.json`. A packaging consumer can pass the bytes from `compiler.build_plan()` directly to a generic file-plan writer. Keep the relative paths and bytes unchanged and carry the manifest digest through the trusted build or installation record. The manifest lists each member's exact length and SHA-256. It omits its own digest to avoid a circular reference.

## Selecting a role or workflow

Run the copied reader from the installed projection with Python 3.10+ and a platform with directory-relative opens and `O_NOFOLLOW` (tested on Linux). Supply the digest independently of the files being read.

```sh
python3 route.py --manifest-sha256 "$ROUTE_MANIFEST_SHA" shortlist 'enterprise architecture roadmap'
python3 route.py --manifest-sha256 "$ROUTE_MANIFEST_SHA" context role enterprise-architect
python3 route.py --manifest-sha256 "$ROUTE_MANIFEST_SHA" context workflow production-change --step 1 --variant normal/aws
python3 route.py --manifest-sha256 "$ROUTE_MANIFEST_SHA" command guide --surface work
```

The reader searches canonical identities, aliases, category labels and deliverables. Exact names come first. Keyword matches give up to five candidates and show which fields matched. Resolve ties by checking the candidates' scope and activation with the user. The tie order is stable. An explicit role override takes an exact canonical ID and still carries its status and guard. Unknowns have an empty shortlist. The selected role's expertise and final fit require semantic judgment.

If scripts are unavailable, open `SKILL.md` and follow the category, skill or workflow links, then open the exact selected page. Use the role page's scope and classifications to decide which knowledge links to follow. Required entries apply when every named scope dimension matches. Optional entries need the same scope match and an explicit choice. Treat a missing reference as `CONTENT_UNAVAILABLE`. The Markdown path uses the same content files as the reader. A host following Markdown links relies on the installed package's integrity and its own reference access.

A workflow overview gives the operating paths, variant metadata and ordered step links. Each step opens the shared canonical scope and route rules, and the selected variant supplies its exact ordered path and typed producer and receiver. Select one step and the applicable canonical variant. A typed reader's draft-only variant response includes the effective producer's role reference and requested applicable knowledge in the same bounded result. The receiver remains a separate responsibility. The projection preserves role, agent, dynamic specialty and external human identities. Coordinate dynamic specialty selection with the named owning responsibility. The workflow retains its approval and handoff requirements. Guarded roles and steps expose the named gate. Execute and inspect roles expose scope and activation for a native handoff. Commercial steps preserve author and independent reviewer separation.

## Bounds and consumer interfaces

The Python reader opens the pinned manifest and machine-only index, then reads only the allowlisted files for the exact selection. `Catalogue.reads` records successful reads as (relative path, UTF-8 bytes). The reader hashes each selected file before returning it. The limit applies to the complete serialized UTF-8 result, defaults to 49,152 bytes and can be set as high as 131,072 bytes. An overflow reports `CONTEXT_OVERFLOW` and asks for a narrower selection. Byte measurements describe local output, and provider token accounting depends on the consuming host.

- The Work package adapter can install `build_plan()` bytes, pin `manifest.json` and use `Catalogue.shortlist()`, `Catalogue.context()` and `Catalogue.command()`. The result records a requested profile and a null effective profile. The host qualifies reference access and script invocation separately.
- A governed adapter can pass an established selection to `compiler.evaluate_access()` with the exact assurance request, server-assembled context, verified matrices and clock. The request binds the serialized selection digest and canonical object ID. The adapter binds the host artifact and server-side evidence to its trusted installation. The seam delegates profile ceilings and approval requirements to assurance and checks the selected content before allowing a read or draft. Keep guard and owner handoffs intact.
- A draft adapter can request C with explicit opt-in and retain the same source, manifest, selected IDs and digest when associating a draft with its provenance. An imported draft has to pass the receiving adapter's existing assurance checks.
- A future CLI adapter can consume the same file plan, typed results and canonical source metadata. It supplies its own host bindings and capability evidence.
